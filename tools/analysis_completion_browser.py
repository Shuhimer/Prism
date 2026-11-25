"""Real regression completion lands at its heading; deliberate user navigation stays put.

Copies a production build and starts a disposable local API. Controlled requests
are continued to the real backend; no analysis responses are fabricated.
"""

import argparse
import math
import shutil
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from chart_analysis_review.runtime import Review, chromium
from browser_navigation import navigation_item
from browser_inputs import select_value
from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "frontend/dist")
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-completion-scroll")
    )
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="completion-scroll-dist-") as folder:
        dist = Path(folder) / "dist"
        shutil.copytree(args.dist, dist)
        r = Review(0, dist, out)
        r.report["viewport"] = {"width": 1440, "height": 900}
        try:
            with r.server() as url, r.client(url) as client:
                r.profile(client)
                rows = ["x1,x2,x3,x4,x5,x6,y"]
                for i in range(180):
                    x = [
                        math.sin(i * 0.11),
                        math.cos(i * 0.07),
                        i % 17,
                        i % 11,
                        math.sin(i * 0.37),
                        math.cos(i * 0.29),
                    ]
                    rows.append(
                        ",".join(
                            str(v)
                            for v in [
                                *x,
                                sum(v * (j + 1) for j, v in enumerate(x))
                                + math.sin(i * 0.71),
                            ]
                        )
                    )
                name = "Regression completion scroll.csv"
                r.upload(client, name, ("\n".join(rows) + "\n").encode())
                with sync_playwright() as pw:
                    browser, page = chromium(pw, r)
                    try:
                        page.goto(url + "/?view=work")
                        page.locator("#library-data-tab").click()
                        page.locator(".dataset-list button").filter(
                            has_text=name
                        ).click()
                        navigation_item(page, "Regression & classification").click()
                        picker = page.locator(".method-picker")
                        picker.locator(".picker-search input").fill("Linear regression")
                        picker.locator('[data-method-id="regression"]').click()
                        select_value(
                            page.get_by_role(
                                "combobox",
                                name="Outcome to explain or predict (Y)",
                                exact=True,
                            ),
                            "y",
                        )
                        for field in ["x1", "x2", "x3", "x4", "x5", "x6"]:
                            page.get_by_role("checkbox", name=field, exact=True).check()
                        page.locator(".analysis-optional-settings>summary").click()
                        page.locator(".analysis-persist-option input").check()
                        run = page.get_by_role(
                            "button", name="Run analysis", exact=True
                        )
                        expect(run).to_be_enabled(timeout=15000)
                        run.click()
                        expect(page.locator(".analysis-meta")).to_be_visible(
                            timeout=45000
                        )
                        page.wait_for_timeout(300)
                        section = page.locator(".analysis-results")
                        heading = section.locator(":scope>.section-heading")
                        meaning = section.locator(".result-interpretation").first
                        assert (
                            60 <= heading.bounding_box()["y"] < 120
                        ), heading.bounding_box()
                        assert (
                            meaning.bounding_box()["y"] >= 60
                            and meaning.bounding_box()["y"]
                            + meaning.bounding_box()["height"]
                            <= 900
                        ), meaning.bounding_box()
                        assert section.evaluate("(el)=>el===document.activeElement")
                        page.screenshot(
                            path=str(out / "01-regression-completion-start.png")
                        )
                        # Pause only the outbound request; the response and fitting remain real.
                        held = []
                        page.route(
                            "**/datasets/*/analysis?background=true",
                            lambda route: held.append(route),
                        )
                        page.locator(".analysis-edit-settings").click()
                        expect(run).to_be_enabled(timeout=15000)
                        run.click()
                        expect(page.locator(".analysis-progress")).to_be_visible()
                        assert len(held) == 1
                        page.mouse.move(1000, 600)
                        page.mouse.wheel(0, 700)
                        page.wait_for_timeout(200)
                        before = page.evaluate("scrollY")
                        assert before > 300, before
                        held.pop().continue_()
                        page.unroute("**/datasets/*/analysis?background=true")
                        expect(page.locator(".analysis-meta")).to_be_visible(
                            timeout=45000
                        )
                        page.wait_for_timeout(300)
                        assert heading.bounding_box()["y"] < 0, heading.bounding_box()
                        page.screenshot(path=str(out / "02-user-scroll-preserved.png"))
                        # Navigating to another retained page must not be pulled back on completion.
                        held = []
                        page.route(
                            "**/datasets/*/analysis?background=true",
                            lambda route: held.append(route),
                        )
                        page.locator(".analysis-edit-settings").click()
                        expect(run).to_be_enabled(timeout=15000)
                        run.click()
                        expect(page.locator(".analysis-progress")).to_be_visible()
                        navigation_item(page, "Explore data").click()
                        page.wait_for_timeout(100)
                        before = page.evaluate("scrollY")
                        with page.expect_response(
                            lambda response: "/analysis?background=true" in response.url
                        ) as submitted:
                            held.pop().continue_()
                        job = submitted.value.json()
                        page.unroute("**/datasets/*/analysis?background=true")
                        for _ in range(300):
                            state = client.get("/api/jobs/" + job["id"]).json()
                            if state["status"] in ["succeeded", "failed"]:
                                break
                            time.sleep(0.1)
                        assert state["status"] == "succeeded", state
                        page.wait_for_timeout(400)
                        expect(page.locator(".analysis-results")).not_to_be_visible()
                        assert page.evaluate("scrollY") == before
                        page.screenshot(
                            path=str(out / "03-user-navigation-preserved.png")
                        )
                        r.report["traffic_control"] = [
                            "Two outbound execute requests paused until after a real user scroll or page navigation, then continued to the real API."
                        ]
                        r.check(
                            "A real six-predictor regression with persisted model and simulation finishes at its heading/interpretation in a 1440x900 viewport"
                        )
                        r.check(
                            "User wheel navigation during execution suppresses completion scrolling; switching to another retained page stays there"
                        )
                    except Exception:
                        page.screenshot(path=str(out / "failure.png"), full_page=True)
                        raise
                    finally:
                        browser.close()
            r.finish()
            print("PASS", out)
        except Exception as error:
            r.finish(error)
            raise


if __name__ == "__main__":
    main()
