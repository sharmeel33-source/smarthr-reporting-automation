"""End to end in a real browser: upload a file, look at the modules, download reports.

Needs:  python -m playwright install chromium
Set SMARTHR_SCREENSHOTS=1 to also save the screenshots.
"""
from __future__ import annotations

import io
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests
from openpyxl import load_workbook
from pypdf import PdfReader

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SHOTS = os.environ.get("SMARTHR_SCREENSHOTS")


@pytest.fixture(scope="module")
def url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                               "--server.port", str(port), "--server.address", "127.0.0.1"],
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    address = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            if requests.get(address + "/_stcore/health", timeout=2).ok:
                break
        except requests.RequestException:
            time.sleep(1)
    yield address
    server.terminate()
    server.wait(timeout=20)


@pytest.fixture(scope="module")
def page(url):
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1100}, accept_downloads=True)
        page.set_default_timeout(60000)
        page.goto(url)
        yield page
        browser.close()


def settle(page) -> None:
    """Wait until Streamlit has finished rerunning the script."""
    page.wait_for_timeout(1500)
    page.wait_for_function("""() => {
        const app = document.querySelector('[data-testid=stApp]');
        return app && app.getAttribute('data-test-script-state') !== 'running'
            && !document.querySelector('[data-testid=stSkeleton]');
    }""")
    page.wait_for_timeout(800)


def shot(page, name: str) -> None:
    assert page.locator("[data-testid=stException]").count() == 0, "the app showed a Python error"
    if SHOTS:
        page.wait_for_function("() => !document.querySelector('[data-testid=stSkeleton]')")
        page.evaluate("() => document.querySelectorAll('*').forEach(e => { if (e.scrollTop) e.scrollTop = 0 })")
        page.wait_for_timeout(800)
        page.screenshot(path=str(ROOT / "screenshots" / f"{name}.png"), full_page=False)


def open_module(page, name: str) -> None:
    page.locator("[data-testid=stSidebar] label", has_text=name).first.click()
    settle(page)


def upload(page, path: Path) -> None:
    page.locator("[data-testid=stSidebar] input[type=file]").set_input_files(str(path))
    settle(page)


def download(page, button: str, nth: int = 0) -> bytes:
    with page.expect_download() as info:
        page.get_by_role("button", name=button).nth(nth).click()
    return Path(info.value.path()).read_bytes()


def sidebar_sample(page):
    return page.locator("[data-testid=stSidebar]").get_by_role("button", name="Try with sample data")


def body(page) -> str:
    return page.locator("[data-testid=stMain]").inner_text()


def test_welcome_and_privacy_warning(page):
    page.get_by_text("Monthly HR reporting").first.wait_for()
    sidebar_sample(page).wait_for()
    page.locator("[data-testid=stMain] [data-testid=stImage] img").wait_for()
    assert page.get_by_role("link", name="View on GitHub").get_attribute("href").endswith("smarthr-reporting-automation")
    assert "Do not upload real employee data" in page.locator("[data-testid=stSidebar]").inner_text()
    shot(page, "1_welcome")


def test_upload_messy_file_then_view_and_download(page):
    upload(page, RAW / "messy_sample.xlsx")
    page.get_by_text("data problem(s) were found").wait_for()
    settle(page)
    assert "data problem(s) were found" in body(page)
    assert "420" in body(page) and "23.7%" in body(page)
    page.wait_for_selector(".js-plotly-plot")
    shot(page, "2_dashboard")

    open_module(page, "Employee Management")
    page.get_by_label("Search by ID, name or job title").fill("EMP00001")
    page.keyboard.press("Enter")
    settle(page)
    assert "1 of 608 records" in body(page)
    shot(page, "3_employees")

    open_module(page, "Data Cleaning")
    assert "Before and after" in body(page)
    shot(page, "4_data_cleaning")
    cleaned = load_workbook(io.BytesIO(download(page, "Download cleaned data (Excel)")))
    assert cleaned["Employees"].max_row == 609

    open_module(page, "Attendance Analytics")
    page.wait_for_selector(".js-plotly-plot")
    shot(page, "5_attendance")

    open_module(page, "HR KPI Engine")
    shot(page, "6_kpi_engine")

    open_module(page, "Automated Reporting")
    shot(page, "7_reports")
    assert "November 2026" in PdfReader(io.BytesIO(download(page, "PDF", 0))).pages[0].extract_text()
    assert "KPIs" in load_workbook(io.BytesIO(download(page, "Formatted Excel"))).sheetnames
    assert "Department report" in PdfReader(io.BytesIO(download(page, "PDF", 1))).pages[0].extract_text()
    assert "Employees" in load_workbook(io.BytesIO(download(page, "Excel", 1))).sheetnames

    open_module(page, "Insights (rule-based)")
    assert "produced by fixed rules" in body(page)
    shot(page, "8_insights")


def test_wrong_file_shows_a_friendly_message(page, tmp_path):
    bad = tmp_path / "wrong.csv"
    bad.write_text("name,colour\nx,blue\n", encoding="utf-8")
    upload(page, bad)
    assert "missing the column(s)" in body(page)
    shot(page, "9_wrong_file")


def test_sample_button_with_real_public_data(page):
    page.reload()
    sidebar_sample(page).wait_for()
    settle(page)
    page.locator("[data-testid=stSidebar] [data-testid=stSelectbox]").click()
    page.get_by_role("option", name="Real public sample (REAL, OPM)").click()
    settle(page)
    sidebar_sample(page).click()
    settle(page)
    open_module(page, "HR Dashboard")
    page.wait_for_selector(".js-plotly-plot")
    assert "not a normal year" in body(page) and "4,890" in body(page)
    assert "(REAL, OPM) | File: real_opm_sample.xlsx" in body(page)
    shot(page, "10_real_opm_dashboard")
    open_module(page, "HR KPI Engine")
    open_module(page, "Attendance Analytics")
    assert "Not available in this file" in body(page)
    open_module(page, "Automated Reporting")
    assert download(page, "Summary (PDF)")[:4] == b"%PDF"


def test_home_page_button_loads_the_sample(page):
    page.reload()
    settle(page)
    page.locator("[data-testid=stMain]").get_by_role("button", name="Try with sample data").click()
    settle(page)
    assert "(SYNTHETIC) | File: clean_sample.xlsx" in body(page)
    assert "426" in body(page)
