import os
import sys
from playwright.sync_api import sync_playwright

OUT_DIR = r"C:\Users\hemas\.gemini\antigravity\brain\39c9b03e-6b5a-47b3-83c4-3db901ffb031"
BASE_URL = "http://localhost:5175"

def run():
    os.makedirs(OUT_DIR, exist_ok=True)
    with sync_playwright() as p:
        print("Launching Chrome browser...")
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        print(f"Navigating to {BASE_URL}/ ...")
        page.goto("http://localhost:5175/")
        page.wait_for_timeout(1500)

        # 1. Login with drbhatia preset
        login_btn = page.query_selector("button:has-text('drbhatia')")
        if login_btn:
            print("Clicking drbhatia preset...")
            login_btn.click()
            page.wait_for_timeout(500)
            page.click("button[type='submit']")
            page.wait_for_timeout(2000)

        # 2. Workspace Gateway -> Launch CMIE Public Universe
        launch_btn = page.query_selector("button:has-text('Launch CMIE Public Universe')")
        if launch_btn:
            print("Launching CMIE Public Universe...")
            launch_btn.click()
            page.wait_for_timeout(3500)

        # 1. Verify Studio 8: Econometrics Lab
        print("Clicking Studio 8: Econometrics Lab in sidebar...")
        econ_btn = page.query_selector("button:has-text('Econometrics Lab')")
        if not econ_btn:
            econ_btn = page.query_selector("button:has-text('8. Econometrics Lab')")

        if econ_btn:
            econ_btn.click()
            print("Waiting for Econometrics Lab data...")
            page.wait_for_selector("text=Breusch-Pagan LM Test", timeout=15000)
            page.wait_for_timeout(1200)

            print("Capturing 58_react_econometrics_lab_verified.png...")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(OUT_DIR, "58_react_econometrics_lab_verified.png"))
        else:
            print("Could not find Econometrics Lab in sidebar!")
            sys.exit(1)

        # 2. Verify Studio 14: Econometrics Workbench
        print("Clicking Studio 14: Econometrics Workbench in sidebar...")
        wb_btn = page.query_selector("button:has-text('14. Econometrics Workbench')")
        if not wb_btn:
            wb_btn = page.query_selector("button:has-text('Econometrics Workbench')")

        if wb_btn:
            wb_btn.click()
            print("Waiting for Econometrics Workbench data...")
            page.wait_for_selector("text=Statistical Workbench", timeout=15000)
            page.wait_for_selector("text=Parameter Estimates", timeout=15000)
            page.wait_for_timeout(1200)

            print("Capturing 59_react_workbench_top_verified.png...")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(OUT_DIR, "59_react_workbench_top_verified.png"))

            print("Capturing 60_react_workbench_comparison_matrix.png...")
            page.evaluate("window.scrollTo(0, 500)")
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(OUT_DIR, "60_react_workbench_comparison_matrix.png"))
        else:
            print("Could not find Econometrics Workbench in sidebar!")
            sys.exit(1)

        browser.close()
        print("Verification completed successfully!")

if __name__ == "__main__":
    run()
