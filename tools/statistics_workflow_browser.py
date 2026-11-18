"""Exercise sequential guidance, guarded execution and retained results in a disposable UI."""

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
        "--output", type=Path, default=Path("/tmp/prism-complete-contract-review/workflow")
    )
    p.add_argument('--language',choices=['en','ko'],default='en')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prism-fundamental-tests-") as directory:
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
                        language=args.language, theme="light", auto_recommend=False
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
                            "count": rng.poisson(np.exp(.4 + .25*x - .2*z)),
                            "category": np.where(np.arange(n)%2, "yes", "no"),
                        }
                    )
                    response = client.post(
                        "/api/datasets",
                        files={
                            "file": (
                                "Fundamental statistical tests.csv",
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
                        viewport={"width": 1600, "height": 1000}, locale="ko-KR" if args.language=="ko" else "en-US"
                    )
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    try:
                        page.goto(url + '/?view=work')
                        navigation_item(page, 'Analysis guide').click()
                        expect(page.locator('[data-guide-option]')).to_have_count(7)
                        page.screenshot(path=str(args.output/'00-guide-root-seven-purposes.png'))
                        page.locator('[data-guide-option="diagnostics"]').click()
                        page.screenshot(path=str(args.output/'01-foundation-purposes.png'))
                        page.locator('[data-guide-option="proportion"]').click()
                        posts=[]
                        page.on('request',lambda request:posts.append(request.url) if '/analysis?background=true' in request.url else None)
                        page.locator('[data-guide-method="binomial_test"]').click()
                        steps = page.locator('.analysis-steps')
                        expect(steps).to_be_visible()
                        expect(steps).not_to_have_attribute('open', '')
                        steps.locator(':scope > summary').click()
                        workflow=page.locator('.analysis-workflow:visible')
                        expect(workflow).to_be_visible()
                        expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
                        assert not posts
                        workflow.locator('summary').click()
                        expect(workflow).to_contain_text('Define the success category')
                        select_value(page.get_by_role('combobox',name='Category column',exact=True),'category')
                        select_value(page.get_by_role('combobox',name='Success category',exact=True),'["string","yes"]')
                        run=page.get_by_role('button',name='Run analysis',exact=True)
                        expect(run).to_be_enabled(timeout=30000)
                        workflow.scroll_into_view_if_needed()
                        page.screenshot(path=str(args.output/'02-guided-checks-configured.png'))
                        run.click()
                        expect(page.locator('.analysis-result-actions')).to_be_visible(timeout=60000)
                        assert len(posts)==1
                        expect(workflow.get_by_role('button',name='Read and share',exact=True)).to_have_attribute('aria-current','step')
                        page.screenshot(path=str(args.output/'03-read-and-share.png'))
                        workflow.locator('summary').click()
                        page.set_viewport_size({'width':1600,'height':1200})
                        page.evaluate('window.scrollTo(0,0)')
                        page.screenshot(path=str(args.output/'03b-compact-workflow-successful-result.png'))
                        page.set_viewport_size({'width':1600,'height':1000})
                        workflow.get_by_role('button',name='Question and design',exact=True).click()
                        expect(page.locator('[data-guide-method="binomial_test"]')).to_be_visible()
                        expect(page.locator('.guide-answer-trail')).to_contain_text('A yes/no proportion')
                        page.locator('[data-guide-method="binomial_test"]').click()
                        expect(page.locator('.analysis-result-actions')).to_be_visible()
                        assert len(posts)==1
                        workflow.get_by_role('button',name='Inspect data',exact=True).click()
                        expect(page.locator('.analysis-workflow:visible')).to_have_count(0)
                        page.get_by_role('button',name='Choose an analysis',exact=True).click()
                        page.locator('[data-guide-method="binomial_test"]').click()
                        expect(page.locator('.analysis-result-actions')).to_be_visible()
                        page.set_viewport_size({'width':390,'height':844})
                        page.evaluate('window.scrollTo(0,0)')
                        page.screenshot(path=str(args.output/'04-mobile-retained-result.png'))
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),'Mobile overflow'
                        assert not errors,errors
                        (args.output/'result.json').write_text(json.dumps({'checks':{'foundation_purposes':True,'no_automatic_execution':True,'guided_checks_in_analysis':True,'explicit_run':True,'same_method_retains_result':True,'explore_return_retains_answers_and_result':True,'mobile_no_overflow':True},'page_errors':errors},indent=2))
                        print('PASS: guided workflow, explicit run, retained results and responsive layout')
                    except Exception:
                        page.screenshot(path=str(args.output/'failure.png'),full_page=True)
                        (args.output/'failure.html').write_text(page.content())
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


if __name__ == '__main__':
    main()
