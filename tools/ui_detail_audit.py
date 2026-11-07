"""Capture current UI states on a disposable local API; never use a production URL.

Run ui_layout_browser.py first for the responsive overview fixture. This tool adds
real analysis runs, chart edit states and preparation dialogs. It records DOM
snapshots next to screenshots so a failed interaction is distinguishable from a
successfully captured screen. External AI/DB/SMTP services are not contacted.
"""

import argparse
import html
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from tests.support.charts import spec
from app.features.analytics.catalog import CATEGORIES
from app.charts import ChartKind
from typing import get_args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-detail-audit/detail")
    )
    parser.add_argument(
        "--sections",
        default="data,preparation,analysis,charts,dashboard,agent,settings",
    )
    parser.add_argument("--methods", default="", help="Optional comma-separated analysis methods for focused visual checks")
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Use a disposable loopback API only.")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    labels = json.loads((ROOT / "frontend/src/locales/ko.json").read_text())
    L = lambda key: labels.get(key, key)
    records, errors, failures = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        p = browser.new_page(viewport={"width": 1600, "height": 1050}, locale="ko-KR")
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.set_default_timeout(10000)

        def click(locator):
            locator.aria_snapshot()  # Resolve the current visible control before acting.
            locator.click()

        def nav(name):
            click(navigation_item(p, name))
            p.wait_for_timeout(200)

        def capture(name, note=""):
            p.wait_for_timeout(350)
            expect(p.locator(".loading:visible")).to_have_count(0, timeout=30000)
            state = p.locator("body").aria_snapshot()
            p.screenshot(path=str(out / f"{name}.png"), animations="disabled")
            (out / f"{name}.txt").write_text(state)
            metrics = p.evaluate(
                """()=>({width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,theme:document.documentElement.dataset.theme,dialogs:[...document.querySelectorAll('[role=dialog]')].filter(e=>e.getBoundingClientRect().width).map(e=>{const r=e.getBoundingClientRect();return {label:e.getAttribute('aria-label'),x:r.x,y:r.y,width:r.width,height:r.height}})})"""
            )
            records.append(
                {"step": len(records) + 1, "name": name, "note": note, **metrics}
            )
            (out / "result.json").write_text(
                json.dumps(
                    {"screens": records, "page_errors": errors, "failures": failures},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            print("CAPTURE", name, flush=True)

        def section(name, fn):
            if name not in args.sections.split(","):
                return
            try:
                fn()
            except Exception as e:
                failures.append({"section": name, "error": str(e)})
                capture("failure-" + name, "Rejected evidence: action did not complete")
                print("FAIL", name, str(e), flush=True)
                try:
                    p.keyboard.press("Escape")
                except Exception:
                    pass

        def get(path):
            r = p.request.get(args.url + path)
            assert r.ok, r.text()
            return r.json()

        def post(path, body):
            r = p.request.post(args.url + path, data=body)
            assert r.ok, r.text()
            return r.json()

        profile = get("/api/me")
        profile["preferences"].update(
            language="ko",
            theme="light",
            auto_recommend=False,
            navigation_position="top",
        )
        r = p.request.patch(
            args.url + "/api/me",
            data={k: profile[k] for k in ["display_name", "preferences", "revision"]},
        )
        assert r.ok
        rng = np.random.default_rng(42)
        n = 360
        x = rng.normal(size=n)
        z = rng.normal(size=n)
        w = rng.normal(size=n)
        frame = pd.DataFrame(
            {
                "x": x,
                "z": z,
                "w": w,
                "target": 3 * x - z + rng.normal(0, 0.3, n),
                "order": np.arange(n),
                "time": pd.date_range("2026-01-01", periods=n, freq="h"),
                "group": ["A" if i % 2 else "B" for i in range(n)],
                "class": ["yes" if v > 0 else "no" for v in x + z],
                "duration": rng.exponential(10, n) + 0.1,
                "event": rng.integers(0, 2, n),
                "item_a": rng.integers(0, 2, n),
                "item_b": rng.integers(0, 2, n),
                "item_c": rng.integers(0, 2, n),
            }
        )
        fixture_name = f"상세 점검 · 분석 데이터 {time.time_ns()}.csv"
        r = p.request.post(
            args.url + "/api/datasets",
            multipart={
                "file": {
                    "name": fixture_name,
                    "mimeType": "text/csv",
                    "buffer": frame.to_csv(index=False).encode(),
                }
            },
        )
        assert r.ok, r.text()
        dataset = r.json()["id"]
        p.goto(args.url + "/?view=work")
        expect(p.locator(".hierarchical-navigation")).to_be_visible()

        def choose_dataset():
            if not p.locator("#library-data-tab").is_visible():
                return
            click(p.locator("#library-data-tab"))
            item = p.locator(".dataset-list button").filter(has_text=fixture_name)
            if item.count():
                click(item)

        choose_dataset()

        def data():
            nav("데이터 관리")
            capture("data-01-management")
            click(p.get_by_role("button", name="자료형 보정", exact=True))
            capture("data-02-type-tools")
            click(p.get_by_role("button", name="자료형 직접 변경", exact=True))
            capture("data-03-manual-type")
            save = p.get_by_role("button", name=L("Save corrected dataset"), exact=True)
            expect(save).to_be_disabled()
            p.keyboard.press("Escape")
            if p.get_by_role("button", name="보정 도구 닫기", exact=True).is_visible():
                click(p.get_by_role("button", name="보정 도구 닫기", exact=True))
            click(p.get_by_role("button", name="가져오기 / 연결", exact=True))
            capture("data-04-import")
            click(p.get_by_role("button", name="데이터 연결", exact=True))
            capture("data-05-connector-empty")
            click(p.get_by_role("button", name="데이터 등록 닫기", exact=True))
            nav("데이터 탐색")
            capture("data-06-rows")
            filters = p.get_by_role("button", name=L("Filter and sort"), exact=True)
            if filters.count():
                click(filters.first)
                capture("data-07-filter")
                p.keyboard.press("Escape")
            click(p.get_by_role("button", name="컬럼 정보", exact=True))
            capture("data-08-schema")
            click(p.get_by_role("button", name="분포", exact=True))
            p.wait_for_timeout(700)
            capture("data-09-distribution")
            print(
                "DISTRIBUTION DOM", p.locator("main").aria_snapshot()[:1200], flush=True
            )

        section("data", data)

        def preparation():
            nav("데이터 전처리")
            capture("prepare-01-workflow")
            palette = p.get_by_role("complementary", name="전처리 노드")
            names = palette.locator(
                ".preparation-palette-groups button"
            ).all_text_contents()
            for i, name in enumerate(names):
                button = palette.get_by_role("button", name=name, exact=True)
                if not button.is_enabled():
                    continue
                click(button)
                dialog = p.get_by_role("dialog", name="노드 설정", exact=True)
                if dialog.count():
                    capture(f"prepare-node-{i:02d}", name)
                    click(dialog.get_by_role("button", name="취소", exact=True))
            for name in ["결합 (Join)", "가상 피벗"]:
                button = p.get_by_role("button", name=name, exact=True)
                if button.count():
                    click(button)
                    capture("prepare-" + ("join" if "Join" in name else "pivot"))

        section("preparation", preparation)

        def analysis():
            for category in CATEGORIES:
                for method in category["methods"]:
                    if args.methods and method not in args.methods.split(","):
                        continue
                    cfg = {
                        "method": method,
                        "features": ["x", "z"],
                        "target": "target",
                        "group": "group",
                        "order_column": "order",
                        "observation_unit": "independent",
                        "persist_model": False,
                    }
                    if method in {
                        "onesample_t",
                        "cusum",
                        "pettitt",
                        "autoregression",
                        "ruptures",
                    }:
                        cfg["features"] = ["x"]
                    if method in {"friedman", "hotelling"}:
                        cfg["features"] = ["x", "z", "w"]
                    if method == "association_rules":
                        cfg["features"] = ["item_a", "item_b", "item_c"]
                    if method.endswith("_classification"):
                        cfg["target"] = "class"
                    if method in {"kaplan_meier", "cox_ph"}:
                        cfg.update(
                            target="duration",
                            event_column="event",
                            features=["x", "z"] if method == "cox_ph" else ["duration"],
                        )
                    job = post(f"/api/datasets/{dataset}/analysis?background=true", cfg)
                    for _ in range(400):
                        job = get("/api/jobs/" + job["id"])
                        if job["status"] in {"succeeded", "failed"}:
                            break
                        time.sleep(0.1)
                    if job["status"] != "succeeded":
                        failures.append({"method": method, "job": job})
                        continue
                    p.reload()
                    expect(p.locator(".hierarchical-navigation")).to_be_visible()
                    choose_dataset()
                    nav(L(category["label"]))
                    history = p.locator(
                        "summary[title="
                        + json.dumps(L("저장된 분석 실행"), ensure_ascii=False)
                        + "]"
                    )
                    click(history)
                    select = p.locator(
                        "select[aria-label="
                        + json.dumps(L("저장된 분석 실행"), ensure_ascii=False)
                        + "]"
                    )
                    select.select_option(job["id"])
                    expect(p.locator(".analysis-results")).to_be_visible(timeout=20000)
                    p.locator(".analysis-results").scroll_into_view_if_needed()
                    capture(
                        "analysis-" + method, "Actual completed run; source 360 rows"
                    )
                    if method == "ruptures":
                        notes = p.locator(".analysis-more-notes")
                        expect(notes).to_have_count(1)
                        assert notes.get_attribute("open") is None
                        click(notes.locator("summary"))
                        expect(notes).to_have_attribute("open", "")
                        capture("analysis-ruptures-notes", "Additional notes remain available on demand")
                        click(notes.locator("summary"))
                    if method in {
                        "random_forest_regression",
                        "svr",
                        "pca",
                        "autoregression",
                        "ruptures",
                        "cox_ph",
                    }:
                        panel = p.locator(".analysis-layout > .config-panel")
                        if panel.count():
                            panel.locator(".save-chart").scroll_into_view_if_needed()
                            capture(
                                f"analysis-settings-{method}",
                                "Lower model settings and run action",
                            )
            nav(L("Analysis history & comparison"))
            capture("analysis-history")

        section("analysis", analysis)

        def charts():
            count = 240
            frame = pd.DataFrame(
                {
                    "category": ["Product A", "Product B", "Product C"] * (count // 3),
                    "region": ["East", "West", "North", "South"] * (count // 4),
                    "time": pd.date_range("2026-01-01", periods=count, freq="h"),
                    "value": rng.uniform(100, 200, count),
                    "other": rng.uniform(80, 150, count),
                    "low": rng.uniform(40, 60, count),
                    "high": rng.uniform(220, 250, count),
                    "longitude": rng.uniform(-160, 160, count),
                    "latitude": rng.uniform(-70, 70, count),
                }
            )
            r = p.request.post(
                args.url + "/api/datasets",
                multipart={
                    "file": {
                        "name": "차트 상세 점검.csv",
                        "mimeType": "text/csv",
                        "buffer": frame.to_csv(index=False).encode(),
                    }
                },
            )
            assert r.ok
            ds = r.json()["id"]
            for i, kind in enumerate(get_args(ChartKind)):
                config = {**spec(kind), "title": kind.replace("_", " ").title()}
                widget = {
                    "id": "detail-chart",
                    "kind": "chart",
                    "datasetId": ds,
                    "config": config,
                    "placed": True,
                    "layout": {"x": 0, "y": 0, "w": 1200, "h": 650, "z": 1},
                }
                r = p.request.put(
                    args.url + "/api/dashboards/detail-" + kind + "-" + dataset[:8],
                    data={"name": config["title"], "widgets": [widget]},
                )
                assert r.ok, r.text()
                p.goto(args.url + "/?board=detail-" + kind + "-" + dataset[:8])
                expect(p.locator(".chart-canvas").first).to_be_visible(timeout=20000)
                p.wait_for_timeout(300)
                click(p.get_by_role("button", name="차트 편집", exact=True).first)
                expect(p.get_by_role("dialog")).to_be_visible()
                expect(p.get_by_role("dialog").locator(".loading")).to_have_count(
                    0, timeout=30000
                )
                expect(
                    p.get_by_role("dialog").locator(".chart-canvas").first
                ).to_be_visible()
                p.wait_for_timeout(400)
                capture("chart-" + kind, "Actual chart query and edit controls")
                if kind in {"scatter", "line", "calendar", "sankey", "parallel"}:
                    p.set_viewport_size({"width": 780, "height": 800})
                    capture("chart-" + kind + "-780")
                    p.set_viewport_size({"width": 1600, "height": 1050})
                p.keyboard.press("Escape")

        section("charts", charts)

        def dashboard():
            p.goto(args.url + "/?board=design-audit")
            expect(p.locator(".canvas-stage")).to_be_visible()
            expect(p.locator(".canvas-stage .chart-canvas")).to_have_count(
                8, timeout=30000
            )
            capture("dashboard-01-edit")
            click(p.get_by_role("button", name="보고 보기", exact=True))
            capture("dashboard-02-report")
            click(
                p.get_by_role("button", name="← 작성 화면으로 돌아가기 Esc", exact=True)
            )
            click(p.get_by_role("button", name=L("Add dashboard object"), exact=True))
            capture("dashboard-03-add-menu")
            p.keyboard.press("Escape")

        section("dashboard", dashboard)

        def agent():
            p.goto(args.url + "/?view=work")
            click(p.get_by_role("button", name="AI 에이전트", exact=True))
            capture("agent-01-docked")
            p.set_viewport_size({"width": 780, "height": 800})
            capture("agent-02-narrow")
            p.set_viewport_size({"width": 1600, "height": 1050})
            click(p.get_by_role("button", name="에이전트 닫기", exact=True))

        section("agent", agent)

        def settings():
            p.goto(args.url + "/?view=work")
            click(p.get_by_role("button", name="설정 열기", exact=True))
            names = p.locator(".settings-nav-group button").all_text_contents()
            for i, name in enumerate(names):
                click(
                    p.locator(".settings-nav-group").get_by_role(
                        "button", name=name, exact=True
                    )
                )
                p.wait_for_timeout(350)
                p.evaluate(
                    "document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))"
                )
                capture(f"settings-{i:02d}-dark", name)
                content = p.locator(".settings-content")
                if content.evaluate("(el)=>el.scrollHeight>el.clientHeight+10"):
                    content.evaluate("(el)=>el.scrollTop=el.scrollHeight")
                    capture(f"settings-{i:02d}-bottom", name + " · lower controls")
                    content.evaluate("(el)=>el.scrollTop=0")
            click(
                p.locator(".settings-nav-group").get_by_role(
                    "button", name=L("Data connections"), exact=True
                )
            )
            click(p.get_by_role("button", name=L("Add connection"), exact=True))
            for info in get("/api/admin/connections")["types"]:
                select_value(p.get_by_label("연결 유형", exact=True), info["kind"])
                p.locator(".connection-fields").scroll_into_view_if_needed()
                capture(
                    "connection-" + info["kind"],
                    info["label"] + " · configuration only, no external access",
                )
            click(p.get_by_role("button", name="설정 닫기", exact=True))

        section("settings", settings)
        (out / "result.json").write_text(
            json.dumps(
                {"screens": records, "page_errors": errors, "failures": failures},
                ensure_ascii=False,
                indent=2,
            )
        )
        entries = "".join(
            f'<article><h2>{r["step"]}. {html.escape(r["name"])}</h2><p>{html.escape(r["note"])}</p><a href="{r["name"]}.png"><img loading="lazy" src="{r["name"]}.png" alt="{r["name"]}"></a><p><a href="{r["name"]}.txt">DOM snapshot</a></p></article>'
            for r in records
        )
        (out / "index.html").write_text(
            '<!doctype html><meta charset="utf-8"><title>Prism UI audit</title><style>body{font:16px system-ui;margin:24px;background:#eee}article{background:white;padding:20px;margin:20px auto;max-width:1600px}img{width:100%;height:auto}h2{font-size:18px}</style><h1>Prism UI · current capture evidence</h1>'
            + entries
        )
        browser.close()
        print(
            "DONE",
            len(records),
            "screens;",
            len(failures),
            "failed flows;",
            len(errors),
            "page errors",
            flush=True,
        )
        return bool(failures or errors)


if __name__ == "__main__":
    raise SystemExit(main())
