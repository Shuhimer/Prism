"""Actual API checks for numeric/category header brushing and clean value axes."""

import argparse, json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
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
    L = lambda key: labels.get(key, key)
    labels = json.loads(
        (
            Path(__file__).resolve().parents[1] / "frontend/src/locales/ko.json"
        ).read_text()
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH")
            or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        p = browser.new_page(viewport={"width": 1600, "height": 1000}, locale="ko-KR")
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        me = p.request.get(base + "/api/me").json()
        me["preferences"].update(
            language="ko",
            theme="light",
            navigation_position="top",
            auto_recommend=False,
        )
        assert p.request.patch(
            base + "/api/me",
            data={key: me[key] for key in ["display_name", "preferences", "revision"]},
        ).ok
        rows = "amount,group,sequence,other\n" + "".join(
            f"{i%120},항목 {i%75:02d},{i},{i%7}\n" for i in range(2400)
        )
        r = p.request.post(
            base + "/api/datasets",
            multipart={
                "file": {
                    "name": "분포 필터 검증.csv",
                    "mimeType": "text/csv",
                    "buffer": rows.encode(),
                }
            },
        )
        assert r.ok, r.text()
        p.goto(base + "/?view=work")
        navigation_item(p, L("데이터 탐색")).click()
        p.locator(".dataset-list button").filter(
            has_text="분포 필터 검증.csv"
        ).first.click()
        p.locator("#main-content").get_by_role("tab", name="데이터", exact=True).click()
        viewport = p.locator(".dataset-viewport")
        grid = viewport.get_by_role("grid")
        expect(
            viewport.locator('[data-cell-row="0"][data-cell-column="0"]')
        ).to_have_text("0", timeout=20000)
        viewport.get_by_role("button", name=L("Header summary"), exact=True).click()

        def plot(column):
            return viewport.get_by_role(
                "button",
                name=L("Filter distribution: {0}").replace("{0}", column),
                exact=True,
            )

        def header(column):
            return viewport.get_by_role("columnheader").filter(
                has=p.get_by_role(
                    "button",
                    name=L("Filter distribution: {0}").replace("{0}", column),
                    exact=True,
                )
            )

        def ready():
            expect(viewport.locator(".header-summary-loading")).to_have_count(
                0, timeout=20000
            )
            expect(viewport.get_by_title(L("불러오는 중"), exact=True)).to_have_count(
                0, timeout=20000
            )
            expect(viewport).to_have_attribute("aria-busy", "false")

        def shot(name):
            ready()
            if p.locator(".category-distribution-body").count():
                expect(p.locator(".category-distribution-body")).to_have_attribute(
                    "aria-busy", "false"
                )
            p.screenshot(path=str(args.output / (name + ".png")), animations="disabled")

        def clear(column):
            viewport.get_by_role(
                "button",
                name=L("Clear distribution filter: {0}").replace("{0}", column),
                exact=True,
            ).click()
            expect(grid).to_have_attribute("aria-rowcount", "2401", timeout=20000)
            ready()

        ready()
        expect(header("amount").locator(".header-summary-axis text")).to_have_text(
            ["0", "59.5", "119"]
        )
        expect(header("group").locator(".header-summary-axis text")).to_have_count(10)
        expect(viewport.locator(".header-summary-content>span")).to_have_count(0)
        assert L("Random sample") not in header("amount").inner_text()
        shot("01-value-axes-and-top-ten")
        # First numeric bin: [0,119/12). Server result includes 0..9, 200 rows.
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and len(r.request.post_data_json.get("table_filters", [])) == 2
        ) as result:
            plot("amount").click(position={"x": 13, "y": 20})
        assert result.value.json()["total_rows"] == 200
        assert (
            result.value.request.post_data_json["table_filters"][1]["operator"] == "lt"
        )
        expect(grid).to_have_attribute("aria-rowcount", "201", timeout=20000)
        shot("02-click-range-filter")
        clear("amount")
        # Reverse brush from sixth bin to third bin, retaining strict upper bound.
        box = plot("amount").bounding_box()
        x = lambda value: box["x"] + box["width"] * (8 + 120 * value) / 136
        y = box["y"] + 20
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and len(r.request.post_data_json.get("table_filters", [])) == 2
        ) as result:
            p.mouse.move(x(5.5 / 12), y)
            p.mouse.down()
            p.mouse.move(x(2.5 / 12), y, steps=6)
            shot("03-drag-selection")
            p.mouse.up()
        assert result.value.json()["total_rows"] == 800
        expect(grid).to_have_attribute("aria-rowcount", "801", timeout=20000)
        # Only the label is rounded. Tooltip/accessible text retain the exact
        # boundary that was actually submitted to the server.
        exact = next(str(f['value']) for f in result.value.request.post_data_json['table_filters'] if len(str(f.get('value', ''))) > 12)
        chip = viewport.locator('.table-condition-chip').filter(has_text='≈')
        expect(chip).to_have_count(1)
        assert exact in chip.get_attribute('title')
        assert exact in chip.get_attribute('aria-label')
        assert exact not in chip.inner_text()
        shot("04-drag-range-result")
        clear("amount")
        # Keyboard selection uses the same bounds and preserves focus after apply.
        plot("amount").focus()
        p.keyboard.press("Home")
        p.keyboard.press("ArrowRight")
        p.keyboard.press("Shift+ArrowRight")
        p.keyboard.press("Enter")
        expect(grid).to_have_attribute("aria-rowcount", "401", timeout=20000)
        clear("amount")
        # Categorical multi-select and lazy popup pagination/search.
        box = plot("group").bounding_box()
        x = lambda value: box["x"] + box["width"] * (8 + 120 * value) / 136
        y = box["y"] + 20
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and any(
                f["operator"] == "in"
                for f in r.request.post_data_json.get("table_filters", [])
            )
        ) as result:
            p.mouse.move(x(0.5 / 10), y)
            p.mouse.down()
            p.mouse.move(x(2.5 / 10), y, steps=6)
            p.mouse.up()
        assert result.value.json()["total_rows"] == 96
        expect(grid).to_have_attribute("aria-rowcount", "97", timeout=20000)
        shot("05-category-multiple-values")
        clear("group")
        viewport.get_by_role(
            "button",
            name=L("More distribution: {0}").replace("{0}", "group"),
            exact=True,
        ).click()
        dialog = p.get_by_role(
            "dialog",
            name=L("Category distribution: {0}").replace("{0}", "group"),
            exact=True,
        )
        expect(dialog.get_by_role("checkbox")).to_have_count(50, timeout=20000)
        expect(dialog.locator(".category-distribution-search")).to_contain_text(
            "범주 75개"
        )
        bounds = p.get_by_role("dialog").bounding_box()
        assert bounds and bounds["width"] <= 480 and bounds["height"] <= 560, bounds
        body = p.locator(".category-distribution-body")
        assert body.evaluate("node => node.scrollHeight > node.clientHeight")
        shot("06-category-distribution-popup")
        p.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        more = viewport.get_by_role(
            "button",
            name=L("More distribution: {0}").replace("{0}", "group"),
            exact=True,
        )
        expect(more).to_be_focused()
        more.click()
        expect(dialog.get_by_role("checkbox")).to_have_count(50, timeout=20000)
        dialog.get_by_role("button", name=L("Next category page"), exact=True).click()
        expect(dialog.get_by_role("checkbox")).to_have_count(25, timeout=20000)
        dialog.get_by_role("checkbox", name=re.compile("항목 50")).check()
        dialog.get_by_role(
            "button", name=L("Previous category page"), exact=True
        ).click()
        expect(dialog.get_by_role("checkbox")).to_have_count(50, timeout=20000)
        dialog.get_by_role("searchbox", name=L("Search categories"), exact=True).fill(
            "항목 74"
        )
        expect(dialog.get_by_role("checkbox")).to_have_count(1, timeout=20000)
        dialog.get_by_role("checkbox").check()
        expect(
            dialog.get_by_role("button", name=L("Apply filter"), exact=True)
        ).to_be_enabled()
        shot("07-search-and-select-category")
        with p.expect_response(
            lambda r: r.url.endswith("/query")
            and any(
                f.get("values") == ["항목 50", "항목 74"]
                for f in r.request.post_data_json.get("table_filters", [])
            )
        ) as result:
            dialog.get_by_role("button", name=L("Apply filter"), exact=True).click()
        assert result.value.json()["total_rows"] == 64
        expect(grid).to_have_attribute("aria-rowcount", "65", timeout=20000)
        shot("08-popup-filter-result")
        clear("group")
        p.evaluate(
            "()=>{document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'));}"
        )
        shot("09-dark-interactive-headers")
        p.set_viewport_size({"width": 390, "height": 800})
        viewport.scroll_into_view_if_needed()
        shot("10-mobile-interactive-headers")
        assert not errors, errors
        (args.output / "manifest.json").write_text(
            json.dumps(
                {
                    "rows": 2400,
                    "columns": 4,
                    "page_errors": errors,
                    "checks": [
                        "axis values visible; no sample caption",
                        "top ten without other bucket",
                        "click range exact and upper-exclusive",
                        "reverse pointer brush",
                        "keyboard brush",
                        "category OR membership and popup search",
                        "top ten plus paged popup",
                        "clear header-owned filters",
                        "dark and mobile",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        browser.close()
        print(
            "PASS: numeric click/brush/key filtering; category multi/popup; axes; dark/mobile."
        )


if __name__ == "__main__":
    main()
