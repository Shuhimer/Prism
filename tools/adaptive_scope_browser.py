"""Exercise real oversized distribution, grouped and ordered analyses in a disposable UI."""

import argparse, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright, expect
from browser_inputs import select_value
from browser_navigation import navigation_item

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("/tmp/prism-adaptive-ui"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prism-adaptive-ui-") as directory:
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
                with httpx.Client(base_url=url, trust_env=False, timeout=120) as client:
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
                    n = 100200
                    i = np.arange(n)
                    rng = np.random.default_rng(42)
                    sparse = np.full(n, np.nan)
                    sparse[-50:] = rng.normal(size=50)
                    frame = pd.DataFrame(
                        {
                            "x": rng.normal(size=n) + (i >= n - 20000) * 3,
                            "z": rng.exponential(size=n),
                            "sparse": sparse,
                            "time": i // 4,
                            "sequence": i % 4,
                            "g": np.where(i < 5, "rare", "main"),
                        }
                    )
                    response = client.post(
                        "/api/datasets",
                        files={
                            "file": (
                                "Adaptive analysis scope.csv",
                                frame.to_csv(index=False).encode(),
                            )
                        },
                    )
                    response.raise_for_status()
                    dataset = response.json()["id"]
                with sync_playwright() as pw:
                    b = pw.chromium.launch(
                        executable_path=shutil.which("chromium"), args=["--no-sandbox"]
                    )
                    page = b.new_page(
                        viewport={"width": 1700, "height": 1200}, locale="ko-KR"
                    )
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    try:
                        page.goto(url + "/?view=work")
                        navigation_item(page, "기술통계·분포").click()

                        def method(label):
                            page.locator(
                                ".method-picker:visible .picker-grid"
                            ).get_by_role("button", name=label, exact=True).click()

                        def features(names):
                            area = page.locator(".feature-selector:visible")
                            area.get_by_role(
                                "button", name="전체 해제", exact=True
                            ).click()
                            for name in names:
                                area.get_by_role(
                                    "checkbox", name=name, exact=True
                                ).check()

                        def execute():
                            run = page.get_by_role(
                                "button", name="분석 실행", exact=True
                            )
                            expect(run).to_be_enabled(timeout=30000)
                            run.click()
                            expect(
                                page.locator(".analysis-result-actions")
                            ).to_be_visible(timeout=60000)
                            latest = page.request.get(
                                url + f"/api/analysis-runs?dataset_id={dataset}&limit=1"
                            ).json()[0]
                            return page.request.get(
                                url + "/api/analysis-runs/" + latest["id"]
                            ).json()["result"]

                        def capture(name):
                            page.locator(".analysis-results").evaluate(
                                '(n)=>n.scrollIntoView({block:"start"})'
                            )
                            page.screenshot(path=str(args.output / name))

                        method("누적분포 (ECDF)")
                        features(["x"])
                        scope = page.locator(".analysis-execution-scope")
                        expect(
                            scope.get_by_role("combobox", name="처리 범위", exact=True)
                        ).to_have_value("auto")
                        select_value(
                            scope.get_by_role("combobox", name="처리 범위", exact=True),
                            "exact",
                        )
                        expect(
                            page.get_by_role("button", name="분석 실행", exact=True)
                        ).to_be_disabled()
                        select_value(
                            scope.get_by_role("combobox", name="처리 범위", exact=True),
                            "auto",
                        )
                        result = execute()
                        assert (
                            result["automatic_selection"]["strategy"] == "uniform"
                            and result["used_rows"] == 5000
                        )
                        expect(page.locator(".analysis-results")).to_contain_text(
                            "관측 행 무작위 표본"
                        )
                        capture("01-ecdf-sample.png")
                        method("정규성 검정")
                        features(["x", "z", "sparse"])
                        result = execute()
                        entries = result["column_results"]
                        assert [entry["result"]["used_rows"] for entry in entries] == [
                            10000,
                            10000,
                            50,
                        ]
                        assert (
                            entries[2]["result"]["automatic_selection"]["strategy"]
                            == "valid_only"
                        )
                        expect(
                            page.locator(".column-analysis-results [role=grid]")
                        ).to_have_attribute("aria-rowcount", "4")
                        capture("02-per-column.png")
                        navigation_item(page, "통계검정").click()
                        method("Kruskal–Wallis")
                        features(["x"])
                        select_value(
                            page.get_by_role(
                                "combobox", name="집단 구분 열", exact=True
                            ),
                            "g",
                        )
                        result = execute()
                        assert (
                            result["automatic_selection"]["strategy"] == "stratified"
                            and result["used_rows"] == 50000
                        )
                        expect(page.locator(".analysis-results")).to_contain_text(
                            "그룹·클래스별 표본"
                        )
                        capture("03-grouped.png")
                        navigation_item(page, "시계열·변화 탐지").click()
                        method("회고적 CUSUM")
                        features(["x"])
                        order = page.locator(".order-columns:visible")
                        select_value(
                            order.get_by_role(
                                "combobox", name="1. 순서 컬럼", exact=True
                            ),
                            "time",
                        )
                        order.get_by_role(
                            "button", name="순서 컬럼 추가", exact=True
                        ).click()
                        select_value(
                            order.get_by_role(
                                "combobox", name="2. 순서 컬럼", exact=True
                            ),
                            "sequence",
                        )
                        result = execute()
                        assert (
                            result["automatic_selection"]["strategy"] == "latest"
                            and result["used_rows"] == 50000
                        )
                        assert (
                            result["analysis_window"]["first_order_key"] == "12550 | 0"
                        )
                        expect(page.locator(".analysis-results")).to_contain_text(
                            "최근 순서 구간"
                        )
                        capture("04-latest.png")
                        assert not errors, errors
                        (args.output / "result.json").write_text(
                            json.dumps(
                                {
                                    "population_rows": n,
                                    "ecdf_sample": 5000,
                                    "normality_rows": [10000, 10000, 50],
                                    "grouped_sample": 50000,
                                    "latest_rows": 50000,
                                    "first_order_key": "12550 | 0",
                                    "page_errors": errors,
                                },
                                indent=2,
                            )
                        )
                        print(
                            "PASS: strict/auto, ECDF sample, mixed per-column scope, retained groups and latest composite window on 100,200 source rows"
                        )
                    except Exception:
                        page.screenshot(
                            path=str(args.output / "failure.png"), full_page=True
                        )
                        raise
                    finally:
                        b.close()
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
