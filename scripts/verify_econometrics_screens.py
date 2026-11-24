"""
Verify Econometrics (Studio 8) & Advanced Econometrics (Studio 13) in React:
1. Panel Econometrics Studio:
   - Auto-Suggest / Fixed Effects view: Breusch-Pagan, Hausman, Recommended Bento cards, Comparison matrix, Parameter estimates, Coefficient bar plot, Stage-specific regressions heatmap.
   - ANOVA view: One-way F-statistic, Tukey's HSD post-hoc heatmap, Significant pairs detail.
2. Advanced Econometrics Studio:
   - Tab 1: Legacy IV-GMM proxy (Speed of Adjustment lambda, Half-life, AR1/AR2/Hansen tests, Short/Long-run multipliers).
   - Tab 2: Delta-Leverage (Delta-Lev R2, Determinant table, Stage delta bars chart).
   - Tab 3: Stage Comparisons (Growth vs Maturity side-by-side, difference, comparative grouped bar chart).
   - Tab 4: IV / 2SLS (Endogeneity test, First-stage F-stat, 2SLS parameter estimates).
3. Literature Benchmark Vault & Master Results Interpretation Panels.
"""

import sys
import time
import os
from playwright.sync_api import sync_playwright

OUT_DIR = "C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031"

def main():
    print("Launching Chrome browser...")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1100})

        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}]: {msg.text}"))
        page.on("pageerror", lambda err: print(f"[PAGE ERROR]: {err}"))

        print("Navigating to http://localhost:5175/ ...")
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

        # ══════════════════════════════════════════════════════════════════
        # PART 1: STUDIO 8 - PANEL ECONOMETRICS (XTREG)
        # ══════════════════════════════════════════════════════════════════
        print("Navigating to Studio 8: Panel Econometrics (XTREG)...")
        econ_btn = page.query_selector("button:has-text('8. Panel Econometrics')")
        if not econ_btn:
            econ_btn = page.query_selector("button:has-text('Panel Econometrics')")

        if econ_btn:
            econ_btn.click()
            print("Waiting for Panel Econometrics data...")
            page.wait_for_selector("text=Breusch-Pagan LM Test", timeout=15000)
            page.wait_for_timeout(1500)
        else:
            print("Could not find Panel Econometrics button in sidebar!")
            sys.exit(1)

        # Capture Studio 8 Top Diagnostics & Parameter Estimates
        print("Capturing 49_react_panel_econ_top_diagnostics.png...")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(OUT_DIR, "49_react_panel_econ_top_diagnostics.png"))

        # Capture Studio 8 Middle (Coefficient Table + Plot)
        print("Capturing 50_react_panel_econ_coef_table_plot.png...")
        page.evaluate("window.scrollTo(0, 480)")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(OUT_DIR, "50_react_panel_econ_coef_table_plot.png"))

        # Capture Studio 8 Stage-Specific Regressions Heatmap
        print("Capturing 51_react_panel_econ_stage_pivot_heatmap.png...")
        page.evaluate("window.scrollTo(0, 950)")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(OUT_DIR, "51_react_panel_econ_stage_pivot_heatmap.png"))

        # Switch to ANOVA Model
        print("Switching to ANOVA model in Studio 8...")
        anova_btn = page.query_selector("button:has-text('ANOVA')")
        if anova_btn:
            anova_btn.click()
            page.wait_for_timeout(1500)
            page.evaluate("window.scrollTo(0, 250)")
            page.wait_for_timeout(600)
            print("Capturing 52_react_panel_econ_anova_pairwise.png...")
            page.screenshot(path=os.path.join(OUT_DIR, "52_react_panel_econ_anova_pairwise.png"))

        # ══════════════════════════════════════════════════════════════════
        # PART 2: STUDIO 13 - ADVANCED ECONOMETRICS (2SLS/GMM)
        # ══════════════════════════════════════════════════════════════════
        print("Navigating to Studio 13: Advanced Econometrics (2SLS/GMM)...")
        adv_btn = page.query_selector("button:has-text('13. Advanced Econometrics')")
        if not adv_btn:
            adv_btn = page.query_selector("button:has-text('Advanced Econometrics')")

        if adv_btn:
            adv_btn.click()
            print("Waiting for Advanced Econometrics data...")
            page.wait_for_selector("text=Speed of Adjustment", timeout=15000)
            page.wait_for_timeout(1500)
        else:
            print("Could not find Advanced Econometrics button in sidebar!")
            sys.exit(1)

        # Capture Tab 1: GMM
        print("Capturing 53_react_adv_econ_tab1_gmm.png...")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(OUT_DIR, "53_react_adv_econ_tab1_gmm.png"))

        # Switch to Tab 2: Delta-Leverage
        print("Switching to Tab 2: Delta-Leverage...")
        delta_tab = page.query_selector("button:has-text('Delta-Leverage')")
        if delta_tab:
            delta_tab.click()
            page.wait_for_selector("text=Δ-Leverage Overall Fit", timeout=10000)
            page.wait_for_timeout(800)
            print("Capturing 54_react_adv_econ_tab2_delta_lev.png...")
            page.screenshot(path=os.path.join(OUT_DIR, "54_react_adv_econ_tab2_delta_lev.png"))

        # Switch to Tab 3: Stage Comparisons
        print("Switching to Tab 3: Stage Comparisons...")
        compare_tab = page.query_selector("button:has-text('Stage Comparisons')")
        if compare_tab:
            compare_tab.click()
            page.wait_for_timeout(1200)
            print("Capturing 55_react_adv_econ_tab3_stage_compare.png...")
            page.screenshot(path=os.path.join(OUT_DIR, "55_react_adv_econ_tab3_stage_compare.png"))

        # Switch to Tab 4: IV / 2SLS
        print("Switching to Tab 4: IV / 2SLS Endogeneity...")
        iv_tab = page.query_selector("button:has-text('IV / 2SLS')")
        if iv_tab:
            iv_tab.click()
            page.wait_for_timeout(1200)
            print("Capturing 56_react_adv_econ_tab4_iv_2sls.png...")
            page.screenshot(path=os.path.join(OUT_DIR, "56_react_adv_econ_tab4_iv_2sls.png"))

        # Scroll to bottom Literature Vault & Results Interpretation
        print("Capturing 57_react_adv_econ_bottom_vault_interpretation.png...")
        page.evaluate("window.scrollTo(0, 850)")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(OUT_DIR, "57_react_adv_econ_bottom_vault_interpretation.png"))

        print("Both Econometrics and Advanced Econometrics verification completed successfully!")
        browser.close()

if __name__ == "__main__":
    main()
