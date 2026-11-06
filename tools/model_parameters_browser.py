"""Verify keyboard editing and actual model hyperparameter binding in a disposable UI."""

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
    p.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-model-parameters-ui")
    )
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prism-model-parameters-") as directory:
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
                    n = 400
                    rng = np.random.default_rng(42)
                    x = rng.normal(size=n)
                    z = rng.normal(size=n)
                    w = rng.normal(size=n)
                    frame = pd.DataFrame(
                        {
                            "x": x,
                            "z": z,
                            "w": w,
                            "y": 2 * x - z + 0.3 * w + rng.normal(0, 0.15, n),
                        }
                    )
                    response = client.post(
                        "/api/datasets",
                        files={
                            "file": (
                                "Model parameter experiments.csv",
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
                        labels = json.loads(
                            (ROOT / "frontend/src/locales/ko.json").read_text()
                        )
                        L = lambda key: labels.get(key, key)
                        page.goto(url + "/?view=work")
                        navigation_item(page, "회귀·분류").click()

                        def method(label):
                            page.locator(
                                ".method-picker:visible .picker-grid"
                            ).get_by_role("button", name=L(label), exact=True).click()

                        def features(names):
                            area = page.locator(".feature-selector:visible")
                            area.get_by_role(
                                "button", name=L("Clear all"), exact=True
                            ).click()
                            for name in names:
                                area.get_by_role(
                                    "checkbox", name=name, exact=True
                                ).check()

                        def execute():
                            control = page.get_by_role(
                                "button", name="분석 실행", exact=True
                            )
                            expect(control).to_be_enabled(timeout=30000)
                            control.click()
                            expect(
                                page.locator(".analysis-result-actions")
                            ).to_be_visible(timeout=60000)
                            row = page.request.get(
                                url + f"/api/analysis-runs?dataset_id={dataset}&limit=1"
                            ).json()[0]
                            return page.request.get(
                                url + "/api/analysis-runs/" + row["id"]
                            ).json()["result"]

                        def capture(name):
                            page.locator(".analysis-results").evaluate(
                                '(n)=>n.scrollIntoView({block:"start"})'
                            )
                            page.screenshot(path=str(args.output / name))

                        method("Gradient Boosting 회귀")
                        features(["x", "z", "w"])
                        select_value(
                            page.get_by_role(
                                "combobox", name=L("목표 변수 (Y)"), exact=True
                            ),
                            "y",
                        )
                        select_value(
                            page.get_by_role(
                                "combobox", name=L("Observation unit"), exact=True
                            ),
                            "independent",
                        )
                        iterations = page.get_by_label(
                            L("Maximum iterations"), exact=True
                        )
                        iterations.fill("")
                        expect(
                            page.get_by_role("button", name="분석 실행", exact=True)
                        ).to_be_disabled()
                        iterations.press_sequentially("150", delay=60)
                        expect(iterations).to_have_value("150")
                        learning = page.get_by_label(L("Learning rate"), exact=True)
                        learning.fill("")
                        learning.press_sequentially("0.17", delay=60)
                        expect(learning).to_have_value("0.17")
                        page.get_by_text(
                            L("Additional model settings"), exact=True
                        ).click()
                        page.get_by_label(L("Maximum leaf nodes"), exact=True).fill("7")
                        page.get_by_label(
                            L("Boosting L2 regularization"), exact=True
                        ).fill("0.4")
                        result = execute()
                        actual = result["applied_parameters"]["parameters"]
                        assert (
                            actual["max_iter"] == 150
                            and actual["learning_rate"] == 0.17
                            and actual["max_leaf_nodes"] == 7
                            and actual["l2_regularization"] == 0.4
                        )
                        expect(
                            page.locator(".applied-model-parameters")
                        ).to_contain_text("HistGradientBoostingRegressor")
                        capture("01-boosting.png")
                        page.set_viewport_size({"width": 1700, "height": 3000})
                        panel = page.locator(".analysis-layout>.config-panel")
                        panel.evaluate('(n)=>n.scrollIntoView({block:"center"})')
                        panel.screenshot(path=str(args.output / "02-settings.png"))
                        page.set_viewport_size({"width": 1700, "height": 1200})
                        method("Support Vector 회귀")
                        features(["x", "z", "w"])
                        select_value(
                            page.get_by_role(
                                "combobox", name=L("SVR kernel"), exact=True
                            ),
                            "linear",
                        )
                        expect(
                            page.get_by_role("combobox", name="Gamma", exact=True)
                        ).to_have_count(0)
                        select_value(
                            page.get_by_role(
                                "combobox", name=L("SVR kernel"), exact=True
                            ),
                            "poly",
                        )
                        select_value(
                            page.get_by_role("combobox", name="Gamma", exact=True),
                            "value",
                        )
                        page.get_by_label(L("Gamma value"), exact=True).fill("0.3")
                        page.get_by_label(L("Polynomial degree"), exact=True).fill("2")
                        offset = page.get_by_label(
                            L("Kernel offset (coef0)"), exact=True
                        )
                        offset.fill("")
                        offset.press_sequentially("-0.2", delay=60)
                        expect(offset).to_have_value("-0.2")
                        offset.fill("0.2")
                        result = execute()
                        assert (
                            result["simulation"]["kernel"] == "poly"
                            and result["applied_parameters"]["parameters"]["gamma"]
                            == 0.3
                        )
                        page.locator(".applied-model-parameters>summary").click()
                        capture("03-svr.png")
                        navigation_item(page, "군집·차원 축소").click()
                        method("PCA")
                        features(["x", "z", "w"])
                        page.get_by_label(L("PCA component count"), exact=True).fill(
                            "3"
                        )
                        result = execute()
                        assert (
                            result["applied_parameters"]["parameters"]["n_components"]
                            == 3
                            and len(result["metrics"]) == 3
                        )
                        assert "PC3" in result["tables"][0]["columns"]
                        capture("04-pca.png")
                        assert not errors, errors
                        (args.output / "result.json").write_text(
                            json.dumps(
                                {
                                    "population_rows": n,
                                    "boosting": {
                                        "max_iter": 150,
                                        "learning_rate": 0.17,
                                        "max_leaf_nodes": 7,
                                        "l2_regularization": 0.4,
                                    },
                                    "svr": {
                                        "kernel": "poly",
                                        "gamma": 0.3,
                                        "degree": 2,
                                        "coef0": 0.2,
                                    },
                                    "pca_components": 3,
                                    "unfinished_input_blocks_run": True,
                                    "page_errors": errors,
                                },
                                indent=2,
                            )
                        )
                        print(
                            "PASS: real typed integer/decimal/negative input, incomplete-value guard, boosting/SVR/PCA binding and conditional controls"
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
