"""Fresh-account novice data intake, descriptive analysis and exploration regression.

Uses an isolated local service and writes captures to the requested output directory.
"""

import argparse
import contextlib
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import httpx
from cryptography.fernet import Fernet
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def server(static_dir: Path):
    with tempfile.TemporaryDirectory(prefix="prism-novice-journey-") as folder:
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        env = {
            **os.environ,
            "DATA_VIZ_MODE": "local",
            "DATA_VIZ_DATA_DIR": folder,
            "PRISM_STATIC_DIR": str(static_dir),
            "PRISM_CONNECTOR_ENCRYPTION_KEY": Fernet.generate_key().decode(),
            "POLARS_MAX_THREADS": "2",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
        }
        for key in ("PRISM_AI_API_KEY", "PRISM_AI_MODEL", "PRISM_AI_BASE_URL"):
            env.pop(key, None)
        log_path = Path(folder) / "api.log"
        log = log_path.open("w")
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--app-dir",
                str(ROOT / "backend"),
                "--fd",
                str(listener.fileno()),
            ],
            env=env,
            pass_fds=(listener.fileno(),),
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        listener.close()
        try:
            with httpx.Client(trust_env=False) as api:
                for _ in range(300):
                    if process.poll() is not None:
                        raise RuntimeError("Disposable API stopped: " + log_path.read_text()[-3000:])
                    try:
                        if api.get(url + "/api/ready").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("API readiness timeout")
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            log.close()


