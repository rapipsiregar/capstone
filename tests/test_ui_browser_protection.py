"""Real-browser tests: foreign scripts do not run and other sites cannot show this site in a frame."""

import http.server
import threading

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from tests.conftest import WIDTHS
from tests.test_ui_media import assert_no_overflow_or_errors


@pytest.fixture()
def other_site(live_url):
    """A second site on its own port that frames the dashboard and offers a script."""

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            is_script = self.path.endswith(".js")
            body = b"window.hacked = 'luar';" if is_script else f'<iframe id="f" src="{live_url}"></iframe>'.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript" if is_script else "text/html")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def test_every_public_answer_carries_the_protection() -> None:
    client = TestClient(create_app(public=True))
    for path in ("/", "/raiku-beauty/produk", "/tidak-ada", "/app.js", "/x/tebakan", "/index.html"):
        headers = client.get(path, follow_redirects=False).headers
        policy = headers["content-security-policy"]
        assert "script-src 'self';" in policy and "frame-ancestors 'none'" in policy, path
        assert headers["x-frame-options"] == "DENY" and headers["x-content-type-options"] == "nosniff"


def test_foreign_and_injected_scripts_do_not_run(open_page, other_site) -> None:
    page = open_page("/", 1440)
    page.evaluate("""src => {
      const add = (props) => document.body.append(Object.assign(document.createElement('script'), props));
      add({ src }); add({ textContent: "window.hacked = 'sisipan'" });
      document.body.insertAdjacentHTML('beforeend', `<img src="/tidak-ada.png" onerror="window.hacked = 'gambar'">`);
    }""", other_site + "jahat.js")
    page.wait_for_timeout(500)
    assert page.evaluate("window.hacked") is None
    assert sum("Content Security Policy" in e for e in page.errors) >= 3


def test_other_sites_cannot_show_the_dashboard_in_a_frame(browser, other_site) -> None:
    page = browser.new_page()
    page.goto(other_site)
    page.wait_for_timeout(500)
    assert not any(frame.query_selector(".topbar") for frame in page.frames)
    page.close()


@pytest.mark.parametrize("width", WIDTHS)
def test_protection_leaves_bars_font_and_photos_alone(open_page, width) -> None:
    page = open_page("/raiku-beauty/produk", width)
    page.wait_for_selector(".prod-row")
    assert page.evaluate("[...document.querySelectorAll('.prod-row [style]')].some(e => e.getBoundingClientRect().width > 0)")
    assert page.evaluate("document.querySelector('.prod-row-thumb').naturalWidth") > 0
    assert_no_overflow_or_errors(page)
