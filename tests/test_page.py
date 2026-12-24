"""The generator page in a real browser (T-51): its JavaScript against the real Python.

Pyodide comes from a CDN that CI and the sandbox cannot count on, so the page gets a stand-in for it whose
two functions call the real `ttg.web` over HTTP. What these tests do not cover is Pyodide itself.
"""

import datetime as dt
import functools
import http.server
import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from ttg import web

playwright = pytest.importorskip("playwright.sync_api")

SITE = Path(__file__).resolve().parents[1] / "site"
TODAY = dt.date(2026, 12, 18)
PAGES = ["generator/", "cs/generator/"]
BUILD_TIMEOUT_MS = 10_000

# The page asks Pyodide for `ttg.web`'s two functions; here they are HTTP calls to the real ones.
PYODIDE_STAND_IN = """
export async function loadPyodide() {
  const call = (path) => (text) => {
    const request = new XMLHttpRequest();
    request.open("POST", path, false);
    request.send(JSON.stringify({ text }));
    return request.responseText;
  };
  return {
    unpackArchive() {},
    pyimport: () => ({ generate_json: call("/generate"), generate_text_json: call("/generate-text") }),
  };
}
"""
SEASON = """\
start = 2027-03-01

[[race]]
name = "Valencia marathon"
date = 2027-12-05
distance_km = 42.2
priority = "A"
goal_time = "3:20:00"

[paces]
race_result = { distance_km = 42.2, time = "3:30:02" }

[load]
easy_run_km = 10
long_run_km = 18
runs_per_week = 4
"""


class _Handler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self) -> None:
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"]
        build = web.generate_text_json if self.path == "/generate-text" else web.generate_json
        self.send_response(200)
        self.end_headers()
        self.wfile.write(build(text, TODAY.isoformat()).encode())

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture(scope="module")
def site_url() -> Iterator[str]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Handler, directory=SITE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser() -> Iterator["playwright.Browser"]:
    with playwright.sync_playwright() as driver:
        try:
            browser = driver.chromium.launch()
        except playwright.Error:  # CI installs it in its own step, so this only skips on a machine without one
            pytest.skip("no Chromium: run `playwright install chromium` to run the page tests")
        yield browser
        browser.close()


@pytest.fixture
def page(browser: "playwright.Browser") -> Iterator["playwright.Page"]:
    page = browser.new_page()
    page.errors = []  # type: ignore[attr-defined]
    page.on("pageerror", lambda error: page.errors.append(str(error)))  # type: ignore[attr-defined]
    page.route("**/pyodide.mjs", lambda route: route.fulfill(body=PYODIDE_STAND_IN, content_type="text/javascript"))
    page.route("**/ttg.whl", lambda route: route.fulfill(body=b"unused"))
    yield page
    assert page.errors == []  # type: ignore[attr-defined]
    page.close()


def open_page(page: "playwright.Page", site_url: str, path: str) -> None:
    page.goto(site_url + path)
    page.evaluate("document.querySelectorAll('details').forEach((fold) => (fold.open = true))")


def sheet_rows(page: "playwright.Page") -> int:
    page.wait_for_selector(".season-file:not([hidden])", timeout=BUILD_TIMEOUT_MS)
    return page.locator(".sheet-scroll tr").count()


@pytest.mark.parametrize("path", PAGES)
def test_a_pasted_season_file_builds_the_sheet_and_is_shown_back(page, site_url, path):
    open_page(page, site_url, path)
    page.fill("#season-text", SEASON)
    page.click("#paste-build")
    assert sheet_rows(page) > 40
    assert page.text_content(".season-file pre") == SEASON
    assert page.is_hidden(".problem")


@pytest.mark.parametrize("path", PAGES)
def test_a_pasted_file_with_an_error_shows_it_and_leaves_the_form_alone(page, site_url, path):
    open_page(page, site_url, path)
    page.fill("#season-text", SEASON.replace("3:30:02", "oops"))
    page.click("#paste-build")
    page.wait_for_selector(".problem:not([hidden])", timeout=BUILD_TIMEOUT_MS)
    assert "paces" in page.text_content(".problem")
    assert page.locator("form [aria-invalid=true]").count() == 0


