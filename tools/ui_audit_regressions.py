"""Runtime checks for portal disabled states, type layout, histogram and wide tables.

Requires a disposable loopback API serving the current frontend build.
"""

import argparse, json, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-detail-audit/regressions")
    )
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Disposable loopback API required")
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        p = browser.new_page(viewport={"width": 1440, "height": 1000}, locale="ko-KR")
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        name = f"가로·세로 테이블 점검 {time.time_ns()}.csv"
        csv = (
            ",".join(f"c{i}" for i in range(325))
            + "\n"
            + "".join(
                ",".join(str(row + col) for col in range(325)) + "\n"
                for row in range(300)
            )
        )
        r = p.request.post(
            args.url + "/api/datasets",
            multipart={
                "file": {"name": name, "mimeType": "text/csv", "buffer": csv.encode()}
            },
            timeout=120000,
        )
        assert r.ok, r.text()
        ds = r.json()["id"]
        p.goto(args.url + "/?view=work")
        p.locator("#library-data-tab").click()
        p.locator(".dataset-list button").filter(has_text=name).click()
        navigation_item(p, "데이터 관리").click()
        p.get_by_role("button", name="자료형 보정", exact=True).click()
        p.get_by_role("button", name="자료형 직접 변경", exact=True).click()
        dialog = p.get_by_role("dialog", name="자료형 직접 변경", exact=True)
        save = dialog.get_by_role("button", name="보정 데이터셋 저장", exact=True)
        expect(save).to_be_disabled()
        states = []
        for theme in ["light", "dark"]:
            p.evaluate(
                '(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"))}',
                theme,
            )
            p.wait_for_timeout(200)
            color = save.evaluate("(n)=>getComputedStyle(n).backgroundColor")
            primary = p.evaluate(
                'getComputedStyle(document.documentElement).getPropertyValue("--button-primary").trim()'
            )
            expected = p.evaluate(
                """()=>{const n=document.createElement('span');n.style.color=getComputedStyle(document.documentElement).getPropertyValue('--surface-muted');document.body.append(n);const v=getComputedStyle(n).color;n.remove();return v}"""
            )
            assert color == expected, (theme, color, expected, primary)
            save.hover(force=True)
            assert save.evaluate("(n)=>getComputedStyle(n).backgroundColor") == expected
            states.append({"theme": theme, "disabled_background": color})
            p.screenshot(path=str(args.output / f"01-disabled-{theme}.png"))
        p.evaluate(
            "document.documentElement.dataset.theme='light';window.dispatchEvent(new Event('prism-theme-change'))"
        )
        select_value(dialog.get_by_label("컬럼", exact=True), "c0")
        select_value(dialog.get_by_label("변환 자료형", exact=True), "string")
        a = dialog.get_by_label("컬럼", exact=True).bounding_box()
        b = dialog.get_by_label("변환 자료형", exact=True).bounding_box()
        assert abs(a["y"] - b["y"]) < 2 and b["x"] > a["x"], (a, b)
        p.screenshot(path=str(args.output / "02-type-layout.png"))
        p.set_viewport_size({"width": 390, "height": 844})
        p.screenshot(path=str(args.output / "03-type-mobile.png"))
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.keyboard.press("Escape")
        p.set_viewport_size({"width": 1440, "height": 1000})
        navigation_item(p, "데이터 탐색").click()
        viewport = p.locator(".dataset-viewport")
        grid = viewport.get_by_role("grid")
        expect(grid).to_have_attribute("aria-colcount", "326", timeout=20000)
        scroll = viewport.locator(".virtual-table")
        scroll.evaluate("(n)=>{n.scrollLeft=n.scrollWidth;n.scrollTop=n.scrollHeight}")
        expect(
            viewport.locator('tbody tr[aria-rowindex="301"] td[aria-colindex="326"]')
        ).to_have_text("623", timeout=20000)
        assert viewport.get_by_role("gridcell").count() < 400
        assert scroll.evaluate(
            "(n)=>n.scrollWidth>n.clientWidth&&n.scrollHeight>n.clientHeight&&n.offsetWidth-n.clientWidth>=12&&n.offsetHeight-n.clientHeight>=12"
        )
        p.screenshot(path=str(args.output / "04-wide-table-end.png"))
        p.get_by_role("button", name="분포", exact=True).click()
        expect(p.locator(".explorer-bin-bar")).to_have_count(12, timeout=20000)
        positions = p.locator(".explorer-bin").evaluate_all(
            """nodes=>nodes.map(n=>{const count=n.querySelector('.explorer-bin-count').getBoundingClientRect(),bar=n.querySelector('.explorer-bin-bar').getBoundingClientRect();return {gap:bar.top-count.bottom,height:bar.height}})"""
        )
        assert all(2 <= x["gap"] <= 6 for x in positions if x["height"] > 0), positions
        p.screenshot(path=str(args.output / "05-histogram.png"))
        nav = navigation_item(p, "기술통계·분포")
        nav.click()
        r = p.request.post(
            args.url + f"/api/datasets/{ds}/analysis?background=true",
            data={"method": "normality", "features": ["c0", "c1"]},
        )
        assert r.ok
        job = r.json()
        for _ in range(200):
            job = p.request.get(args.url + "/api/jobs/" + job["id"]).json()
            if job["status"] in ["succeeded", "failed"]:
                break
            time.sleep(0.1)
        assert job["status"] == "succeeded", job
        p.reload()
        navigation_item(p, "기술통계·분포").click()
        summary = p.locator('summary[title="저장된 분석 실행"]')
        summary.click()
        p.locator('select[aria-label="저장된 분석 실행"]').select_option(job["id"])
        expect(p.locator(".column-analysis-results")).to_be_visible()
        expect(summary.locator("..")).not_to_have_attribute("open", "")
        expect(summary).to_be_focused()
        p.screenshot(path=str(args.output / "06-history-dismissed.png"))
        assert not errors, errors
        (args.output / "result.json").write_text(
            json.dumps(
                {
                    "columns": 325,
                    "rows": 300,
                    "last_cell": "623",
                    "max_rendered_cells": 400,
                    "portal_disabled_states": states,
                    "type_controls_share_row": True,
                    "histogram_label_gaps": positions,
                    "history_closes_and_restores_focus": True,
                    "page_errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        browser.close()
        print(
            "PASS: portal disabled states in both themes, type row layout, mobile modal, 325-column virtual scrolling, histogram labels and restored-analysis dismissal/focus"
        )


if __name__ == "__main__":
    main()
