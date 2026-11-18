"""Exercise fundamental-test inputs, guarded execution and count-model scenarios in a disposable UI."""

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
        "--output", type=Path, default=Path("/tmp/prism-fundamental-tests-ui")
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
                        labels = json.loads(
                            (ROOT / f"frontend/src/locales/{args.language}.json").read_text()
                        )
                        L = lambda key: labels.get(key, key)
                        page.goto(url + "/?view=work")
                        navigation_item(page, "통계검정" if args.language=="ko" else "Statistical tests").click()
                        records = {}

                        def method(identifier):
                            page.locator(f'.method-picker:visible [data-method-id="{identifier}"]').click()

                        def combo(label, value):
                            select_value(page.get_by_role('combobox', name=L(label), exact=True), value)

                        run = page.get_by_role('button', name=L('분석 실행'), exact=True)

                        def capture(name,target='.analysis-results'):
                            if target=='top':page.evaluate('window.scrollTo(0,0)')
                            else:page.locator(target).evaluate('(n)=>n.scrollIntoView({block:"start"})')
                            page.screenshot(path=str(args.output / name))
                            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Horizontal page overflow'

                        def execute(identifier):
                            expect(run).to_be_enabled(timeout=30000)
                            run.click()
                            expect(page.locator('.analysis-result-actions')).to_be_visible(timeout=60000)
                            rows = page.request.get(url+f'/api/analysis-runs?dataset_id={dataset}&limit=1').json()
                            result = page.request.get(url+'/api/analysis-runs/'+rows[0]['id']).json()['result']
                            assert result['method'] == identifier
                            print('Completed UI run:',identifier,flush=True)
                            records[identifier] = result
                            return result

                        def features(names):
                            area = page.locator('.feature-selector:visible')
                            clear=area.get_by_role('button', name=L('Clear all'), exact=True)
                            if clear.is_enabled():clear.click()
                            for name in names:
                                area.get_by_role('checkbox', name=name, exact=True).check()

                        expect(page.locator('.method-picker:visible [data-method-id="binomial_test"]')).to_be_visible(timeout=30000)
                        order = page.locator('.method-picker:visible [data-method-id]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.methodId)')
                        assert order.index('binomial_test') < order.index('chi_square') < order.index('chi_square_gof')
                        capture('00-test-method-order.png','top')
                        method('binomial_test')
                        combo('Category column', 'category')
                        expect(run).to_be_disabled()
                        expect(page.locator('.feature-selector:visible')).to_have_count(0)
                        success='["string","yes"]'
                        combo('Success category', success)
                        page.get_by_label(L('Null success probability'), exact=True).fill('')
                        expect(run).to_be_disabled()
                        page.get_by_label(L('Null success probability'), exact=True).fill('0.5')
                        result=execute('binomial_test')
                        assert result['parameters']['positive_category']==success
                        capture('01-binomial-light.png')

                        method('chi_square_gof')
                        combo('Category column','category')
                        expect(run).to_be_disabled()
                        for token in ['["string","no"]',success]:
                            combo('Observed category to add',token)
                            page.get_by_role('button',name=L('Add category'),exact=True).click()
                        expect(run).to_be_disabled()
                        page.get_by_role('button',name=L('Use equal probabilities for added categories'),exact=True).click()
                        result=execute('chi_square_gof')
                        assert [row['probability'] for row in result['parameters']['gof_expected']]==[.5,.5]
                        with page.expect_response(lambda response:'/analysis/candidates' in response.url and response.request.method=='POST') as automatic:
                            page.locator('.config-panel').get_by_role('button',name=L('Auto select'),exact=True).click()
                        selection=automatic.value.json()
                        if automatic.value.status==202:
                            for _ in range(600):
                                job=page.request.get(url+'/api/jobs/'+selection['id']).json()
                                if job['status']=='succeeded':
                                    selection=job['result']['value'];break
                                assert job['status'] not in ['failed','cancelled'],job
                                time.sleep(.1)
                            else:raise RuntimeError('Candidate assessment did not finish')
                        assert selection['selected']==['category'] and selection.get('hypothesis_column_preserved') is True,selection
                        assert automatic.value.request.post_data_json['features']==['category']
                        expect(page.get_by_role('combobox',name=L('Category column'),exact=True)).to_have_value('category')
                        expect(page.get_by_label(L('Probability')+' · no (string)',exact=True)).to_have_value('0.5')
                        expect(page.get_by_label(L('Probability')+' · yes (string)',exact=True)).to_have_value('0.5')
                        result=execute('chi_square_gof')
                        assert len(result['parameters']['gof_expected'])==2
                        capture('02-gof-light.png')
                        # Add an explicit unobserved null category through typed controls.
                        page.get_by_text(L('Add a category absent from the data'),exact=True).click()
                        page.get_by_label(L('Category value'),exact=True).fill('absent')
                        page.get_by_role('button',name=L('Add category'),exact=True).last.click()
                        expect(run).to_be_disabled()
                        page.get_by_role('button',name=L('Use equal probabilities for added categories'),exact=True).click()
                        result=execute('chi_square_gof')
                        assert any(row['category_token']=='["string","absent"]' for row in result['parameters']['gof_expected'])

                        method('sign_test')
                        features(['x','z'])
                        page.get_by_label(L('Null median'),exact=True).fill('9007199254740993')
                        expect(run).to_be_disabled()
                        page.get_by_label(L('Null median'),exact=True).fill('0')
                        result=execute('sign_test')
                        assert len(result['column_results'])==2
                        capture('03-sign-multi-light.png')

                        navigation_item(page,'회귀·분류' if args.language=='ko' else 'Regression & classification').click()
                        method('poisson_regression')
                        features(['x','z'])
                        combo('Target variable (Y)','count')
                        result=execute('poisson_regression')
                        assert result['simulation']['features']==['x','z']
                        scenario=page.locator('.scenario-panel')
                        expect(scenario).to_be_visible()
                        scenario.get_by_role('checkbox',name=L('Vary two predictors together'),exact=True).check()
                        expect(scenario.locator('.response-surface')).to_be_visible(timeout=30000)
                        capture('04-poisson-light.png')
                        capture('05-poisson-surface-light.png','.scenario-panel')
                        page.evaluate("document.documentElement.dataset.theme='dark';document.documentElement.style.colorScheme='dark'")
                        capture('06-poisson-surface-dark.png','.scenario-panel')
                        page.set_viewport_size({'width':760,'height':1000})
                        capture('07-poisson-responsive.png','.scenario-panel')
                        assert not errors,errors
                        (args.output/'result.json').write_text(json.dumps({'language':args.language,'methods':list(records),'picker_order':order,'checks':{'missing_settings_disable_run':True,'unsafe_integer_reference_rejected':True,'explicit_null_support':True,'auto_selection_retains_configured_null':True,'independent_sign_columns':True,'poisson_surface':True,'no_overflow':True},'page_errors':errors},indent=2))
                        print('PASS: four real UI runs, explicit typed support, incomplete guards, sign family, Poisson surface, themes and responsive overflow')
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
