import os
import shutil
"""Real UI regression checks for lazy distributions, chart editing and report reading.

Requires a disposable loopback API. Creates only synthetic data and a test board.
"""

import argparse, base64, io, json, re, time
from pathlib import Path
import numpy as np
import polars as pl
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-ux-followup/screens")
    )
    args = p.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        p.error("Use a disposable loopback API only")
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH") or shutil.which("chromium") or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        page = browser.new_page(
            viewport={"width": 1600, "height": 1050}, locale="ko-KR"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        profile = page.request.get(args.url + "/api/me").json()
        profile["preferences"].update(
            language="ko",
            theme="light",
            auto_recommend=False,
            navigation_position="top",
            default_page="builder",
        )
        assert page.request.patch(
            args.url + "/api/me",
            data={k: profile[k] for k in ["display_name", "preferences", "revision"]},
        ).ok
        rng = np.random.default_rng(42)
        n = 2400
        frame = pl.DataFrame(
            {
                **{f"metric_{i:03d}": rng.normal(80 + i, 12, n) for i in range(310)},
                "region": ["서울", "부산", "도쿄"] * (n // 3),
                "time": pl.datetime_range(
                    pl.datetime(2026, 1, 1),
                    pl.datetime(2026, 4, 10, 23),
                    interval="1h",
                    eager=True,
                ),
            }
        )
        buffer = io.BytesIO()
        frame.write_parquet(buffer)
        fixture_name = f"분포 탐색 · 312컬럼 {time.time_ns()}.parquet"
        response = page.request.post(
            args.url + "/api/datasets",
            multipart={
                "file": {
                    "name": fixture_name,
                    "mimeType": "application/octet-stream",
                    "buffer": buffer.getvalue(),
                }
            },
            timeout=120000,
        )
        assert response.ok, response.text()
        dataset = response.json()["id"]
        requests = []
        page.on(
            "request",
            lambda r: (
                requests.append(r.post_data_json["column"])
                if r.method == "POST"
                and r.url.endswith("/distribution")
                and f"/datasets/{dataset}/" in r.url
                else None
            ),
        )
        shots = []

        def shot(name, note):
            page.wait_for_timeout(350)
            # Deferred off-screen widgets keep a placeholder until scrolled into view.
            expect(
                page.locator('.loading:visible:not([data-chart-deferred="true"] .loading)')
            ).to_have_count(0, timeout=30000)
            page.screenshot(path=str(args.output / (name + ".png")))
            shots.append(
                {
                    "file": name + ".png",
                    "note": note,
                    "width": page.viewport_size["width"],
                    "height": page.viewport_size["height"],
                }
            )

        def go(name):
            navigation_item(page, name).click()

        try:
            page.goto(args.url + "/?view=work")
            page.locator("#library-data-tab").click()
            page.locator(".dataset-list button").filter(has_text=fixture_name).click()
            go("데이터 탐색")
            page.get_by_role("tab", name="분포", exact=True).click()
            first = page.locator(".distribution-column-card").filter(
                has=page.locator("strong", has_text="metric_000")
            )
            expect(first.locator("svg")).to_be_visible(timeout=30000)
            expect(
                page.locator(".distribution-detail .explorer-histogram")
            ).to_be_visible()
            second = page.locator(".distribution-column-card").filter(
                has=page.locator("strong", has_text="metric_001")
            )
            expect(second.locator("svg")).to_be_visible(timeout=30000)
            initial = list(requests)
            assert len(set(initial)) < 15 and "metric_280" not in initial, initial
            assert requests.count("metric_000") == 1, requests
            second.click()
            expect(page.locator(".explorer-detail-heading h3")).to_have_text(
                "metric_001"
            )
            page.wait_for_timeout(200)
            assert requests.count("metric_001") == 1, requests
            shot(
                "01-distribution-light",
                "312 columns in source order; visible-only query; reused detail",
            )
            page.evaluate(
                "document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))"
            )
            shot("02-distribution-dark", "Same distributions in dark theme")
            page.evaluate(
                "document.documentElement.dataset.theme='light';window.dispatchEvent(new Event('prism-theme-change'))"
            )
            scroller = page.locator(".distribution-column-list")
            scroller.evaluate("(n)=>n.scrollTop=n.scrollHeight")
            expect(
                page.locator(".distribution-column-card")
                .filter(has=page.locator("strong", has_text="region"))
                .locator("svg")
            ).to_be_visible(timeout=30000)
            page.locator(".distribution-column-card").filter(
                has=page.locator("strong", has_text="region")
            ).click()
            expect(page.locator(".explorer-categories")).to_contain_text("서울")
            shot(
                "03-distribution-last",
                "Virtual list reaches the final columns and categorical proportions",
            )
            assert page.locator(".distribution-column-card").count() < 16
            search = page.get_by_role("searchbox", name="컬럼 검색", exact=True)
            search.fill("metric_280")
            page.locator(".distribution-column-card").click()
            expect(page.locator(".explorer-detail-heading h3")).to_have_text(
                "metric_280"
            )
            expect(
                page.locator(".distribution-detail .explorer-histogram")
            ).to_be_visible(timeout=30000)
            assert requests.count("metric_280") == 1
            search.fill("no-matching-column")
            expect(
                page.get_by_text("일치하는 컬럼이 없습니다.", exact=True)
            ).to_be_visible()
            search.fill("metric_280")
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator(".distribution-column-card").click()
            expect(
                page.locator(".distribution-detail .explorer-histogram")
            ).to_be_in_viewport()
            page.get_by_role("button", name="컬럼 목록", exact=True).click()
            expect(search).to_be_focused()
            page.locator(".distribution-column-card").click()
            shot(
                "04-distribution-mobile",
                "Search and selected detail on a narrow viewport",
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.set_viewport_size({"width": 1600, "height": 1050})
            # Fail just one requested column and recover through the explicit retry action.
            failures = [0]

            def fail_once(route):
                if (
                    route.request.post_data_json["column"] == "metric_290"
                    and failures[0] == 0
                ):
                    failures[0] += 1
                    route.fulfill(
                        status=500, json={"detail": "Synthetic transient error"}
                    )
                else:
                    route.continue_()

            page.route("**/distribution", fail_once)
            search.fill("metric_290")
            page.locator(".distribution-column-card").click()
            retry = page.locator(".distribution-detail").get_by_role(
                "button", name="다시 시도", exact=True
            )
            expect(retry).to_be_visible(timeout=30000)
            retry.click()
            expect(
                page.locator(".distribution-detail .explorer-histogram")
            ).to_be_visible(timeout=30000)
            page.unroute("**/distribution", fail_once)
            # Construct a substantial mixed report with the same materialized source.
            config = {
                "kind": "bar",
                "x": "region",
                "y": "metric_000",
                "aggregation": "mean",
                "title": "지역별 실적",
                "color": "#6c5ce7",
            }
            widgets = []
            kinds = [
                "bar",
                "line",
                "donut",
                "area",
                "scatter",
                "horizontal",
                "histogram",
                "box",
            ]
            for i, kind in enumerate(kinds):
                value = {
                    **config,
                    "kind": kind,
                    "title": [
                        "지역별 실적",
                        "시간별 실적 추이",
                        "지역별 구성",
                        "변동 추이",
                        "측정값 관계",
                        "지역 비교",
                        "실적 분포",
                        "지역별 산포",
                    ][i],
                }
                if kind in ["line", "area"]:
                    value.update(x="time", time_unit="day")
                if kind == "scatter":
                    value.update(x="metric_000", y="metric_001")
                if kind == "histogram":
                    value.update(x="metric_000")
                widgets.append(
                    {
                        "id": f"chart-{i}",
                        "kind": "chart",
                        "datasetId": dataset,
                        "config": value,
                        "placed": True,
                        "layout": {
                            "x": i % 3 * 420,
                            "y": i // 3 * 350,
                            "w": 405,
                            "h": 335,
                            "z": i + 1,
                        },
                    }
                )
            widgets.append(
                {
                    "id": "table",
                    "kind": "table",
                    "datasetId": dataset,
                    "config": {**config, "title": "원본 상세"},
                    "tableColumns": ["region", "time", "metric_000", "metric_001"],
                    "placed": True,
                    "layout": {"x": 840, "y": 700, "w": 405, "h": 335, "z": 9},
                }
            )
            widgets.append(
                {
                    "id": "notes",
                    "kind": "markdown",
                    "datasetId": "",
                    "config": {**config, "title": "보고 기준"},
                    "content": "## 운영 현황 보고\n2,400개 합성 관측 · 지역별 실적과 시간 추이를 함께 확인합니다.",
                    "placed": True,
                    "layout": {"x": 0, "y": 1050, "w": 825, "h": 260, "z": 10},
                }
            )
            from PIL import Image

            picture = io.BytesIO()
            Image.new("RGB", (640, 180), "#e6f0fa").save(picture, format="PNG")
            png = (
                "data:image/png;base64," + base64.b64encode(picture.getvalue()).decode()
            )
            widgets.append(
                {
                    "id": "image",
                    "kind": "image",
                    "datasetId": "",
                    "config": {**config, "title": "참고 이미지"},
                    "content": png,
                    "placed": True,
                    "layout": {"x": 840, "y": 1050, "w": 405, "h": 260, "z": 11},
                }
            )
            widgets.append(
                {
                    "id": "background",
                    "kind": "background",
                    "datasetId": "",
                    "config": {**config, "title": "배경"},
                    "content": png,
                    "placed": True,
                    "layout": {"x": 0, "y": 0, "w": 1260, "h": 1320, "z": -1},
                }
            )
            board_id = "ux-candidates-" + dataset[:8]
            response = page.request.put(
                args.url + "/api/dashboards/" + board_id,
                data={"name": "운영 현황 · 지역 및 시간별 보고", "widgets": widgets},
            )
            assert response.ok, response.text()
            # Slow startup must not expose a placeholder canvas that discards the fit.
            held = []
            startup = re.compile(r"/api/(me|capabilities|dashboards)$")
            release = []

            def hold(route):
                if release:
                    route.continue_()
                else:
                    held.append(route)

            page.route(startup, hold)
            page.goto(args.url + "/?board=" + board_id)
            fit = page.get_by_role("button", name="전체 위젯 맞춤", exact=True)
            page.wait_for_timeout(1000)
            expect(fit).to_have_count(0)
            release.append(True)
            for route in held:
                route.continue_()
            # Off-screen widgets stay deferred until the canvas brings them into view.
            fit.click()
            expect(page.locator(".canvas-stage .chart-canvas")).to_have_count(
                8, timeout=30000
            )
            expect(fit).to_have_attribute("aria-pressed", "true")
            page.get_by_role("button", name="차트 편집", exact=True).first.click()
            dialog = page.get_by_role("dialog", name="차트 편집", exact=True)
            save = dialog.locator(".chart-dialog-footer").get_by_role(
                "button", name="저장", exact=True
            )
            expect(save).to_be_enabled(timeout=30000)
            chart = dialog.locator(".chart-canvas")
            assert chart.bounding_box()["height"] >= 450
            expect(save).to_be_in_viewport()
            dialog.get_by_role("button", name="닫기", exact=True).click(trial=True)
            shot(
                "05-chart-editor-desktop",
                "Larger sticky preview and persistent save action",
            )
            content = dialog.locator(".chart-dialog-content")
            content.evaluate("(n)=>n.scrollTop=n.scrollHeight")
            expect(save).to_be_in_viewport()
            expect(chart).to_be_in_viewport()
            shot(
                "06-chart-editor-scrolled",
                "One content scroll, preview remains visible at lower controls",
            )
            page.set_viewport_size({"width": 1440, "height": 650})
            expect(save).to_be_in_viewport()
            dialog.get_by_role("button", name="닫기", exact=True).click(trial=True)
            shot(
                "07-chart-editor-short",
                "Save action remains visible on a short desktop viewport",
            )
            page.set_viewport_size({"width": 390, "height": 844})
            expect(save).to_be_in_viewport()
            dialog.get_by_role("button", name="닫기", exact=True).click(trial=True)
            shot("08-chart-editor-mobile", "Narrow editor preserves its footer action")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.set_viewport_size({"width": 1600, "height": 1050})
            dialog.get_by_label("차트 제목", exact=True).fill("지역별 실적 · 편집 완료")
            save.click()
            expect(dialog).to_have_count(0)
            for _ in range(100):
                before = next(
                    b
                    for b in page.request.get(args.url + "/api/dashboards").json()
                    if b["id"] == board_id
                )
                if before["widgets"][0]["config"]["title"] == "지역별 실적 · 편집 완료":
                    break
                page.wait_for_timeout(100)
            else:
                raise AssertionError("Edited chart was not persisted")
            # Automatic mobile reading is a viewing projection, never a saved re-layout.
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(args.url + "/?view=report&board=" + board_id)
            items = page.locator(".report-reading-item")
            expect(items).to_have_count(11, timeout=30000)
            # The reading column defers off-screen charts; scroll through once to open each.
            for index in range(11):
                items.nth(index).scroll_into_view_if_needed()
                expect(items.nth(index)).not_to_have_attribute("data-chart-deferred", "true")
            expect(page.locator(".report-reading-item .chart-canvas")).to_have_count(
                8, timeout=30000
            )
            expect(page.locator(".loading:visible")).to_have_count(0, timeout=30000)
            assert (
                page.locator('[data-widget-id="chart-0"]').bounding_box()["width"]
                >= 330
            )
            assert (
                page.locator('[data-widget-id="chart-0"]').bounding_box()["height"]
                >= 320
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            shot(
                "09-mobile-reading",
                "Default narrow report: readable vertical widgets, same interactive filters",
            )
            page.get_by_role("button", name="캔버스", exact=True).click()
            expect(page.locator(".canvas-stage")).to_be_visible()
            shot(
                "10-mobile-canvas", "Explicit canvas view preserves the authored layout"
            )
            page.get_by_role("button", name="읽기 보기", exact=True).click()
            expect(page.locator(".report-reading-item")).to_have_count(11)
            subject = page.locator('[data-widget-id="chart-0"]')
            subject.get_by_role("button", name="항목 선택", exact=True).click()
            with page.expect_response(
                lambda r: "/chart" in r.url
                and r.request.method == "POST"
                and r.request.post_data_json.get("kind") == "line"
                and bool(r.request.post_data_json.get("cross_filters")),
                timeout=30000,
            ) as linked:
                subject.get_by_role("combobox").select_option("0")
            assert linked.value.json()["source_rows"] == 800, linked.value.json()
            # Scroll the reading wrapper first; a deferred widget has no rendered body yet.
            page.locator('[data-reading-widget-id="table"]').scroll_into_view_if_needed()
            table = page.locator('[data-widget-id="table"]')
            table.scroll_into_view_if_needed()
            expect(table.get_by_role("grid")).to_have_attribute(
                "aria-rowcount", "801", timeout=30000
            )
            expect(page.locator(".filter-chip")).to_be_in_viewport()
            shot(
                "11-reading-linked-table",
                "Reading view carries the selected region into the table and other charts",
            )
            page.set_viewport_size({"width": 1600, "height": 1050})
            page.goto(args.url + "/?view=report&board=" + board_id)
            expect(page.locator(".canvas-stage")).to_be_visible(timeout=30000)
            page.get_by_role("button", name="읽기 보기", exact=True).click()
            expect(page.locator(".report-reading-item")).to_have_count(11)
            shot(
                "12-desktop-reading",
                "Reading view is also available explicitly on desktop",
            )
            after = next(
                b
                for b in page.request.get(args.url + "/api/dashboards").json()
                if b["id"] == board_id
            )
            assert (
                before["widgets"] == after["widgets"]
                and before["revision"] == after["revision"]
            )
            page.goto(args.url + "/?board=" + board_id)
            page.get_by_role("button", name="보고 보기", exact=True).click()
            page.get_by_role("button", name="읽기 보기", exact=True).click()
            reading = page.locator(".report-reading-item")
            expect(reading).to_have_count(11, timeout=30000)
            for index in range(11):
                reading.nth(index).scroll_into_view_if_needed()
                expect(reading.nth(index)).not_to_have_attribute("data-chart-deferred", "true")
            expect(page.locator(".report-reading .chart-canvas")).to_have_count(
                8, timeout=30000
            )
            expect(page.locator(".loading:visible")).to_have_count(0, timeout=30000)
            page.get_by_role("button", name="내보내기", exact=True).click()
            with page.expect_download(timeout=60000) as download:
                page.get_by_role("button", name="대시보드 PNG", exact=True).click()
            image_path = args.output / "reading-export.png"
            download.value.save_as(str(image_path))
            from PIL import Image

            with Image.open(image_path) as exported:
                export_size = exported.size
                assert exported.height > exported.width * 2, export_size
            assert 'exporting' not in (page.locator('#dashboard-export').get_attribute('class') or '').split()
            assert not errors, errors
            result = {
                "source_rows": n,
                "columns": 312,
                "initial_distribution_queries": initial,
                "total_distribution_queries": len(requests),
                "unrendered_columns_not_queried": True,
                "selected_preview_deduplicated": True,
                "error_retry": True,
                "reading_widgets": 11,
                "linked_rows": 800,
                "board_layout_unchanged": True,
                "reading_png_size": export_size,
                "page_errors": errors,
                "screenshots": shots,
            }
            (args.output / "result.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2)
            )
            print(
                "PASS: 312-column lazy/cache/retry, persistent chart save/preview at three sizes, automatic mobile and explicit desktop reading, real cross-filter, unchanged saved board"
            )
        except Exception:
            page.screenshot(path=str(args.output / "failure.png"))
            (args.output / "failure-dom.txt").write_text(
                page.locator("body").aria_snapshot()
            )
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
