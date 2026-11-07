"""Typed table actions and five-level sorting against disposable local APIs."""

import argparse
import io
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
import polars as pl
from playwright.sync_api import sync_playwright, expect
from browser_inputs import select_value
from browser_navigation import navigation_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not base.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Disposable loopback API required")
    args.output.mkdir(parents=True, exist_ok=True)
    labels = json.loads(
        (
            Path(__file__).resolve().parents[1] / "frontend/src/locales/ko.json"
        ).read_text()
    )
    L = lambda key: labels.get(key, key)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH")
            or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        p = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        screenshots = []
        observations = {}
        p.on("pageerror", lambda error: errors.append(str(error)))
        profile = p.request.get(base + "/api/me").json()
        profile["preferences"].update(
            language="ko",
            theme="light",
            navigation_position="top",
            auto_recommend=False,
        )
        assert p.request.patch(
            base + "/api/me",
            data={k: profile[k] for k in ["display_name", "preferences", "revision"]},
        ).ok
        rows = [
            {
                "region": ["서울", "부산", "서울"][i % 3],
                "team": ["영업", "기획"][i % 2],
                "amount": 100 + i,
                "score": i % 5,
                "sequence": i,
                "day": date(2026, 1, 1) + timedelta(days=i),
                "at": datetime(2026, 1, 1, 12, 30) + timedelta(hours=i),
                "active": i % 2 == 0,
                **{f"measure_{j}": i * (j + 1) % 97 for j in range(24)},
            }
            for i in range(120)
        ]
        data = io.BytesIO()
        pl.DataFrame(rows).write_parquet(data)
        response = p.request.post(
            base + "/api/datasets",
            multipart={
                "file": {
                    "name": "지역별 영업 실적.parquet",
                    "mimeType": "application/octet-stream",
                    "buffer": data.getvalue(),
                }
            },
        )
        assert response.ok, response.text()
        source = response.json()["id"]
        p.goto(base + "/?view=work")
        navigation_item(p, L("데이터 탐색")).click()
        p.locator(".dataset-list").get_by_role("button").filter(
            has_text="지역별 영업 실적.parquet"
        ).first.click()
        p.locator("#main-content").get_by_role(
            "button", name="데이터", exact=True
        ).click()
        viewport = p.locator(".dataset-viewport")
        grid = viewport.get_by_role("grid")
        dialog = p.get_by_role("dialog", name=L("Filter and sort"), exact=True)

        def cell(column):
            return viewport.locator(f'[data-cell-row="0"][data-cell-column="{column}"]')

        def header(column):
            return (
                viewport.locator(".table-column-actions")
                .filter(has_text=column)
                .locator(".table-column-filter")
            )

        def reset():
            viewport.locator(".table-controls-trigger").click()
            dialog.get_by_role("button", name=L("Reset table view"), exact=True).click()
            dialog.get_by_role("button", name=L("닫기"), exact=True).click()
            expect(grid).to_have_attribute("aria-rowcount", "121", timeout=15000)

        def shot(name):
            p.evaluate(
                "()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
            )
            expect(viewport).to_have_attribute("aria-busy", "false")
            expect(viewport.get_by_title(L("불러오는 중"), exact=True)).to_have_count(
                0, timeout=20000
            )
            expect(viewport.locator(".header-summary-loading")).to_have_count(
                0, timeout=20000
            )
            expect(viewport.locator(".header-summary-retry")).to_have_count(0)
            p.screenshot(path=str(args.output / (name + ".png")))
            screenshots.append(name + ".png")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

        expect(cell(0)).to_have_text("서울", timeout=15000)
        cell(0).focus()
        p.keyboard.press("Shift+F10")
        expect(
            p.get_by_role("menuitem", name=L("Contains this text"), exact=True)
        ).to_be_visible()
        shot("01-text-cell-actions")
        p.keyboard.press("Escape")
        expect(cell(0)).to_be_focused()
        cell(0).click(button="right")
        p.get_by_role(
            "menuitem", name=L("Does not contain this text"), exact=True
        ).click()
        expect(grid).to_have_attribute("aria-rowcount", "41", timeout=15000)
        reset()
        expect(cell(2)).to_have_text("100", timeout=15000)
        cell(2).click(button="right")
        expect(
            p.get_by_role("menuitem", name=L("Greater than this value"), exact=True)
        ).to_be_visible()
        expect(
            p.get_by_role("menuitem", name=L("Contains this text"), exact=True)
        ).to_have_count(0)
        shot("02-numeric-cell-actions")
        p.get_by_role("menuitem", name=L("Greater than this value"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "120", timeout=15000)
        reset()
        header("amount").click()
        expect(dialog.get_by_label(L("Filter value"), exact=True)).to_have_attribute(
            "type", "number"
        )
        expect(
            dialog.get_by_label(L("Filter condition"), exact=True).locator(
                "option[value=contains]"
            )
        ).to_have_count(0)
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "")
        expect(dialog.get_by_label(L("Filter condition"), exact=True)).to_have_value(
            "eq"
        )
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "gte")
        dialog.get_by_label(L("Filter value"), exact=True).fill("200")
        dialog.get_by_role("button", name=L("Add filter"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "21", timeout=15000)
        shot("03-numeric-header-filter")
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        reset()
        header("day").click()
        expect(dialog.get_by_label(L("Filter value"), exact=True)).to_have_attribute(
            "type", "date"
        )
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "lte")
        dialog.get_by_label(L("Filter value"), exact=True).fill("2026-01-02")
        dialog.get_by_role("button", name=L("Add filter"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "3", timeout=15000)
        shot("04-date-header-filter")
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        reset()
        viewport.locator(".table-controls-trigger").click()
        select_value(dialog.get_by_label(L("Filter column"), exact=True), "at")
        expect(dialog.get_by_label(L("Filter value"), exact=True)).to_have_attribute(
            "type", "datetime-local"
        )
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "lte")
        dialog.get_by_label(L("Filter value"), exact=True).fill("2026-01-01T14:30")
        dialog.get_by_role("button", name=L("Add filter"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "4", timeout=15000)
        shot("05-datetime-header-filter")
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        reset()
        # The editor can address offscreen columns without loading every cell.
        viewport.locator(".table-controls-trigger").click()
        select_value(dialog.get_by_label(L("Filter column"), exact=True), "active")
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "eq")
        select_value(dialog.get_by_label(L("Filter value"), exact=True), "false")
        dialog.get_by_role("button", name=L("Add filter"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "61", timeout=15000)
        observations["boolean_filter_focus"] = p.evaluate(
            "document.activeElement?.outerHTML"
        )
        shot("06-boolean-header-filter")
        dialog.get_by_role("button", name=L("Reset table view"), exact=True).click()
        for column in ["region", "team", "score", "amount", "sequence"]:
            select_value(dialog.get_by_label(L("Add sort column"), exact=True), column)
        levels = dialog.locator(".table-sort-level")
        expect(levels).to_have_count(5)
        expect(dialog.get_by_label(L("Add sort column"), exact=True)).to_be_disabled()
        shot("07-five-sort-priorities")
        select_value(
            dialog.get_by_label(
                L("Sort direction: {0}").replace("{0}", "amount"), exact=True
            ),
            "desc",
        )
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and r.request.post_data_json.get("sort", [{}])[0].get("column") == "team"
        ) as query:
            dialog.get_by_role(
                "button",
                name=L("Increase sort priority: {0}").replace("{0}", "team"),
                exact=True,
            ).click()
        observations["priority_move_focus_inside_dialog"] = dialog.evaluate(
            "(node)=>node.contains(document.activeElement)"
        )
        assert observations[
            "priority_move_focus_inside_dialog"
        ], "Sort reordering lost modal focus"
        p.keyboard.press("Tab")
        assert dialog.evaluate("(node)=>node.contains(document.activeElement)")
        spec = query.value.request.post_data_json
        assert [s["column"] for s in spec["sort"]] == [
            "team",
            "region",
            "score",
            "amount",
            "sequence",
        ]
        assert spec["sort"][3]["direction"] == "desc"
        expected = sorted(
            rows,
            key=lambda r: (
                r["team"],
                r["region"],
                r["score"],
                -r["amount"],
                r["sequence"],
            ),
        )
        actual = query.value.json()["rows"]
        assert [r["amount"] for r in actual] == [
            r["amount"] for r in expected[: len(actual)]
        ]
        dialog.get_by_role(
            "button", name=L("Remove sort: {0}").replace("{0}", "score"), exact=True
        ).click()
        expect(levels).to_have_count(4)
        expect(
            dialog.get_by_label(
                L("Sort direction: {0}").replace("{0}", "amount"), exact=True
            )
        ).to_be_focused()
        expect(dialog.get_by_label(L("Add sort column"), exact=True)).to_be_enabled()
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        expect(
            viewport.locator('[data-cell-row="0"][data-cell-column="2"]')
        ).not_to_have_text("…", timeout=15000)
        shot("08-sorted-result")
        viewport.locator(".table-controls-trigger").click()
        p.set_viewport_size({"width": 390, "height": 700})
        for field in levels.locator("select").all():
            box = field.bounding_box()
            container = dialog.bounding_box()
            assert (
                box["width"] >= 100
                and box["x"] >= container["x"]
                and box["x"] + box["width"] <= container["x"] + container["width"]
            ), box
        assert dialog.locator(".table-controls-body").evaluate(
            "(node)=>node.scrollHeight>node.clientHeight"
        )
        shot("09-sort-mobile")
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        p.set_viewport_size({"width": 1440, "height": 1000})
        p.evaluate(
            "()=>{document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'));}"
        )
        viewport.locator(".table-controls-trigger").click()
        shot("10-dark-sort-editor")
        p.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(viewport.locator(".table-controls-trigger")).to_be_focused()
        viewport.locator(".table-controls-trigger").click()
        dialog.get_by_role("button", name=L("Clear all sorts"), exact=True).click()
        expect(dialog.get_by_label(L("Add sort column"), exact=True)).to_be_focused()
        p.keyboard.press("Escape")  # Close the focused combobox list first.
        expect(dialog).to_be_visible()
        p.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(viewport.locator(".table-controls-trigger")).to_be_focused()
        # Header sort changes the actual server order without opening a dialog.
        sort_button = viewport.get_by_role(
            "button", name=L("Sort by {0}").replace("{0}", "amount"), exact=True
        )
        sort_button.click()
        expect(dialog).to_have_count(0)
        expect(
            viewport.locator('[data-cell-row="0"][data-cell-column="2"]')
        ).to_have_text("100", timeout=15000)
        sort_button.click()
        expect(dialog).to_have_count(0)
        expect(
            viewport.locator('[data-cell-row="0"][data-cell-column="2"]')
        ).to_have_text("219", timeout=15000)
        sort_button.click()
        expect(dialog).to_have_count(0)
        toggle = viewport.get_by_role("button", name=L("Header summary"), exact=True)
        expect(toggle).to_have_attribute("aria-pressed", "false")
        expect(viewport.locator(".header-summary-cell")).to_have_count(0)
        requests = []
        p.on(
            "request",
            lambda request: (
                requests.append(request.post_data_json)
                if request.method == "POST" and request.url.endswith("/distribution")
                else None
            ),
        )
        p.evaluate(
            "()=>{document.documentElement.dataset.theme='light';window.dispatchEvent(new Event('prism-theme-change'));}"
        )
        toggle.click()
        region_header = viewport.get_by_role("columnheader").filter(
            has=p.get_by_role(
                "button", name=L("Sort by {0}").replace("{0}", "region"), exact=True
            )
        )
        expect(region_header.locator("svg[role=img]")).to_be_visible(timeout=15000)
        amount_header = viewport.get_by_role("columnheader").filter(
            has=p.get_by_role(
                "button", name=L("Sort by {0}").replace("{0}", "amount"), exact=True
            )
        )
        expect(amount_header.locator("svg[role=img]")).to_be_visible(timeout=15000)
        expect(amount_header.locator("svg[role=img]")).to_have_attribute(
            "aria-label", __import__("re").compile(r"· 120\n")
        )
        assert requests and all(
            request["column"]
            in [
                "region",
                "team",
                "amount",
                "score",
                "sequence",
                "day",
                "at",
                "active",
                "measure_0",
            ]
            for request in requests
        ), requests
        assert len(requests) < 32
        shot("11-header-summary")
        header("amount").click()
        select_value(dialog.get_by_label(L("Filter condition"), exact=True), "gte")
        dialog.get_by_label(L("Filter value"), exact=True).fill("200")
        dialog.get_by_role("button", name=L("Add filter"), exact=True).click()
        dialog.get_by_role("button", name=L("닫기"), exact=True).click()
        expect(grid).to_have_attribute("aria-rowcount", "21", timeout=15000)
        expect(amount_header.locator("svg[role=img]")).to_have_attribute(
            "aria-label", __import__("re").compile(r"· 20\n"), timeout=15000
        )
        assert any(request.get("table_filters") for request in requests)
        shot("12-filtered-header-summary")
        scroller = viewport.locator(".virtual-table")
        scroller.evaluate("(node)=>node.scrollLeft=node.scrollWidth")
        final_header = viewport.get_by_role("columnheader").filter(
            has=p.get_by_role(
                "button", name=L("Sort by {0}").replace("{0}", "measure_23"), exact=True
            )
        )
        expect(final_header.locator("svg[role=img]")).to_be_visible(timeout=15000)
        assert any(request["column"] == "measure_23" for request in requests)
        scroller.evaluate("(node)=>node.scrollTop=node.scrollHeight")
        expect(viewport.locator('[role=row][aria-rowindex="21"]')).to_be_visible(
            timeout=15000
        )
        scroller.evaluate("(node)=>{node.scrollLeft=0;node.scrollTop=0}")
        p.set_viewport_size({"width": 390, "height": 700})
        expect(region_header.locator("svg[role=img]")).to_be_visible(timeout=15000)
        viewport.scroll_into_view_if_needed()
        shot("13-mobile-header-summary")
        p.set_viewport_size({"width": 1440, "height": 1000})
        p.evaluate(
            "()=>{document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'));}"
        )
        shot("14-dark-header-summary")
        toggle.click()
        expect(viewport.locator(".header-summary-cell")).to_have_count(0)
        observations["summary_requested_columns"] = sorted(
            {request["column"] for request in requests}
        )
        observations["header_sort_opens_dialog"] = False
        board_id = "header-audit-" + source
        widget = {
            "id": "table",
            "kind": "table",
            "datasetId": source,
            "config": {"kind": "bar", "x": "region", "y": "amount", "title": "실적 표"},
            "tableColumns": ["region", "amount", "score", "sequence"],
            "placed": True,
            "wide": False,
            "layout": {"x": 0, "y": 0, "w": 600, "h": 340, "z": 1},
        }
        assert p.request.put(
            base + "/api/dashboards/" + board_id,
            data={"name": "표 요약 검증", "widgets": [widget]},
        ).ok
        p.goto(base + "/?view=work&board=" + board_id)
        table = p.locator(".dashboard-table-widget")
        expect(table.locator('[data-cell-row="0"][data-cell-column="1"]')).to_have_text(
            "100", timeout=15000
        )
        expect(table.locator(".table-header-summary-toggle")).to_have_count(0)
        table.get_by_role("columnheader").filter(
            has=p.get_by_role(
                "button", name=L("Sort by {0}").replace("{0}", "amount"), exact=True
            )
        ).click(button="right")
        p.get_by_role("menuitem", name=L("Show header summary"), exact=True).click()
        expect(table.locator(".header-summary-content svg").first).to_be_visible(
            timeout=15000
        )
        assert not errors, errors
        (args.output / "manifest.json").write_text(
            json.dumps(
                {
                    "rows": 120,
                    "screenshots": screenshots,
                    "observations": observations,
                    "columns": 32,
                    "page_errors": errors,
                    "checks": [
                        "typed text/numeric cell actions",
                        "numeric/date/boolean header filters",
                        "5 sort priorities and limit",
                        "priority reorder preserves direction and actual server order",
                        "remove sort unlocks add",
                        "mobile overflow and modal scroll",
                        "header sort cycles without opening settings",
                        "header summary default off, lazy columns and filtered counts",
                        "summary horizontal and vertical final cell access",
                        "dashboard header summary via context menu",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        browser.close()
        print(
            "PASS: typed cell actions and filters; five-priority sort, reorder and limit; actual server result; mobile."
        )


if __name__ == "__main__":
    main()
