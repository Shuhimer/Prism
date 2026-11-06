import os
import shutil
"""Exercise observation windows against a disposable loopback API and real UI."""

import argparse
import io
import json
import time
from pathlib import Path

import polars as pl
from playwright.sync_api import expect, sync_playwright
from browser_navigation import navigation_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("/tmp/prism-distribution-scope/screens")
    )
    args = parser.parse_args()
    if not args.url.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Use a disposable loopback API only")
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH") or shutil.which("chromium") or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        page = browser.new_page(
            viewport={"width": 1600, "height": 1050}, locale="ko-KR"
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        me = page.request.get(args.url + "/api/me").json()
        me["preferences"].update(
            language="ko",
            theme="light",
            auto_recommend=False,
            navigation_position="top",
            default_page="builder",
        )
        assert page.request.patch(
            args.url + "/api/me",
            data={k: me[k] for k in ["display_name", "preferences", "revision"]},
        ).ok
        fixtures = []
        for n in [100000, 100001]:
            content = io.BytesIO()
            pl.DataFrame(
                {
                    "index": range(n),
                    "paired": range(n),
                    "segment": ["A" if i < n // 2 else "B" for i in range(n)],
                }
            ).write_parquet(content)
            name = f"분포 조회 기준 · {n:,}행 · {time.time_ns()}.parquet"
            response = page.request.post(
                args.url + "/api/datasets",
                multipart={
                    "file": {
                        "name": name,
                        "mimeType": "application/octet-stream",
                        "buffer": content.getvalue(),
                    }
                },
                timeout=120000,
            )
            assert response.ok, response.text()
            fixtures.append((name, response.json()["id"]))
        page.goto(args.url + "/?view=work")
        page.locator("#library-data-tab").click()
        shots = []
        responses = []

        def collect(response):
            if response.url.endswith("/distribution") and response.status == 200:
                responses.append(response.json())

        # First N uses a direct response; other modes complete via the jobs API.
        page.on("response", collect)

        def ready(count, total):
            expect(
                page.locator(".distribution-detail .explorer-histogram")
            ).to_be_visible(timeout=60000)
            expect(page.locator(".explorer-coverage")).to_contain_text(
                f"{count:,} / {total:,}", timeout=60000
            )

        def shot(file):
            page.locator(".distribution-scope-controls").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=str(args.output / file))
            shots.append({"file": file, **page.viewport_size})

        for i, (name, identifier) in enumerate(fixtures):
            page.locator(".dataset-list button").filter(has_text=name).click()
            navigation_item(page, "데이터 탐색").click()
            page.get_by_role("button", name="분포", exact=True).click()
            ready(100000 if i == 0 else 10000, 100000 + i)
            expect(
                page.get_by_role("combobox", name="조회 기준", exact=True)
            ).to_have_value("all" if i == 0 else "random")
            shot("01-default-all.png" if i == 0 else "02-default-random.png")
        count = page.get_by_role("spinbutton", name="조회 행 수", exact=True)
        expect(count).to_have_value("10000")
        count.fill("500")
        ready(10000, 100001)  # Editing does not submit or relabel the old result.
        page.get_by_role("button", name="적용", exact=True).click()
        ready(500, 100001)
        shot("03-custom-sample.png")
        for mode in ["first", "last"]:
            page.get_by_role("combobox", name="조회 기준", exact=True).select_option(
                mode
            )
            page.get_by_role("spinbutton", name="조회 행 수", exact=True).fill("25")
            page.get_by_role("button", name="적용", exact=True).click()
            ready(25, 100001)
            # Exact numeric ranges are asserted in the API tests; the UI labels must match.
            expect(page.locator(".explorer-coverage")).to_contain_text(
                "처음 N행" if mode == "first" else "마지막 N행"
            )
            shot("04-first.png" if mode == "first" else "05-last.png")
        page.get_by_role("spinbutton", name="조회 행 수", exact=True).fill("200000")
        page.get_by_role("button", name="적용", exact=True).click()
        ready(100001, 100001)
        expect(page.locator(".explorer-coverage")).to_contain_text("전체 행")
        page.get_by_role("combobox", name="조회 기준", exact=True).select_option("all")
        page.get_by_role("button", name="적용", exact=True).click()
        ready(100001, 100001)
        expect(
            page.get_by_role("spinbutton", name="조회 행 수", exact=True)
        ).to_have_count(0)
        page.set_viewport_size({"width": 390, "height": 844})
        shot("06-mobile-all.png")
        assert not errors, errors
        (args.output / "result.json").write_text(
            json.dumps(
                {
                    "fixtures": [100000, 100001],
                    "default_threshold_verified": True,
                    "custom_sample": 500,
                    "head_tail": 25,
                    "oversized_N": 200000,
                    "page_errors": errors,
                    "screenshots": shots,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        browser.close()
        print(
            "PASS: automatic threshold, editable sampling, head/tail, oversized N, all, mobile"
        )


if __name__ == "__main__":
    main()
