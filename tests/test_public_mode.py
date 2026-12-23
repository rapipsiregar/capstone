"""TDD tests: the online server opens only the pages, their files, and short-lived data links."""

import json
import re
import html as html_lib

import pytest
from fastapi.testclient import TestClient

from backend.api import data_links
from backend.main import create_app

PRODUCT = {"brand": "Raiku Beauty", "product": "Pressed Powder"}
QUERIES = {
    "page": {"path": "/raiku-beauty/produk"}, "brands": {}, "products": {"brand": "Raiku Beauty"},
    "brand-reviews": {"brand": "Raiku Beauty"}, "product-detail": PRODUCT,
}


@pytest.fixture()
def client():
    return TestClient(create_app(public=True, rate_limit=10_000))


def links_of(res) -> dict:
    """Reads the data links that the server wrote into a page."""
    return json.loads(html_lib.unescape(re.search(r'<meta name="data-links" content="([^"]+)">', res.text).group(1)))


@pytest.mark.parametrize("path", [
    "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect", "/api", "/api/v1/health", "/api/v1/overview", "/api/v1/evaluation",
    "/api/v1/brands", "/api/v1/products", "/api/v1/page?path=/", "/api/v1/product-detail?product=Pressed%20Powder", "/x", "/x/tebakan",
    "/.env", "/AGENTS.md", "/backend/config.py", "/images/products/",
])
def test_everything_else_is_closed(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_no_address_can_change_data(client, method):
    links = links_of(client.get("/"))["links"]
    body = {"brand_name": "Raiku Beauty", "product_name": "Uji", "reviews": [{"text": "teks ulasan untuk uji penolakan"}]}
    for path in ["/", "/raiku-beauty/produk", "/api/v1/products", *links.values()]:
        assert client.request(method, path, json=body).status_code in (404, 405), path

    def all_routes(routes):
        for r in routes:
            inner = getattr(r, "original_router", None)
            yield from all_routes(inner.routes) if inner else [r]

    found = list(all_routes(client.app.routes))
    assert len(found) > len(data_links.PAGE_DATA)
    writable = [r.path for r in found if set(getattr(r, "methods", None) or []) - {"GET", "HEAD"}]
    assert writable == []


@pytest.mark.parametrize("path", ["/", "/raiku-beauty/produk", "/raiku-beauty/produk/pressed-powder-review"])
def test_pages_carry_working_random_links(client, path):
    first, second = client.get(path), client.get(path)
    assert first.status_code == 200 and "no-store" in first.headers["cache-control"]
    a, b = links_of(first)["links"], links_of(second)["links"]
    assert set(a) == set(data_links.PAGE_DATA) and not set(a.values()) & set(b.values())
    for name, query in QUERIES.items():
        assert name not in a[name] and client.get(a[name], params=query).status_code == 200, name
    assert client.get(a["review-words"], params={"review_id": "x" * 32}).status_code == 404


def test_index_file_leads_to_the_homepage(client):
    res = client.get("/index.html", follow_redirects=False)
    assert res.status_code == 307 and res.headers["location"] == "/"


def test_links_expire_and_cannot_be_forged(client, monkeypatch):
    link = data_links.issue_links()["links"]["brands"]
    assert client.get(link).status_code == 200
    forged = link[:-1] + ("A" if link[-1] != "A" else "B")
    now = data_links.time.time()
    monkeypatch.setattr(data_links.time, "time", lambda: now + data_links.LIFETIME_SEC + 1)
    expired = client.get(link)
    monkeypatch.undo()
    for res in (expired, client.get(link + "A"), client.get("/x/" + "A" * 38), client.get(link[:12] + "Z" + link[13:])):
        assert res.status_code == 404 and res.headers["x-renew-links"] == "1"
    assert data_links.resolve_link(forged) in (None, "brands")  # last base64 character may hold unused bits


def test_a_missing_product_does_not_ask_for_new_links(client):
    res = client.get(data_links.issue_links()["links"]["product-detail"], params={"product": "tidak ada"})
    assert res.status_code == 404 and "x-renew-links" not in res.headers


@pytest.mark.parametrize("headers", [{"Sec-Fetch-Site": "none", "Sec-Fetch-Mode": "navigate"}, {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors"}])
def test_links_do_not_open_from_the_address_bar_or_other_sites(client, headers):
    res = client.get(data_links.issue_links()["links"]["brands"], headers=headers)
    assert res.status_code == 404 and "brand_name" not in res.text


def test_other_sites_are_not_allowed_to_read_answers(client):
    res = client.get("/", headers={"Origin": "https://situs-lain.example"})
    assert "access-control-allow-origin" not in res.headers


def test_requests_per_visitor_are_limited(monkeypatch):
    now = data_links.time.time()
    monkeypatch.setattr(data_links.time, "time", lambda: now)
    app = create_app(public=True, rate_limit=data_links.NEW_ANSWER_WEIGHT + 2)
    link = data_links.issue_links()["links"]["brands"]
    one, other = TestClient(app, client=("10.0.0.1", 1)), TestClient(app, client=("10.0.0.2", 1))
    assert [one.get(link).status_code for _ in range(4)] == [200, 200, 200, 429]
    assert int(one.get(link).headers["retry-after"]) in range(1, 61)
    assert other.get(link).status_code == 200 and one.get("/").status_code == 200
    monkeypatch.setattr(data_links.time, "time", lambda: now + 60)
    assert one.get(link).status_code == 200


def test_server_is_public_unless_development_is_switched_on():
    import os
    import subprocess
    import sys

    code = "from backend import config; print(config.PUBLIC_MODE)"
    for value, expected in (("", "True"), ("public", "True"), ("salah-ketik", "True"), ("development", "False")):
        out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "APP_MODE": value}, capture_output=True, text=True)
        assert out.stdout.strip() == expected, (value, out.stderr)