def run(url, out):
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, locale="ko-KR")
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            profile = page.request.get(url + "/api/me").json()
            assert profile["preferences"]["default_page"] == "management", profile["preferences"]
            profile["preferences"].update(
                language="ko", theme="light", navigation_position="top", auto_recommend=True
            )
            assert page.request.patch(
                url + "/api/me", data={k: profile[k] for k in ("display_name", "preferences", "revision")}
            ).ok
            page.goto(url + "/?view=work", wait_until="networkidle")
            expect(page.get_by_role("heading", name="데이터 관리", exact=True)).to_be_visible(timeout=30000)
            expect(page.locator(".management-import")).to_be_visible()
            expect(page.get_by_role("button", name="데이터 업로드", exact=True)).to_be_visible()
            expect(page.get_by_role("button", name="데이터 붙여넣기", exact=True)).to_be_visible()
            assert page.request.get(url + "/api/agent/status").json()["enabled"] is False
            assert page.locator(".management-assets").count() == 0
            assert page.locator(".management-asset").count() == 0
            page.screenshot(path=str(out / "01-first-run-management.png"), full_page=True)

            csv = "team,amount,visits,comment\nA,10,2,첫째\nA,20,4,둘째\nB,30,6,셋째\nB,,8,넷째\n"
            opener = page.get_by_role("button", name="사용 가이드", exact=True)
            opener.focus()
            page.keyboard.press("Enter")
            guide = page.get_by_role("dialog", name="데이터에서 대시보드까지")
            expect(guide.get_by_role("button", name="가이드 닫기")).to_be_focused()
            page.keyboard.press("Shift+Tab")
            assert guide.evaluate("element => element.contains(document.activeElement)")
            page.keyboard.press("Escape")
            expect(opener).to_be_focused()
            with page.expect_file_chooser() as chooser:
                page.get_by_role("button", name="데이터 업로드", exact=True).click()
            chooser.value.set_files(
                {"name": "novice-mixed.csv", "mimeType": "text/csv", "buffer": csv.encode()}
            )
            asset = page.locator(".management-asset").filter(has_text="novice-mixed.csv")
            expect(asset).to_be_visible(timeout=30000)
            assert page.request.get(url + "/api/agent/status").json()["enabled"] is False
            assert page.locator(".agent-recommendation,.agent-panel").count() == 0
            expect(page.locator(".management-detail h3")).to_have_text("novice-mixed.csv", timeout=30000)
            expect(page.get_by_role("button", name="데이터 탐색", exact=True)).to_be_visible()
            summarize = page.get_by_role("button", name="기초 통계 분석", exact=True)
            expect(summarize).to_be_visible()
            page.screenshot(path=str(out / "02-uploaded-selected.png"), full_page=True)

            # From selected dataset, explore, then confirm both navigation actions.
            page.get_by_role("button", name="데이터 탐색", exact=True).click()
            expect(page.get_by_role("button", name="기초 통계 분석", exact=True)).to_be_visible(timeout=30000)
            expect(page.get_by_role("button", name="차트 만들기", exact=True)).to_be_visible()
            page.screenshot(path=str(out / "03-explorer-from-management.png"), full_page=True)

            # The novice summary CTA performs a real descriptive analysis.
            page.get_by_role("button", name="기초 통계 분석", exact=True).click()
            expect(page.locator(".config-panel")).to_be_visible(timeout=30000)
            # Fresh descriptive selection should include text, numeric, and missingness-bearing columns.
            config = page.locator(".config-panel")
            expect(config).to_contain_text("team")
            expect(config).to_contain_text("amount")
            expect(config).to_contain_text("comment")
            page.screenshot(path=str(out / "04-descriptive-config.png"), full_page=True)
            run_button = page.get_by_role("button", name="분석 실행", exact=True)
            expect(run_button).to_be_enabled(timeout=30000)
            run_button.click()
            results = page.locator(".analysis-results")
            expect(results).to_be_visible(timeout=60000)
            expect(results).to_contain_text("amount", timeout=60000)
            expect(results).to_contain_text("20", timeout=60000)
            expect(results).to_contain_text("유효값", timeout=60000)
            expect(results).to_contain_text("완료", timeout=60000)
            rows = page.locator(".analysis-result-table tbody tr")
            expect(rows).to_have_count(4, timeout=30000)
            table_rows = [row.inner_text().splitlines() for row in rows.all()]
            assert [row[1] for row in table_rows] == ["team", "amount", "visits", "comment"], table_rows
            amount_row = " ".join(table_rows[1])
            assert all(value in amount_row for value in ("amount", "3", "20")), amount_row
            expect(results).to_contain_text("amount: 유효값 3개, 평균 20, 보고된 중앙값 20", timeout=30000)
            assert (
                "전체 행" in results.inner_text()
                and "4 사용 행" in results.inner_text()
                and "유효값 3개" in results.inner_text()
            )
            page.screenshot(path=str(out / "05-descriptive-result.png"), full_page=True)

            # Enter exploration from the completed analysis and return to its result.
            steps = page.locator(".analysis-steps")
            steps.locator("summary").filter(has_text="분석 단계").click()
            nav = page.get_by_role("button", name="데이터 살펴보기", exact=True)
            nav.click()
            expect(page.get_by_role("button", name="분석으로 돌아가기", exact=True)).to_be_visible(
                timeout=30000
            )
            expect(page.get_by_role("button", name="차트 만들기", exact=True)).to_be_visible()
            page.get_by_role("button", name="분석으로 돌아가기", exact=True).click()
            expect(page.locator(".analysis-results")).to_be_visible(timeout=30000)

            # A completed run can be handed to the dashboard as an unplaced report widget.
            page.get_by_role("button", name="대시보드로 보내기", exact=True).click()
            expect(page.locator(".toast[role=status]")).to_contain_text("미배치 위젯", timeout=30000)
            page.screenshot(path=str(out / "10-report-handoff.png"), full_page=True)

            page.get_by_role("button", name="대시보드에서 배치", exact=True).click()
            place = page.locator(".shelf-card").get_by_role("button", name="배치", exact=True)
            expect(place).to_be_focused(timeout=15000)
            place.press("Enter")
            expect(page.locator(".shelf-heading")).to_contain_text("1개 배치 · 0개 미배치")

            # Persisted account preferences survive navigation and reload.
            live = page.request.get(url + "/api/me").json()
            live["preferences"].update(
                language="ko",
                theme="dark",
                default_page="management",
                auto_recommend=True,
                navigation_position="top",
            )
            assert page.request.patch(
                url + "/api/me", data={k: live[k] for k in ("display_name", "preferences", "revision")}
            ).ok
            page.goto(url + "/?view=work", wait_until="networkidle")
            expect(page.get_by_role("heading", name="데이터 관리", exact=True)).to_be_visible(timeout=30000)
            assert page.request.get(url + "/api/me").json()["preferences"]["default_page"] == "management"
            page.screenshot(path=str(out / "06-dark-management.png"), full_page=True)

            # Explicitly persisted existing builder landing still wins after reload.
            live = page.request.get(url + "/api/me").json()
            live["preferences"]["default_page"] = "builder"
            assert page.request.patch(
                url + "/api/me", data={k: live[k] for k in ("display_name", "preferences", "revision")}
            ).ok
            page.goto(url + "/?view=work", wait_until="networkidle")
            expect(page.get_by_role("heading", name="차트 빌더", exact=True)).to_be_visible(timeout=30000)
            assert page.request.get(url + "/api/me").json()["preferences"]["default_page"] == "builder"
            live = page.request.get(url + "/api/me").json()
            live["preferences"]["default_page"] = "management"
            assert page.request.patch(
                url + "/api/me", data={k: live[k] for k in ("display_name", "preferences", "revision")}
            ).ok
            page.goto(url + "/", wait_until="networkidle")
            expect(page.get_by_role("link", name="작업 공간 열기", exact=True)).to_be_visible(timeout=30000)
            page.get_by_role("link", name="작업 공간 열기", exact=True).click()
            expect(page.get_by_role("heading", name="데이터 관리", exact=True)).to_be_visible(timeout=30000)

            boards = page.request.get(url + "/api/dashboards").json()
            board = boards[0]
            page.goto(url + f"/?board={board['id']}", wait_until="networkidle")
            board_name = page.get_by_role("textbox", name="대시보드 이름", exact=True)
            expect(board_name).to_be_visible(timeout=30000)
            assert board_name.input_value() == board["name"]
            page.screenshot(path=str(out / "11-board-deep-link.png"), full_page=True)
            page.goto(url + "/?view=work", wait_until="networkidle")
            expect(page.get_by_role("heading", name="데이터 관리", exact=True)).to_be_visible(timeout=30000)

            page.set_viewport_size({"width": 390, "height": 844})
            asset = page.locator(".management-asset").filter(has_text="novice-mixed.csv")
            asset.click()
            expect(page.locator(".management-detail h3")).to_have_text("novice-mixed.csv")
            expect(page.locator(".management-detail h3")).to_be_focused()
            back = page.get_by_role("button", name="데이터 목록으로", exact=True)
            back.focus()
            page.keyboard.press("Enter")
            expect(asset).to_be_focused()
            asset.click()
            expect(page.locator(".management-detail h3")).to_be_focused()
            assert not page.evaluate(
                "document.documentElement.scrollWidth>innerWidth"
            ), "management horizontal overflow at 390px"
            page.screenshot(path=str(out / "07-mobile-selected.png"), full_page=True)
            page.get_by_role("button", name="데이터 탐색", exact=True).click()
            expect(page.locator(".data-exploration")).to_be_visible(timeout=30000)
            assert not page.evaluate(
                "document.documentElement.scrollWidth>innerWidth"
            ), "explorer horizontal overflow at 390px"
            page.screenshot(path=str(out / "08-mobile-explorer.png"), full_page=True)
            page.get_by_role("button", name="기초 통계 분석", exact=True).click()
            expect(page.locator(".config-panel")).to_be_visible(timeout=30000)
            assert not page.evaluate(
                "document.documentElement.scrollWidth>innerWidth"
            ), "analysis overflow at 390px"
            page.screenshot(path=str(out / "09-mobile-analysis.png"), full_page=True)
            assert not errors, errors
            print(
                f"PASS: first-run upload, summary and explore return, selected dataset, descriptive values, dark/mobile; screenshots={out}; page_errors={errors}"
            )
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=ROOT / "frontend" / "dist")
    parser.add_argument("--output", type=Path, default=Path("/tmp/prism-novice-audit/after"))
    args = parser.parse_args()
    if not (args.dist / "index.html").exists():
        parser.error(f"Build frontend first: {args.dist}")
    with server(args.dist) as base:
        run(base, args.output)
