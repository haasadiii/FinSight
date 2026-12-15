"""Optional Playwright browser checks; actual screenshots, isolated temporary review state."""

import tempfile
import threading

from playwright.sync_api import sync_playwright

from finsight.app import Application, serve
from finsight.engine import DEFAULT, ROOT


def main():
    target = ROOT / "docs/screenshots"
    target.mkdir(parents=True, exist_ok=True)
    results = []
    with tempfile.TemporaryDirectory() as d:
        server = serve(Application(d), 0)
        thr = threading.Thread(target=server.serve_forever, daemon=True)
        thr.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"]
                )
                page = browser.new_page(
                    viewport={"width": 1440, "height": 1000}, accept_downloads=True
                )
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.locator("#issuer").select_option("MSFT")
                page.locator("#period").select_option("2026-06-30")
                assert "331.839 bn" in page.locator("#content").inner_text()
                page.screenshot(path=str(target / "01_overview.png"), full_page=False)
                results.append(
                    "PASS live browser: issuer and FY filters, verified Microsoft revenue"
                )
                page.get_by_role("button", name="Statements", exact=True).click()
                page.locator("#content button[data-fact]").first.click()
                assert "Original SEC filing" in page.locator("#detail").inner_text()
                page.locator("#detail").get_by_role("button", name="Close", exact=True).click()
                results.append("PASS live browser: statement drill-down and SEC reference")
                page.get_by_role("button", name="Audit", exact=True).click()
                page.get_by_role("button", name="CFS-01", exact=True).click()
                assert "PASS" in page.locator("#detail").inner_text()
                page.locator("#reviewer").fill("Browser QA (temporary)")
                page.locator("#reviewStatus").select_option("IN_REVIEW")
                page.locator("#reviewNotes").fill("Synthetic QA review; not a financial finding.")
                page.locator("#saveReview").click()
                page.get_by_text(
                    "Synthetic QA review; not a financial finding.", exact=True
                ).wait_for()
                page.screenshot(path=str(target / "02_evidence_review.png"))
                page.locator("#detail").get_by_role("button", name="Close", exact=True).click()
                results.append(
                    "PASS live browser: procedure evidence and persisted append-only reviewer note"
                )
                page.get_by_role("button", name="Scenarios", exact=True).click()
                page.locator("#sc_growth").fill("10")
                page.locator("#scenarioCalc").click()
                page.get_by_text("365.023 bn", exact=True).wait_for()
                page.screenshot(path=str(target / "03_scenarios.png"))
                results.append(
                    "PASS live browser: Python scenario endpoint and 10% growth arithmetic"
                )
                with page.expect_download() as dl:
                    page.locator("#download").click()
                assert dl.value.suggested_filename == "finsight-scenarios.csv"
                results.append("PASS live browser: CSV export")
                page.get_by_role("button", name="Run & export", exact=True).click()
                page.locator("#years").fill("1")
                page.locator("#scope").select_option("one")
                page.locator("#rebuild").click()
                page.get_by_text("Completed ·", exact=False).wait_for(timeout=60000)
                assert (
                    "15" in page.locator("#basis").inner_text()
                    or "selected facts" in page.locator("#basis").inner_text()
                )
                results.append("PASS live browser: genuine local XBRL run")
                page.locator("#uploads").set_input_files(
                    [
                        str(ROOT / "sources/sec/companyfacts/CIK0000320193.json"),
                        str(ROOT / "sources/sec/submissions/CIK0000320193.json"),
                    ]
                )
                page.locator("#uploadrun").click()
                page.get_by_text("Completed ·", exact=False).wait_for(timeout=60000)
                assert page.locator("#issuer").input_value() == "AAPL"
                results.append("PASS live browser: genuine uploaded Apple JSON pair")
                page.goto((DEFAULT / "dashboard.html").as_uri())
                page.locator("#issuer").select_option("AMZN")
                page.get_by_role("button", name="Peers", exact=True).click()
                assert "2025-12-31" in page.locator("#content").inner_text()
                page.get_by_role("button", name="Scenarios", exact=True).click()
                page.locator("#scenarioCalc").click()
                assert "HYPOTHETICAL" not in page.locator("#scenarioResults").inner_text()
                assert "716.924 bn" in page.locator("#scenarioResults").inner_text()
                results.append("PASS standalone file browser: peer and offline scenario views")
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thr.join()
    print("\n".join(results))
    print(f"{len(results)} browser checks passed; no uncaught page errors")


if __name__ == "__main__":
    main()
