"""Stateful UX regressions using actual local APIs, populated widgets and filters."""

import argparse, json, os, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not base.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Use a disposable loopback API")
    args.output.mkdir(parents=True, exist_ok=True)
    labels = json.loads(
        (
            Path(__file__).resolve().parents[1] / "frontend/src/locales/ko.json"
        ).read_text()
    )
    L = lambda key: labels.get(key, key)
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH")
            or pw.chromium.executable_path,
            args=["--no-sandbox"],
        )
        p = b.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        shots = []
        profile = p.request.get(base + "/api/me").json()
        profile["preferences"].update(
            language="ko",
            theme="light",
            auto_recommend=False,
            navigation_position="top",
        )
        assert p.request.patch(
            base + "/api/me",
            data={k: profile[k] for k in ["display_name", "preferences", "revision"]},
        ).ok
        rows = "month,region,revenue,cost\n" + "".join(
            f'2026-{i%12+1:02d}-01,{["서울","부산","도쿄","베를린"][i%4]},{300+i%700},{120+i%350}\n'
            for i in range(2400)
        )
        r = p.request.post(
            base + "/api/datasets",
            multipart={
                "file": {
                    "name": "영업 운영 실적.csv",
                    "mimeType": "text/csv",
                    "buffer": rows.encode(),
                }
            },
        )
        assert r.ok, r.text()
        source = r.json()["id"]
        for i in range(7):
            r = p.request.post(
                base + f"/api/datasets/{source}/pivot",
                data={
                    "name": f"지역별 비용 기준 {i+1}",
                    "rows": ["region"],
                    "column": "cost",
                    "value": "revenue",
                    "values": [str(120 + i), str(121 + i)],
                    "aggregation": "sum",
                },
            )
            assert r.ok, r.text()
        r = p.request.post(
            base + "/api/metrics",
            data={
                "name": "매출·비용 비율",
                "dataset_id": source,
                "data_policy": "snapshot",
                "measure": "revenue",
                "denominator": "cost",
                "calculation": "ratio",
                "unit": "배",
            },
        )
        assert r.ok, r.text()
        metric = r.json()
        widgets = []
        for i, (kind, x, y, title) in enumerate(
            [
                ("bar", "region", "revenue", "매출·비용 비율"),
                ("line", "month", "revenue", "월별 매출"),
                ("donut", "region", "revenue", "지역별 매출 비중"),
                ("horizontal", "region", "cost", "지역별 비용"),
                ("area", "month", "cost", "월별 비용"),
                ("funnel", "region", "revenue", "지역별 매출 순위"),
                ("bar", "region", "cost", "비용 비교"),
                ("line", "month", "revenue", "월평균 매출"),
                ("table", "region", "revenue", "실적 상세"),
            ]
        ):
            config = {
                "kind": "bar" if kind == "table" else kind,
                "x": x,
                "y": y,
                "title": title,
                "aggregation": "mean" if i == 7 else "sum",
                "time_unit": "month" if x == "month" else "raw",
            }
            if i == 0:
                config["metric"] = {"id": metric["id"], "version": 1}
            widgets.append(
                {
                    "id": "metric" if i == 0 else "w" + str(i),
                    "kind": "table" if kind == "table" else "chart",
                    "datasetId": source,
                    "config": config,
                    "tableColumns": ["month", "region", "revenue", "cost"],
                    "placed": True,
                    "wide": False,
                    "layout": {
                        "x": i % 3 * 404,
                        "y": i // 3 * 290,
                        "w": 390,
                        "h": 275,
                        "z": i + 1,
                    },
                }
            )
        board = "loaded-ux-" + str(time.time_ns())
        assert p.request.put(
            base + "/api/dashboards/" + board,
            data={"name": "영업 운영 보고서", "widgets": widgets},
        ).ok

        def go(key):
            navigation_item(p, L(key)).click()

        def shot(name):
            p.evaluate(
                "()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
            )
            p.screenshot(path=str(args.output / (name + ".png")))
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            shots.append(name + ".png")

        p.goto(base + "/?view=work&board=" + board)
        expect(p.locator(".chart-canvas")).to_have_count(8, timeout=30000)
        before = p.request.get(base + "/api/dashboards").json()
        before = next(v for v in before if v["id"] == board)
        first = p.locator('[data-widget-id="metric"]')
        trigger = first.get_by_role(
            "button", name="매출·비용 비율 · " + L("Metric provenance"), exact=True
        )
        first.hover()
        trigger.click()
        dialog = p.get_by_role("dialog", name=L("Metric provenance"), exact=True)
        expect(dialog).to_be_visible()
        assert dialog.evaluate('(n)=>n.closest(".canvas-item")===null')
        expect(dialog.get_by_text("배", exact=True)).to_be_visible()
        expect(
            dialog.get_by_text(
                L("Definition saved time is not the source data freshness time."),
                exact=True,
            )
        ).to_be_visible()
        close = dialog.get_by_role("button", name="닫기", exact=True)
        expect(close).to_be_focused()
        # The calculation basis is always shown, so focus stays trapped on the only control.
        expect(dialog.get_by_role("heading", name=L("Calculation basis"), exact=True)).to_be_visible()
        close.press("Shift+Tab")
        expect(close).to_be_focused()
        p.keyboard.press("Tab")
        expect(close).to_be_focused()
        shot("01-metric-information")
        p.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(trigger).to_be_focused()
        p.get_by_role("button", name="보고 보기", exact=True).click()
        expect(p.locator(".report-heading")).to_be_visible()
        for width, theme in [(1440, "dark"), (390, "light")]:
            p.set_viewport_size({"width": width, "height": 900})
            p.evaluate(
                '(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',
                theme,
            )
            first = p.locator('[data-widget-id="metric"]')
            # The theme change re-renders widgets; retry if the node is replaced mid-scroll.
            for attempt in range(3):
                try:
                    first.scroll_into_view_if_needed()
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    p.wait_for_timeout(300)
            first.hover()
            first.get_by_role(
                "button", name="매출·비용 비율 · " + L("Metric provenance"), exact=True
            ).click()
            expect(dialog).to_be_visible()
            box = dialog.bounding_box()
            assert (
                box["x"] >= 0
                and box["x"] + box["width"] <= width + 1
                and box["y"] >= 0
                and box["height"] < 900
            )
            shot(f"02-metric-information-{theme}-{width}")
            p.mouse.click(3, 3)
            expect(dialog).to_have_count(0)
            expect(p.locator(".report-heading")).to_be_visible()
        expect(p.locator(".report-reading")).to_be_visible()
        p.evaluate(
            "()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
        )
        # Reading widgets mount their content only once scrolled near the viewport.
        p.locator('[data-reading-widget-id="w8"]').scroll_into_view_if_needed()
        table = p.locator('[data-widget-id="w8"]')
        table.scroll_into_view_if_needed()
        cell = table.locator('[role=gridcell][data-cell-row="0"][data-cell-column="1"]')
        expect(cell).to_have_text("서울", timeout=20000)
        table.locator(".table-column-actions").filter(has_text="region").locator(
            ".table-column-filter"
        ).click()
        compact_filters = p.get_by_role("dialog", name=L("Filter and sort"), exact=True)
        select_value(
            compact_filters.get_by_label(L("Filter condition"), exact=True), "eq"
        )
        compact_filters.get_by_label(L("Filter value"), exact=True).fill("서울")
        compact_filters.get_by_role("button", name=L("Add filter"), exact=True).click()
        compact_filters.get_by_role("button", name="닫기", exact=True).click()
        expect(table.locator(".table-view-indicator")).to_be_visible()
        expect(table.locator(".table-condition-bar")).to_have_count(0)
        after = next(
            v
            for v in p.request.get(base + "/api/dashboards").json()
            if v["id"] == board
        )
        assert before == after, "Viewing metric information changed the saved board"
        p.keyboard.press("Escape")
        p.set_viewport_size({"width": 1440, "height": 700})
        go("데이터 관리")
        p.locator(f'.management-asset[data-dataset-id="{source}"]').click()
        p.evaluate("scrollTo(0,document.documentElement.scrollHeight)")
        old = p.evaluate("scrollY")
        assert old > 0
        p.locator(".management-detail").get_by_role(
            "button", name=L("Use in preprocessing"), exact=True
        ).click()
        expect(p.locator(".page-heading")).to_be_in_viewport()
        assert p.evaluate("scrollY") == 0
        shot("03-direct-preparation-transition")
        go("데이터 관리")
        p.locator(f'.management-asset[data-dataset-id="{source}"]').click()
        p.evaluate("scrollTo(0,document.documentElement.scrollHeight)")
        p.locator(".management-detail").get_by_role(
            "button", name=L("Explore dataset"), exact=True
        ).click()
        assert p.evaluate("scrollY") == 0
        p.locator("#main-content").get_by_role("tab", name="데이터", exact=True).click()
        viewport = p.locator(".dataset-viewport")
        cell = viewport.locator(
            '[role=gridcell][data-cell-row="0"][data-cell-column="1"]'
        )
        expect(cell).to_have_text("서울", timeout=20000)
        cell.click(button="right")
        p.get_by_role("menuitem", name=L("Filter to this value"), exact=True).click()
        expect(viewport.locator(".table-condition-chip")).to_have_count(1)
        viewport.locator(".table-sort-header").filter(has_text="revenue").click()
        viewport.locator(".table-sort-header").filter(has_text="revenue").click()
        viewport.locator(".table-column-actions").filter(has_text="cost").locator(
            ".table-column-filter"
        ).click()
        filters = p.get_by_role("dialog", name=L("Filter and sort"), exact=True)
        select_value(filters.get_by_label(L("Filter condition"), exact=True), "gt")
        filters.get_by_label(L("Filter value"), exact=True).fill("200")
        filters.get_by_role("button", name=L("Add filter"), exact=True).click()
        filters.get_by_role("button", name="닫기", exact=True).click()
        expect(
            viewport.locator('[role=gridcell][data-cell-row="0"][data-cell-column="2"]')
        ).to_have_text("996", timeout=20000)
        expect(viewport).to_have_attribute("aria-busy", "false")
        expect(viewport.locator(".table-condition-chip")).to_have_count(3)
        p.set_viewport_size({"width": 1440, "height": 1000})
        shot("04-applied-conditions")
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and len(r.request.post_data_json.get("table_filters", [])) == 1
        ) as response:
            viewport.locator(".table-condition-chip").filter(has_text="region").click()
        spec = response.value.request.post_data_json
        assert spec["table_filters"][0]["column"] == "cost" and spec["sort"] == [
            {
                "column": "revenue",
                "direction": "desc",
            }
        ]
        expect(viewport.locator(".table-controls-trigger")).to_be_focused()
        viewport.locator(".table-sort-chip").click()
        expect(viewport.locator(".table-condition-chip")).to_have_count(1)
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and not r.request.post_data_json.get("table_filters")
        ) as response:
            viewport.get_by_role(
                "button", name=L("Reset table view"), exact=True
            ).click()
        assert response.value.json()["total_rows"] == 2400
        expect(viewport.locator(".table-condition-bar")).to_have_count(0)
        viewport.locator(".table-controls-trigger").click()
        for column, operator, value in [
            ("cost", "gt", "200"),
            ("cost", "lt", "450"),
            ("revenue", "gt", "400"),
            ("revenue", "lt", "900"),
            ("region", "neq", "도쿄"),
        ]:
            select_value(filters.get_by_label(L("Filter column"), exact=True), column)
            select_value(
                filters.get_by_label(L("Filter condition"), exact=True), operator
            )
            filters.get_by_label(L("Filter value"), exact=True).fill(value)
            filters.get_by_role("button", name=L("Add filter"), exact=True).click()
        filters.get_by_role("button", name="닫기", exact=True).click()
        expect(viewport.locator(".table-condition-chip")).to_have_count(3)
        more = viewport.get_by_role(
            "button", name=L("Show all table conditions"), exact=True
        )
        expect(more).to_be_visible()
        more.click()
        expect(filters.locator(".table-active-filters>.button")).to_have_count(5)
        filters.get_by_role("button", name="닫기", exact=True).click()
        expect(
            viewport.locator('[role=gridcell][data-cell-row="0"][data-cell-column="2"]')
        ).not_to_have_text("…", timeout=20000)
        expect(viewport).to_have_attribute("aria-busy", "false")
        for width in [1440, 390]:
            p.set_viewport_size({"width": width, "height": 1000})
            shot(f"05-bounded-conditions-{width}")
        assert not errors, errors
        (args.output / "manifest.json").write_text(
            json.dumps(
                {
                    "screenshots": shots,
                    "page_errors": errors,
                    "rows": 2400,
                    "widgets": 9,
                    "original_scroll_y": old,
                    "source": "real local APIs; no model or SMTP calls",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        b.close()
        print(
            "PASS: unclipped accessible metric dialog; readonly report and focus; compact dashboard tables; direct route reset; actual filter/sort removal and full reset; bounded overflow; mobile."
        )


if __name__ == "__main__":
    main()
