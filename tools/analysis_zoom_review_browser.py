"""Compare analysis guide, settings and results at 100%, 80% and 50% zoom-equivalent viewports.

Keeps the rendered device screenshot at 1440x900 while scaling the CSS viewport
and device pixel ratio together. Uses the actual local API and fresh disposable data.
"""

import argparse
import json
import math
import shutil
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from chart_analysis_review.runtime import Review, execute_analysis
from browser_navigation import navigation_item
from browser_inputs import select_value

ZOOMS = [("100", 1440, 900, 1.0), ("80", 1800, 1125, 0.8), ("50", 2880, 1800, 0.5)]


def dataset(rows=48):
    values = ["hours,score,group"]
    for i in range(rows):
        group = "A" if i < rows // 2 else "B"
        hours = i / 4
        score = 20 + hours * 1.8 + (2.2 if group == "B" else 0) + math.sin(i) * 1.3
        values.append(f"{hours:.2f},{score:.4f},{group}")
    return ("\n".join(values) + "\n").encode()


def guide(page, url):
    page.goto(url + "/?view=work", wait_until="networkidle")
    navigation_item(page, "Analysis guide").click()
    expect(page.locator(".analysis-guide")).to_be_visible(timeout=30000)


def choose(page, key):
    control = page.locator(f'[data-guide-option="{key}"]')
    expect(control).to_be_visible(timeout=30000)
    control.click()


def capture(page, out, name, report, zoom, top=True):
    path = out / f"{zoom}-{name}.png"
    if top:
        page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=str(path), scale="device")
    assert path.stat().st_size > 10000, path
    dims = page.evaluate(
        """()=>({iw:innerWidth,ih:innerHeight,dpr:devicePixelRatio,
      main:document.querySelector('#main-content')?.getBoundingClientRect().width,
      guide:document.querySelector('.analysis-guide')?.getBoundingClientRect().width,
      rail:document.querySelector('.guide-context')?.getBoundingClientRect().width,
      question:document.querySelector('.guide-question-panel')?.getBoundingClientRect().width,
      settings:document.querySelector('.config-panel')?.getBoundingClientRect().width,
      result:document.querySelector('.analysis-results')?.getBoundingClientRect().width,
      goalColumns:document.querySelector('.guide-goals')?getComputedStyle(document.querySelector('.guide-goals')).gridTemplateColumns.split(' ').length:0,
      goalRows:document.querySelector('.guide-goals')?[...new Set([...document.querySelectorAll('.guide-goals>.guide-option')].map(el=>Math.round(el.getBoundingClientRect().top)))].length:0})"""
    )
    assert page.evaluate(
        "document.documentElement.scrollWidth<=innerWidth"
    ), f"horizontal overflow at {zoom}%: {dims}"
    if dims["guide"]:
        assert dims["guide"] >= min(
            dims["main"] - 100, 2300
        ), f"guide width is leaving large empty gutters at {zoom}%: {dims}"
    if zoom == "50" and name == "guide-shortlist":
        assert (
            dims["rail"] >= 270
        ), f"wide guide answer rail failed to grow at 50%: {dims}"
    report["screens"][path.name] = dims
    return path


def run(args):
    review = Review(97, args.dist, args.output)
    review.theme = "light"
    with review.server() as url, review.client(url) as client:
        review.profile(client)
        profile = client.get("/api/me").json()
        profile["preferences"].update(
            language="en",
            theme="light",
            default_page="statistics",
            auto_recommend=False,
        )
        client.patch(
            "/api/me",
            json={k: profile[k] for k in ("display_name", "preferences", "revision")},
        ).raise_for_status()
        review.upload(client, "zoom-review.csv", dataset())
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=shutil.which("chromium"), args=["--no-sandbox"]
            )
            report = {
                "zoom_equivalent": True,
                "physical_capture": [1440, 900],
                "screens": {},
                "page_errors": [],
            }
            for zoom, width, height, dpr in ZOOMS:
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    device_scale_factor=dpr,
                    locale="en-US",
                )
                page = context.new_page()
                page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
                guide(page, url)
                assert page.evaluate("innerWidth") == width
                capture(page, args.output, "guide-root", report, zoom)
                root_metrics = report["screens"][f"{zoom}-guide-root.png"]
                if zoom == "100":
                    assert (
                        root_metrics["goalColumns"] == 3
                        and root_metrics["goalRows"] == 3
                    ), root_metrics
                if zoom == "50":
                    assert (
                        root_metrics["goalColumns"] >= 5
                        and root_metrics["goalRows"] < 3
                    ), root_metrics
                choose(page, "compare")
                choose(page, "numeric")
                choose(page, "independent")
                choose(page, "two")
                expect(page.locator('[data-guide-method="ttest"]')).to_be_visible(
                    timeout=30000
                )
                capture(page, args.output, "guide-shortlist", report, zoom)
                page.locator('[data-guide-method="ttest"]').click()
                question = page.locator(".comparison-question")
                group = page.get_by_role("combobox", name="Group column", exact=True)
                if group.count():
                    if not group.input_value():
                        question.get_by_role(
                            "button", name="Choose a group column"
                        ).click()
                        select_value(group, "group")
                    if (
                        page.locator(
                            ".feature-selector input[type=checkbox]:checked"
                        ).count()
                        == 0
                    ):
                        question.get_by_role(
                            "button", name="Choose measurements"
                        ).click()
                        page.get_by_role("checkbox", name="score", exact=True).check()
                    confirm = question.get_by_role(
                        "button", name="Confirm these columns", exact=True
                    )
                    if confirm.count() and confirm.is_enabled():
                        confirm.click()
                expect(page.locator(".analysis-settings-disclosure")).to_be_visible(
                    timeout=30000
                )
                expect(page.locator(".config-panel")).to_be_visible(timeout=30000)
                expect(page.locator(".toast")).to_have_count(0, timeout=10000)
                page.locator(
                    ".analysis-settings-disclosure"
                ).scroll_into_view_if_needed()
                capture(page, args.output, "analysis-settings", report, zoom)
                execute_analysis(page, client)
                expect(
                    page.locator(".analysis-results .result-interpretation")
                ).to_be_visible(timeout=30000)
                expect(page.locator(".analysis-result-table")).to_be_visible(
                    timeout=30000
                )
                expect(page.locator(".toast")).to_have_count(0, timeout=10000)
                page.locator(".analysis-results").scroll_into_view_if_needed()
                capture(page, args.output, "analysis-results", report, zoom)
                page.locator(".analysis-result-table").evaluate(
                    "el=>el.scrollIntoView({block:'start'})"
                )
                capture(page, args.output, "analysis-table", report, zoom, top=False)
                context.close()
            browser.close()
    assert not report["page_errors"], report["page_errors"]
    (args.output / "zoom-report.json").write_text(json.dumps(report, indent=2))
    print(f"PASS: captured 100%, 80%, 50% zoom-equivalent screens at {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "frontend" / "dist")
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-analysis-zoom/after")
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if not (args.dist / "index.html").is_file():
        parser.error(f"Build missing: {args.dist}")
    run(args)


if __name__ == "__main__":
    main()