@pytest.mark.parametrize("path", PAGES)
def test_a_chosen_season_file_fills_the_text_box(page, site_url, path, tmp_path):
    file = tmp_path / "season.toml"
    file.write_text(SEASON, encoding="utf-8")
    open_page(page, site_url, path)
    page.set_input_files("#season-file-input", file)
    playwright.expect(page.locator("#season-text")).not_to_have_value("")
    assert page.input_value("#season-text") == SEASON


@pytest.mark.parametrize("path", PAGES)
def test_progress_is_ticked_in_a_new_form_and_an_unticked_box_is_sent(page, site_url, path):
    open_page(page, site_url, path)
    assert page.is_checked("[name='paces.progress']")
    page.uncheck("[name='paces.progress']")
    page.evaluate("document.querySelector('form').noValidate = true")
    with page.expect_request("**/generate") as request:
        page.click("form button[type=submit]")
    assert json.loads(json.loads(request.value.post_data)["text"])["paces"]["progress"] is False


@pytest.mark.parametrize("path", PAGES)
def test_the_form_builds_a_sheet_and_remembers_its_answers(page, site_url, path):
    open_page(page, site_url, path)
    page.fill("[name='start']", "2027-03-01")
    page.fill("[name='paces.race_result.distance_km']", "10")
    page.fill("[name='paces.race_result.time']", "50:00")
    page.fill("[name='load.easy_run_km']", "8")
    page.fill("[name='load.long_run_km']", "14")
    race = page.locator("#races > *").first
    race.locator("[name='name']").fill("Spring 10k")
    race.locator("[name='date']").fill("2027-06-06")
    race.locator("[name='distance_km']").fill("10")
    page.click("form button[type=submit]")
    assert sheet_rows(page) > 10
    page.reload()
    assert page.input_value("[name='paces.race_result.time']") == "50:00"


@pytest.mark.parametrize("path", ["", "cs/"])
def test_a_link_to_a_fold_opens_it_on_the_landing_page(page, site_url, path):
    page.goto(site_url + path)
    assert not page.evaluate("document.getElementById('warnings').open")
    page.click(".toc a[href='#warnings']")
    page.wait_for_selector("details#warnings[open]", timeout=BUILD_TIMEOUT_MS)
    page.evaluate("location.hash = '#paces-goal'")
    page.wait_for_selector("details#built[open]", timeout=BUILD_TIMEOUT_MS)


@pytest.mark.parametrize("path", PAGES)
def test_the_link_to_the_paste_box_opens_it(page, site_url, path):
    page.goto(site_url + path)
    page.click(".needs a[href='#paste']")
    page.wait_for_selector("details#paste[open]", timeout=BUILD_TIMEOUT_MS)


@pytest.mark.parametrize("path", PAGES)
def test_the_level_is_one_choice_that_is_sent_remembered_and_filled_in_when_left_open(page, site_url, path):
    open_page(page, site_url, path)
    assert page.locator("[name='load.level']").count() == 3
    page.fill("[name='paces.race_result.distance_km']", "10")
    page.fill("[name='paces.race_result.time']", "44:00")
    page.fill("[name='load.easy_run_km']", "9")
    page.fill("[name='load.long_run_km']", "18")
    page.fill("[name='load.runs_per_week']", "5")
    race = page.locator("#races > *").first
    race.locator("[name='name']").fill("Marathon")
    race.locator("[name='date']").fill("2027-09-05")
    race.locator("[name='distance_km']").fill("42.195")
    page.check("[name='load.level'][value='advanced']")
    with page.expect_request("**/generate") as request:
        page.click("form button[type=submit]")
    assert json.loads(json.loads(request.value.post_data)["text"])["load"]["level"] == "advanced"
    assert sheet_rows(page) > 10
    assert "advanced = true" in page.text_content(".season-file pre")
    assert "QR2" in page.text_content(".sheet-scroll thead")
    page.reload()
    assert page.is_checked("[name='load.level'][value='advanced']")
    page.evaluate("document.querySelectorAll('[name=\"load.level\"]').forEach((radio) => (radio.checked = false))")
    page.click("form button[type=submit]")
    assert sheet_rows(page) > 10
    assert page.is_checked("[name='load.level'][value='intermediate']")
