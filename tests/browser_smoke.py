"""Check a real comparison, both periods, suppressed and multi-province rows on mobile."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import shutil
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, base, screenshots=None):
    page = browser.new_page(viewport={"width": 390, "height": 844}, ignore_https_errors=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/fsaprofile/?first=B2Y&second=V3A&year=2024&group=0")
    data = page.request.get(base + "/fsaprofile/data/ccb.json").json()
    by_year = {item["reference_tax_year"]: item["rows"] for item in data["editions"]}

    def payments(year, code):
        dollars = next(row[3] for row in by_year[year] if row[0] == code)
        return "Zero or suppressed" if dollars is None else f"${dollars * 1000:,}"

    for code in ("B2Y", "V3A"):
        expect(page.locator("#cards")).to_contain_text(payments(2024, code))
    expect(page.locator("#difference")).to_contain_text("Net payments")
    assert page.locator("#first").bounding_box()["y"] < 844
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if screenshots:
        page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
    expect(page.locator("#years section")).to_have_count(len(by_year))
    page.locator("#swap").click()
    expect(page.locator("#first")).to_have_value("V3A")
    expect(page.locator("#share")).to_have_attribute("href", page.url)
    assert "first=V3A&second=B2Y" in page.url
    page.locator("#example").click()
    expect(page.locator("#first")).to_have_value("B2Y")
    page.locator("#measure").select_option("thousands")
    earlier = page.locator("#years section").filter(has_text="2024–2025")
    expect(earlier).to_contain_text(payments(2023, "B2Y"))
    earlier.locator("button").first.click()
    expect(page.locator("#edition")).to_have_value("2023")
    expect(page.locator("#comparison-heading")).to_be_focused()
    assert "year=2023" in page.url
    page.locator("#edition").select_option("2024")
    expect(page.locator("#cards")).to_contain_text(payments(2024, "B2Y"))
    page.locator("#edition").select_option("2023")
    expect(page.locator("#cards")).to_contain_text(payments(2023, "B2Y"))
    page.locator("#first").fill("r8a")
    page.get_by_role("button", name="Compare", exact=True).click()
    for row in by_year[2023]:
        if row[0] == "R8A":
            expect(page.locator("#cards article").first).to_contain_text(row[1])
    expect(page.locator("#years .selected button")).to_have_count(3)
    suppressed = next(row[0] for row in by_year[2023] if row[4] is None)
    page.locator("#second").fill(suppressed)
    page.locator("#group").select_option("1")
    expect(page.locator("#cards article").last).to_contain_text("Zero or suppressed")
    page.locator("#measure").select_option("recipients")
    expect(page.locator("#years .selected .second").first).to_contain_text("Zero or suppressed")
    expect(page.locator("#years .selected .second").first.locator(".track")).to_have_count(0)
    page.reload()
    expect(page.locator("#first")).to_have_value("R8A")
    expect(page.locator("#group")).to_have_value("1")
    page.locator("#first").fill("A9Z")
    page.locator("#submit").click()
    expect(page.locator("#cards article").first).to_contain_text("No row for this prefix")
    expect(page.locator("#years .selected button").first).to_contain_text("No published row")
    page.locator("#first").fill("A1!")
    expect(page.locator("#results")).to_be_hidden()
    page.locator("#submit").click()
    expect(page.locator("#results")).to_be_hidden()
    page.get_by_role("link", name="Child Benefit in B2Y and V3A").click()
    expect(page.locator("table")).to_contain_text(payments(2023, "V3A"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("link", name="Open these figures in the comparison").first.click()
    expect(page.locator("#results")).to_be_visible()
    if screenshots:
        page.set_viewport_size({"width": 1280, "height": 900})
        page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
    assert not errors, errors
    page.close()


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(ROOT / "dist", Path(tmp) / "fsaprofile")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=tmp))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                check(b, f"http://127.0.0.1:{server.server_port}", screenshots)
                b.close()
        finally:
            server.shutdown()
    print(
        "Verified two periods, missing and suppressed values, shared links, published rows and mobile layout."
    )


if __name__ == "__main__":
    main()
