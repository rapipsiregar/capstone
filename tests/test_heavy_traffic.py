"""TDD tests: the public server answers many visitors from stored work and never runs a model."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend import config
from backend.api import data_links, routes
from backend.api.answer_cache import AnswerCache
from backend.main import create_app
from backend.services import xai_explainer, xai_targets

PRODUCT = {"brand": "Raiku Beauty", "product": "Pressed Powder"}


def link(name: str) -> str:
    return data_links.issue_links()["links"][name]


def scope(query: bytes = b"a=1", method: str = "GET") -> dict:
    return {"type": "http", "method": method, "path": "/data", "query_string": query}


def run(coroutine):
    """Runs a coroutine in its own thread, because the browser tests keep an event loop open in this one."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coroutine).result()


class CountingApp:
    """A slow data route that counts how often it really works."""

    def __init__(self, status: int = 200, size: int = 10) -> None:
        self.status, self.size, self.calls = status, size, 0

    async def __call__(self, scope, receive, send) -> None:
        self.calls += 1
        await asyncio.sleep(0.01)
        await send({"type": "http.response.start", "status": self.status, "headers": []})
        await send({"type": "http.response.body", "body": b"x" * self.size})


async def ask(cache, app, name="brands", **kw) -> list:
    sent = []

    async def send(message) -> None:
        sent.append(message)

    await cache.answer(app, name, scope(**kw), None, send)
    return sent


def test_simultaneous_visitors_share_one_calculation():
    app, cache = CountingApp(), AnswerCache(max_bytes=10_000)

    async def crowd():
        return await asyncio.gather(*[ask(cache, app) for _ in range(200)])

    answers = run(crowd())
    assert app.calls == 1 and all(a == answers[0] and a[1]["body"] == b"x" * 10 for a in answers)


def test_different_questions_get_different_answers():
    app, cache = CountingApp(), AnswerCache(max_bytes=10_000)
    for kw in ({}, {"query": b"a=2"}, {"name": "products"}, {}):
        run(ask(cache, app, **kw))
    assert app.calls == 3


@pytest.mark.parametrize("app,kw", [(CountingApp(status=404), {}), (CountingApp(), {"method": "HEAD"})])
def test_errors_and_other_methods_are_not_stored(app, kw):
    cache = AnswerCache(max_bytes=10_000)
    for _ in range(2):
        run(ask(cache, app, **kw))
    assert app.calls == 2


def test_memory_stays_bounded_and_the_least_used_answer_leaves_first():
    app, cache = CountingApp(size=1000), AnswerCache(max_bytes=3500)
    for q in (b"1", b"2", b"3", b"1", b"4"):
        run(ask(cache, app, query=q))
    assert cache.used_bytes <= 3500 and app.calls == 4
    assert cache.has("brands", scope(b"1")) and not cache.has("brands", scope(b"2"))


def test_public_answers_are_stored_but_development_answers_stay_fresh(monkeypatch):
    seen, original = [], routes.query_brands_directory
    monkeypatch.setattr(routes, "query_brands_directory", lambda *a, **k: seen.append(1) or original(*a, **k))
    for public, expected in ((True, 1), (False, 3)):
        seen.clear()
        client = TestClient(create_app(public=public, rate_limit=1000))
        bodies = [client.get(link("brands")).json() for _ in range(3)]
        assert len(seen) == expected and bodies[0] == bodies[1] == bodies[2]


def test_new_calculations_use_up_the_limit_faster_than_stored_answers(monkeypatch):
    now = data_links.time.time()
    monkeypatch.setattr(data_links.time, "time", lambda: now)
    client = TestClient(create_app(public=True, rate_limit=2 * data_links.NEW_ANSWER_WEIGHT + 3))
    brands, products = link("brands"), link("products")
    assert [client.get(brands).status_code for _ in range(4)] == [200] * 4
    assert client.get(products, params={"brand": "Raiku Beauty"}).status_code == 200
    assert client.get(brands).status_code == 429


def test_a_shared_wifi_fits_in_the_default_limit():
    """1.000 people behind one address, each opening two pages a minute with two data requests per page."""
    assert config.RATE_LIMIT_PER_MINUTE >= 1000 * 2 * 2 or os.environ.get("RATE_LIMIT_PER_MINUTE")


@pytest.fixture()
def nothing_stored(monkeypatch):
    """A public server without any stored explanation; running a model is an error."""

    def forbidden(*_, **__):
        raise AssertionError("model dijalankan di server publik")

    monkeypatch.setattr(config, "RUN_MODEL_ON_REQUEST", False)
    monkeypatch.setattr(xai_explainer, "_DISK_CACHE", {})
    monkeypatch.setattr(xai_targets, "_CACHES", {path: {} for path in xai_targets.TARGET_CACHE_PATHS.values()})
    monkeypatch.setattr(xai_explainer, "explain_review_partition_shap", forbidden)
    monkeypatch.setattr(xai_targets, "explain_target", forbidden)
    return TestClient(create_app(public=True, rate_limit=1000))


def test_public_server_never_runs_a_model(nothing_stored):
    detail = nothing_stored.get(link("product-detail"), params=PRODUCT)
    assert detail.status_code == 200
    review = detail.json()["reviews"][0]
    assert review["trust_label"] in ("High Trust", "Moderate Trust", "Low Trust")
    assert nothing_stored.get(link("brand-reviews"), params={"brand": "Raiku Beauty"}).status_code == 200
    words = nothing_stored.get(link("review-words"), params={"review_id": review["review_id"]})
    assert words.status_code == 200 and words.json()["explanations"] == [] and words.json()["missing"] == ["sentiment", "aspect"]


def test_public_server_starts_without_the_model_libraries():
    code = "import sys, backend.main as m; from backend import config; print(config.RUN_MODEL_ON_REQUEST, [n for n in ('torch', 'transformers', 'shap') if n in sys.modules])"
    out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "APP_MODE": "public"}, capture_output=True, text=True)
    assert out.stdout.strip() == "False []", out.stderr


def test_everything_is_read_before_the_first_visitor(monkeypatch):
    monkeypatch.setattr(routes, "_CATALOG_DF", None)
    monkeypatch.setattr(xai_explainer, "_DISK_CACHE", None)
    with TestClient(create_app(public=True)):
        assert isinstance(routes._CATALOG_DF, pd.DataFrame) and xai_explainer._DISK_CACHE


def test_public_server_leaves_out_raw_weights_and_never_writes_that_shortened_copy(tmp_path):
    path = str(tmp_path / "cache.json")
    xai_targets.reset_target_caches()
    record = {"target": "sentiment", "explanations": {"Positif": {"confidence": 0.9, "strengthens": ["cerah"], "weakens": [], "weights": [["cerah", 0.4]]}}}
    xai_targets.save_target_cache("sentiment", {"a": record}, path)
    xai_targets.reset_target_caches()
    short = xai_targets.load_target_cache("sentiment", path, with_weights=False)["a"]["explanations"]["Positif"]
    assert short == {"confidence": 0.9, "strengthens": ["cerah"], "weakens": []}
    with pytest.raises(ValueError, match="tanpa bobot"):
        xai_targets.save_target_cache("sentiment", {}, path)
    xai_targets.reset_target_caches()
    assert xai_targets.load_target_cache("sentiment", path)["a"] == record
    xai_targets.reset_target_caches()
