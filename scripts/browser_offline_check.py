"""Offline HTML DOM test via set_content, when browser navigation is restricted."""

from playwright.sync_api import sync_playwright

from finsight.engine import DEFAULT, ROOT


def main():
    target = ROOT / "docs/screenshots"
    target.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content((DEFAULT / "dashboard.html").read_text())
        page.locator("#issuer").select_option("MSFT")
        page.locator("#period").select_option("2026-06-30")
        assert "331.839 bn" in page.locator("#content").inner_text()
        page.screenshot(path=str(target / "01_offline_overview.png"))
        results.append("PASS issuer and period selection, revenue anchor")
        page.get_by_role("button", name="Statements", exact=True).click()
        page.locator("#search").fill("revenue")
        page.locator("#content button[data-fact]").first.click()
        assert "Original SEC filing" in page.locator("#detail").inner_text()
        assert "RevenueFromContract" in page.locator("#detail").inner_text()
        page.screenshot(path=str(target / "02_offline_evidence.png"))
        page.locator("#detail").get_by_role("button", name="Close", exact=True).click()
        page.locator("#search").fill("")
        results.append("PASS statement filtering and evidence drill-down")
        page.get_by_role("button", name="Audit", exact=True).click()
        page.get_by_role("button", name="CFS-01", exact=True).click()
        assert "PASS" in page.locator("#detail").inner_text()
        assert "182935000000" in page.locator("#detail").inner_text()
        page.screenshot(path=str(target / "03_offline_audit.png"))
        page.locator("#detail").get_by_role("button", name="Close", exact=True).click()
        results.append("PASS audit procedure evidence and Microsoft CFO value")
        page.get_by_role("button", name="Scenarios", exact=True).click()
        page.locator("#sc_growth").fill("10")
        page.locator("#scenarioCalc").click()
        assert "365.023 bn" in page.locator("#scenarioResults").inner_text()
        page.screenshot(path=str(target / "04_offline_scenario.png"))
        results.append("PASS browser scenario calculation (10% growth)")
        page.get_by_role("button", name="Peers", exact=True).click()
        page.locator("#issuer").select_option("AMZN")
        page.locator("#peerMetric").select_option("revenue")
        assert "716.924 bn" in page.locator("#content").inner_text()
        assert "2025-12-31" in page.locator("#content").inner_text()
        results.append("PASS peer selection and metric filter")
        # Download navigation may be blocked by admin; validate generated CSV payload via DOM JS directly.
        assert page.evaluate('csv(currentRows).includes("AMZN")')
        results.append("PASS export CSV serialization (download transport not exercised)")
        assert not errors, errors
        browser.close()
    print("\n".join(results))
    print(
        f"{len(results)} offline Chromium DOM checks passed; no page errors. Loaded via set_content; file:// and local HTTP browser navigation blocked."
    )


if __name__ == "__main__":
    main()
