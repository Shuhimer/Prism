"""Disposable real-API/UI acceptance for ruptures settings, execution and dashboard."""

import argparse, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value, select_result_table

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-change-points-ui")
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prism-change-points-") as directory:
        work = Path(directory)
        shutil.copytree(ROOT / "frontend/dist", work / "dist")
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        env = {
            **os.environ,
            "DATA_VIZ_MODE": "local",
            "DATA_VIZ_DATA_DIR": str(work / "data"),
            "PRISM_STATIC_DIR": str(work / "dist"),
            "POLARS_MAX_THREADS": "2",
            "OPENBLAS_NUM_THREADS": "1",
        }
        with (args.output / "api.log").open("w") as log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    str(ROOT / "backend"),
                    "--fd",
                    str(sock.fileno()),
                ],
                env=env,
                pass_fds=(sock.fileno(),),
                stdout=log,
                stderr=log,
            )
            sock.close()
            try:
                with httpx.Client(base_url=url, trust_env=False, timeout=60) as client:
                    for _ in range(200):
                        try:
                            if client.get("/api/ready").is_success:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("API failed to start")
                    profile = client.get("/api/me").json()
                    profile["preferences"].update(
                        language="ko", theme="light", auto_recommend=False
                    )
                    client.patch(
                        "/api/me",
                        json={
                            k: profile[k]
                            for k in ["display_name", "preferences", "revision"]
                        },
                    ).raise_for_status()
                    rng = np.random.default_rng(28)
                    n = 20100
                    frame = pd.DataFrame(
                        {
                            "time": np.arange(n) // 4,
                            "sequence": np.arange(n) % 4,
                            "reading": np.concatenate(
                                [
                                    rng.normal(0, 0.1, n - 240),
                                    np.repeat([0, 7, -4], 80) + rng.normal(0, 0.1, 240),
                                ]
                            ),
                            "other": rng.normal(0, 0.1, n),
                        }
                    )
                    response = client.post(
                        "/api/datasets",
                        files={
                            "file": (
                                "Process segment shifts.csv",
                                frame.to_csv(index=False).encode(),
                            )
                        },
                    )
                    response.raise_for_status()
                    dataset = response.json()["id"]
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(
                        executable_path=shutil.which("chromium"), args=["--no-sandbox"]
                    )
                    page = browser.new_page(
                        viewport={"width": 1700, "height": 1100}, locale="ko-KR"
                    )
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on(
                        "console",
                        lambda msg: (
                            errors.append(msg.text)
                            if "[ECharts]" in msg.text and "not imported" in msg.text
                            else None
                        ),
                    )
                    try:
                        page.goto(url + "/?view=work")
                        navigation_item(page, "이상·변화 탐지").click()
                        page.locator('.method-picker [data-method-id="ruptures"]').click()
                        panel = page.locator(".change-point-options")
                        for key in ["time", "sequence"]:
                            checkbox = page.locator(".feature-selector").get_by_role(
                                "checkbox", name=key, exact=True
                            )
                            if checkbox.is_checked():
                                checkbox.uncheck()
                        select_value(
                            panel.get_by_role(
                                "combobox", name="1. 순서 컬럼", exact=True
                            ),
                            "time",
                        )
                        panel.get_by_role(
                            "button", name="순서 컬럼 추가", exact=True
                        ).click()
                        select_value(
                            panel.get_by_role(
                                "combobox", name="2. 순서 컬럼", exact=True
                            ),
                            "sequence",
                        )
                        for key in ["time", "sequence"]:
                            checkbox = page.locator(".feature-selector").get_by_role(
                                "checkbox", name=key, exact=True
                            )
                            if checkbox.is_checked():
                                checkbox.uncheck()
                        for key in ["reading", "other"]:
                            checkbox = page.locator(".feature-selector").get_by_role(
                                "checkbox", name=key, exact=True
                            )
                            if not checkbox.is_checked():
                                checkbox.check()
                        panel.locator("summary").click()
                        select_value(
                            panel.get_by_role(
                                "combobox", name="변화점 탐지 알고리즘", exact=True
                            ),
                            "window",
                        )
                        expect(
                            panel.get_by_text("윈도우 너비 (행)", exact=True)
                        ).to_be_visible()
                        select_value(
                            panel.get_by_role(
                                "combobox", name="변화점 탐지 알고리즘", exact=True
                            ),
                            "kernel",
                        )
                        expect(
                            panel.get_by_role("combobox", name="커널", exact=True)
                        ).to_be_visible()
                        expect(
                            panel.get_by_text("후보 탐색 간격 (행)", exact=True)
                        ).to_have_count(0)
                        select_value(
                            panel.get_by_role(
                                "combobox", name="변화점 탐지 알고리즘", exact=True
                            ),
                            "pelt",
                        )
                        panel.locator("summary").click()
                        expect(
                            panel.get_by_role(
                                "combobox", name="구간 비용 함수", exact=True
                            )
                        ).to_be_visible()
                        select_value(
                            panel.get_by_role(
                                "combobox", name="분석 범위 정책", exact=True
                            ),
                            "error",
                        )
                        expect(
                            page.get_by_role("button", name="분석 실행", exact=True)
                        ).to_be_disabled()
                        expect(page.locator(".analysis-preflight")).to_contain_text(
                            "20000", timeout=15000
                        )
                        select_value(
                            panel.get_by_role(
                                "combobox", name="분석 범위 정책", exact=True
                            ),
                            "latest",
                        )
                        panel.get_by_label("최근 분석 행 수 (N)", exact=True).fill(
                            "240"
                        )
                        penalty = panel.get_by_label("변화점 페널티", exact=True)
                        penalty.fill("20")
                        expect(penalty).to_have_value("20")
                        penalty.fill("10")
                        expect(penalty).to_have_value("10")
                        execute = page.get_by_role(
                            "button", name="분석 실행", exact=True
                        )
                        expect(execute).to_be_enabled(timeout=15000)
                        page.set_viewport_size({"width": 1700, "height": 1600})
                        panel.evaluate('(n)=>n.scrollIntoView({block:"center"})')
                        assert (
                            panel.bounding_box()["y"] >= 64
                        ), "Settings capture must not sit behind the sticky header"
                        panel.screenshot(path=str(args.output / "01-configuration.png"))
                        page.set_viewport_size({"width": 1700, "height": 1100})
                        execute.click()
                        expect(page.locator(".analysis-metrics")).to_be_visible(
                            timeout=30000
                        )
                        expect(page.locator(".analysis-metrics")).to_contain_text(
                            "탐지한 변화점 수"
                        )
                        expect(page.locator(".analysis-metrics")).to_contain_text(
                            "구간 수"
                        )
                        page.locator(".analysis-results").evaluate(
                            '(n)=>n.scrollIntoView({block:"start"})'
                        )
                        expect(
                            page.locator(".analysis-results .chart-canvas")
                        ).to_be_visible()
                        page.screenshot(path=str(args.output / "02-result.png"))
                        runs = page.request.get(
                            url + f"/api/analysis-runs?dataset_id={dataset}"
                        ).json()
                        assert runs
                        run = page.request.get(
                            url + "/api/analysis-runs/" + runs[0]["id"]
                        ).json()
                        assert run["result"]["source_rows"] == 20100
                        assert run["result"]["used_rows"] == 240
                        assert (
                            run["result"]["analysis_window"]["excluded_older_rows"]
                            == 19860
                        )
                        assert run["result"]["segmentation"]["breakpoints"] == [
                            80,
                            160,
                        ], run["result"]["segmentation"]
                        for view in ["plot", "summary", "table"]:
                            if view == "table":
                                select_result_table(page.locator('.analysis-result-table'),1)
                                page.locator('.result-table-actions').get_by_role('button',name='선택한 표를 대시보드로',exact=True).click()
                                continue
                            page.get_by_role(
                                "combobox", name="대시보드 결과 종류", exact=True
                            ).select_option(view)
                            page.get_by_role(
                                "button", name="대시보드로 보내기", exact=True
                            ).click()
                            page.wait_for_timeout(500)
                        board = None
                        for _ in range(100):
                            boards = page.request.get(url + "/api/dashboards").json()
                            for candidate in boards:
                                if (
                                    len(
                                        [
                                            w
                                            for w in candidate.get("widgets", [])
                                            if w.get("runId") == runs[0]["id"]
                                        ]
                                    )
                                    == 3
                                ):
                                    board = candidate
                                    break
                            if board:
                                break
                            page.wait_for_timeout(100)
                        assert board, "Analysis widget was not persisted"
                        widgets = [
                            w
                            for w in board["widgets"]
                            if w.get("runId") == runs[0]["id"]
                        ]
                        layouts = {
                            "plot": {"x": 0, "y": 0, "w": 860, "h": 720, "z": 1},
                            "summary": {"x": 880, "y": 0, "w": 440, "h": 230, "z": 2},
                            "table": {"x": 880, "y": 250, "w": 440, "h": 470, "z": 3},
                        }
                        for w in widgets:
                            w.update(placed=True, layout=layouts[w["view"]])
                        response = page.request.put(
                            url + "/api/dashboards/" + board["id"],
                            data={
                                "name": "공정 구간 변화 보고서",
                                "widgets": widgets,
                                "revision": board.get("revision", 0),
                            },
                        )
                        assert response.ok, response.text()
                        page.goto(url + "/?board=" + board["id"])
                        expect(
                            page.locator(".analysis-widget .chart-canvas")
                        ).to_be_visible(timeout=15000)
                        expect(page.locator(".analysis-widget")).to_have_count(3)
                        expect(
                            page.locator(".analysis-widget [role=grid]")
                        ).to_have_attribute("aria-rowcount", "7")
                        page.screenshot(path=str(args.output / "03-dashboard.png"))
                        profile = page.request.get(url + "/api/me").json()
                        profile["preferences"]["theme"] = "dark"
                        response = page.request.patch(
                            url + "/api/me",
                            data={
                                k: profile[k]
                                for k in ["display_name", "preferences", "revision"]
                            },
                        )
                        assert response.ok
                        page.reload()
                        expect(
                            page.locator(".analysis-widget .chart-canvas")
                        ).to_be_visible(timeout=15000)
                        page.screenshot(path=str(args.output / "04-dashboard-dark.png"))
                        assert not errors, errors
                        (args.output / "result.json").write_text(
                            json.dumps(
                                {
                                    "page_errors": errors,
                                    "breakpoints": [80, 160],
                                    "ordered_rows": 240,
                                    "population_rows": 20100,
                                    "excluded_older_rows": 19860,
                                    "features": 2,
                                    "dashboard_views": ["plot", "summary", "table"],
                                    "themes": ["light", "dark"],
                                },
                                indent=2,
                            )
                        )
                        print(
                            "PASS: six-algorithm controls, real PELT, composite order, joint measures and persisted dashboard plot"
                        )
                    except Exception:
                        page.screenshot(
                            path=str(args.output / "failure.png"), full_page=True
                        )
                        raise
                    finally:
                        browser.close()
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
