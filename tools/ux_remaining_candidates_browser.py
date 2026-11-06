import os
import shutil
"""Real UI checks for distribution filters, short analysis guidance and builder jumps.

Use a disposable loopback API only. Uploads a synthetic 600-row fixture.
"""

import argparse
import io
import json
import time
from pathlib import Path

import polars as pl
from playwright.sync_api import expect, sync_playwright
from browser_navigation import navigation_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-candidates-two/after")
    )
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Use a disposable loopback API only")
    args.output.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH") or shutil.which("chromium") or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        page = browser.new_page(
            viewport={"width": 1440, "height": 1000}, locale="ko-KR"
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        profile = page.request.get(args.url + "/api/me").json()
        profile["preferences"].update(
            language="ko",
            theme="light",
            navigation_position="top",
            auto_recommend=False,
            default_page="builder",
        )
        assert page.request.patch(
            args.url + "/api/me",
            data={k: profile[k] for k in ["display_name", "preferences", "revision"]},
        ).ok
        n = 600
        frame = pl.DataFrame(
            {
                **{
                    f"metric_{i:03d}": [
                        (j + i) % 100 if i != 1 or j % 2 else None for j in range(n)
                    ]
                    for i in range(24)
                },
                "region": ["A", "B", "C"] * (n // 3),
                "observed_at": pl.datetime_range(
                    pl.datetime(2026, 1, 1),
                    pl.datetime(2026, 1, 25, 23),
                    interval="1h",
                    eager=True,
                ),
            }
        )
        buffer = io.BytesIO()
        frame.write_parquet(buffer)
        name = f"컬럼 탐색·차트 설정 · {time.time_ns()}.parquet"
        response = page.request.post(
            args.url + "/api/datasets",
            multipart={
                "file": {
                    "name": name,
                    "mimeType": "application/octet-stream",
                    "buffer": buffer.getvalue(),
                }
            },
            timeout=120000,
        )
        assert response.ok, response.text()
        shots = []

        def shot(file, note):
            page.wait_for_function(
                """()=>[...document.querySelectorAll('.distribution-mini-placeholder')].every(node=>{
              const box=node.getBoundingClientRect(),list=node.closest('.distribution-column-list')?.getBoundingClientRect();
              return !list||box.height===0||box.top>=innerHeight||box.bottom<=0||box.top>=list.bottom||box.bottom<=list.top;
            })""",
                timeout=30000,
            )
            page.wait_for_timeout(200)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=str(args.output / file))
            shots.append({"file": file, "note": note, **page.viewport_size})

        def theme(value):
            page.evaluate(
                "value=>{document.documentElement.dataset.theme=value;window.dispatchEvent(new Event('prism-theme-change'));}",
                value,
            )

        try:
            page.goto(args.url + "/?view=work")
            page.locator("#library-data-tab").click()
            page.locator(".dataset-list button").filter(has_text=name).click()
            navigation_item(page, "데이터 탐색").click()
            page.get_by_role("button", name="분포", exact=True).click()
            expect(page.locator(".explorer-histogram")).to_be_visible(timeout=30000)
            card = page.locator(".distribution-column-card").filter(
                has=page.locator("strong", has_text="metric_001")
            )
            expect(card).to_contain_text("결측 50%", timeout=30000)
            card.click()
            expect(page.locator(".explorer-detail-heading h3")).to_have_text(
                "metric_001"
            )
            shot(
                "01-distribution-light.png",
                "Source ordinal, selected check and analyzed-row missing percentage",
            )
            types = page.get_by_role("combobox", name="컬럼 유형", exact=True)
            types.select_option("temporal")
            expect(page.locator(".distribution-column-card")).to_have_count(1)
            expect(page.locator(".distribution-column-card strong")).to_have_text(
                "observed_at"
            )
            expect(page.locator(".explorer-detail-heading h3")).to_have_text(
                "metric_001"
            )
            expect(
                page.locator(".distribution-column-card svg.distribution-mini")
            ).to_be_visible(timeout=30000)
            shot(
                "02-temporal-filter.png",
                "Type filter preserves selected detail and source ordinal",
            )
            page.get_by_role("button", name="선택 컬럼으로 이동", exact=True).click()
            expect(types).to_have_value("all")
            expect(card).to_be_focused()
            card.press("ArrowDown")
            expect(page.locator(".explorer-detail-heading h3")).to_have_text(
                "metric_002"
            )
            types.select_option("numeric")
            search = page.get_by_role("searchbox", name="컬럼 검색", exact=True)
            search.fill("region")
            expect(
                page.get_by_text("일치하는 컬럼이 없습니다.", exact=True)
            ).to_be_visible()
            page.get_by_role("button", name="필터 초기화", exact=True).click()
            expect(types).to_have_value("all")
            expect(search).to_have_value("")
            types.select_option("categorical")
            expect(page.locator(".distribution-column-card strong")).to_have_text(
                "region"
            )
            page.locator(".distribution-column-card").click()
            expect(page.locator(".explorer-detail-heading h3")).to_have_text("region")
            types.select_option("numeric")
            page.get_by_role("button", name="선택 컬럼으로 이동", exact=True).click()
            located = page.locator(".distribution-column-card").filter(
                has=page.locator("strong", has_text="region")
            )
            expect(located).to_be_focused()
            expect(located).to_be_in_viewport()
            located.click(trial=True)
            assert page.locator(".distribution-column-list").evaluate(
                "node=>node.scrollTop>1000"
            )
            expect(page.locator(".explorer-categories")).to_be_visible(timeout=30000)
            theme("dark")
            shot("03-distribution-dark.png", "Dark theme and focus/selection contrast")
            theme("light")
            navigation_item(page, "기술통계·분포").click()
            expect(page.locator(".analysis-input-rule")).to_contain_text(
                "전체 컬럼 선택 가능", timeout=30000
            )
            help = page.locator(".analysis-method-guidance details")
            expect(help).not_to_have_attribute("open", "")
            rule = page.locator(".analysis-input-rule")
            rule.scroll_into_view_if_needed()
            shot(
                "04-analysis-short.png",
                "Short visible input rule; long explanation retained under existing help",
            )
            help.locator("summary").click()
            expect(help).to_contain_text("30개 제한 없이 전체 컬럼")
            shot(
                "05-analysis-help.png",
                "Expanded input contract and theory/reference remain accessible",
            )
            navigation_item(page, "차트 빌더").click()
            page.set_viewport_size({"width": 390, "height": 844})
            nav = page.get_by_role("navigation", name="차트 빌더 영역 이동", exact=True)
            expect(nav).to_be_visible()
            expect(page.locator(".chart-canvas")).to_be_visible(timeout=30000)
            chart = page.locator(".chart-canvas").element_handle()
            nav.get_by_role("button", name="차트 설정", exact=True).click()
            expect(page.locator(".builder-layout>.config-panel")).to_be_focused()
            expect(page.locator(".builder-layout .config-title")).to_be_in_viewport()
            shot(
                "06-mobile-settings.png",
                "One-click settings access without hiding/remounting the preview",
            )
            title = page.locator('.builder-layout>.config-panel input[maxlength="120"]')
            assert chart.evaluate(
                "node=>node.isConnected"
            ), "Jump must preserve the chart"
            with page.expect_response(
                lambda r: r.url.endswith("/chart")
                and r.request.method == "POST"
                and r.status == 200
            ):
                title.fill("모바일 변경 확인")
            expect(page.locator(".chart-canvas")).to_be_visible()
            chart = page.locator(".chart-canvas").element_handle()
            nav.get_by_role("button", name="미리보기", exact=True).click()
            expect(page.locator(".chart-preview")).to_be_focused()
            expect(page.locator(".preview-heading h2")).to_have_text("모바일 변경 확인")
            expect(page.locator(".chart-canvas")).to_be_in_viewport()
            assert chart.evaluate(
                "node=>node.isConnected"
            ), "Jump must not remount the chart"
            shot(
                "07-mobile-preview.png",
                "Back to the same chart with edited title preserved",
            )
            theme("dark")
            shot("08-mobile-dark.png", "Mobile dark-theme section navigation")
            theme("light")
            page.set_viewport_size({"width": 780, "height": 1000})
            nav.get_by_role("button", name="차트 설정", exact=True).click()
            expect(page.locator(".builder-layout .config-title")).to_be_in_viewport()
            shot(
                "09-tablet-settings.png",
                "Tablet settings access below fixed application header",
            )
            page.set_viewport_size({"width": 1440, "height": 1000})
            expect(nav).to_be_hidden()
            assert not errors, errors
            (args.output / "result.json").write_text(
                json.dumps(
                    {
                        "rows": n,
                        "columns": 26,
                        "type_filter_and_recovery": True,
                        "keyboard_navigation": True,
                        "observed_missing_percent": 50,
                        "analysis_contract_preserved": True,
                        "builder_jumps_without_chart_remount": True,
                        "page_errors": errors,
                        "screenshots": shots,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            )
            print(
                "PASS: types/missing/recovery/keyboard, concise analysis + help, mobile/tablet jumps preserve chart"
            )
        except Exception:
            page.screenshot(path=str(args.output / "failure.png"))
            (args.output / "failure.html").write_text(page.content())
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
