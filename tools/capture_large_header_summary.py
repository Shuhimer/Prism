"""Synthetic million-row/300-column header-summary capture, not an upload or SLA benchmark."""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not base.startswith(("http://127.0.0.1:", "http://localhost:")):
        parser.error("Disposable local API required")
    folder = args.data_dir.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    count = 1_000_000
    names = [
        "배치",
        "지역",
        "설비",
        "온도 (°C)",
        "압력 (bar)",
        "생산량",
        "불량률 (%)",
        "가동률 (%)",
        "전력 (kWh)",
    ] + [f"측정 변수 {i:03d}" for i in range(10, 301)]
    path = folder / "large-header.parquet"
    rng = np.random.default_rng(42)
    writer = None
    try:
        for start in range(0, count, 32_000):
            n = min(32_000, count - start)
            index = np.arange(start, start + n, dtype=np.int64)
            columns = {
                names[0]: np.array(["주간 A", "주간 B", "야간 A", "야간 B"])[
                    index // 250_000
                ],
                names[1]: np.array(["서울", "부산", "인천", "대구", "광주", "대전"])[
                    index % 6
                ],
                names[2]: np.array(["설비 A", "설비 B", "설비 C", "설비 D"])[index % 4],
                names[3]: np.round(rng.normal(72, 3.2, n), 2),
                names[4]: np.round(rng.lognormal(1.5, 0.28, n), 3),
                names[5]: rng.integers(400, 1100, n, dtype=np.int32),
                names[6]: np.round(np.minimum(rng.exponential(0.8, n), 10), 3),
                names[7]: np.round(rng.beta(9, 2, n) * 100, 2),
                names[8]: np.round(rng.gamma(3, 30, n), 2),
                **{
                    name: ((index * (i % 17 + 1) + i * 7) % 101).astype(np.int16)
                    for i, name in enumerate(names[9:], 9)
                },
            }
            table = pa.table(columns)
            if writer is None:
                writer = pq.ParquetWriter(path, table.schema, compression="zstd")
            writer.write_table(table, row_group_size=n)
    finally:
        if writer:
            writer.close()
    metadata = pq.ParquetFile(path)
    assert metadata.metadata.num_rows == count and len(metadata.schema_arrow) == 300
    # Seed a disposable catalog with actual file schema and row count. Do not
    # pretend full upload profiling/statistical metadata was benchmarked here.
    from app import storage

    storage.DB_PATH = folder / "workspace.sqlite3"
    columns = [
        {
            "name": field.name,
            "dtype": (
                "VARCHAR"
                if pa.types.is_string(field.type)
                else "DOUBLE" if pa.types.is_floating(field.type) else "INTEGER"
            ),
            "numeric": not pa.types.is_string(field.type),
            "missing": 0,
        }
        for field in metadata.schema_arrow
    ]
    profile = {
        "rows": count,
        "total_columns": 300,
        "columns": columns,
        "preview": [],
        "preview_columns": names[:100],
        "preview_truncated_columns": True,
        "summary": [],
    }
    source = "large-header-demo"
    with storage.connect() as connection:
        connection.execute(
            "INSERT INTO datasets(id,name,created_at,rows,columns,content,definition,profile_json) VALUES(?,?,?,?,?,?,?,?)",
            (
                source,
                "제조 운영 측정 · 100만 행 · 300컬럼",
                datetime.now(timezone.utc).isoformat(),
                count,
                300,
                b"",
                json.dumps({"kind": "file", "path": path.name}),
                json.dumps(profile, ensure_ascii=False),
            ),
        )
    labels = json.loads(
        (
            Path(__file__).resolve().parents[1] / "frontend/src/locales/ko.json"
        ).read_text()
    )
    L = lambda key: labels.get(key, key)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PRISM_CHROMIUM_PATH")
            or pw.chromium.executable_path,
            args=["--no-sandbox"],
            ignore_default_args=["--hide-scrollbars"],
        )
        p = browser.new_page(viewport={"width": 1800, "height": 1120}, locale="ko-KR")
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
        p.goto(base + "/?view=work")
        navigation_item(p, L("데이터 탐색")).click()
        p.locator("#main-content").get_by_role(
            "button", name="데이터", exact=True
        ).click()
        viewport = p.locator(".dataset-viewport")
        grid = viewport.get_by_role("grid")
        expect(grid).to_have_attribute("aria-colcount", "301", timeout=30000)
        expect(
            viewport.locator('[data-cell-row="0"][data-cell-column="0"]')
        ).to_have_text("주간 A", timeout=30000)
        toggle = viewport.get_by_role("button", name=L("Header summary"), exact=True)
        expect(toggle).to_have_attribute("aria-pressed", "false")
        expect(viewport.locator(".header-summary-cell")).to_have_count(0)
        held = []

        def delay_summary(route):
            held.append(route)

        p.route("**/distribution", delay_summary)
        toggle.click()
        expect(viewport.locator(".header-summary-loading").first).to_be_visible()
        # Hold summary HTTP responses. Rows must still reach the real server.
        for _ in range(3):
            p.wait_for_timeout(100)
        assert 1 <= len(held) <= 2, len(held)
        scroller = viewport.locator(".virtual-table")
        scroller.evaluate("(node)=>node.scrollTop=node.scrollHeight")
        last = viewport.locator(f'[data-cell-row="{count-1}"][data-cell-column="0"]')
        expect(last).to_have_text("야간 B", timeout=30000)
        assert not errors, errors
        pending_check = {
            "summary_responses_held": len(held),
            "last_row_read_while_pending": count,
            "row_value": "야간 B",
        }
        for route in held:
            try:
                route.continue_()
            except Exception:
                pass
        p.unroute("**/distribution", delay_summary)
        scroller.evaluate("(node)=>node.scrollTop=0")

        def ready():
            expect(viewport.locator(".header-summary-loading")).to_have_count(
                0, timeout=60000
            )
            expect(viewport.locator(".header-summary-retry")).to_have_count(0)
            expect(viewport.get_by_title(L("불러오는 중"), exact=True)).to_have_count(
                0, timeout=30000
            )
            expect(viewport).to_have_attribute("aria-busy", "false")

        def shot(name):
            ready()
            p.screenshot(path=str(args.output / name), animations="disabled")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

        ready()
        summary = viewport.locator(".header-summary-content svg").first
        expect(summary).to_have_attribute(
            "aria-label", __import__("re").compile("10000")
        )
        shot("01-million-rows-300-columns.png")
        scroller.evaluate("(node)=>node.scrollLeft=node.scrollWidth")
        end = viewport.get_by_role("columnheader").filter(
            has=p.get_by_role(
                "button", name=L("Sort by {0}").replace("{0}", names[-1]), exact=True
            )
        )
        expect(end.locator(".header-summary-content svg")).to_be_visible(timeout=60000)
        shot("02-last-columns.png")
        scroller.evaluate("(node)=>node.scrollLeft=0")
        p.evaluate(
            "()=>{document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'));}"
        )
        expect(viewport.locator('[data-cell-row="0"][data-cell-column="0"]')).to_have_text("주간 A", timeout=30000)
        shot("03-million-rows-dark.png")
        assert not errors, errors
        (args.output / "manifest.json").write_text(
            json.dumps(
                {
                    "rows": count,
                    "columns": 300,
                    "parquet_bytes": path.stat().st_size,
                    "summary_sample_rows": 10000,
                    "fixture": "Actual synthetic Parquet; catalog schema/row metadata seeded directly; upload profiling is not tested.",
                    "pending_summary_check": pending_check,
                    "page_errors": errors,
                    "screenshots": [
                        "01-million-rows-300-columns.png",
                        "02-last-columns.png",
                        "03-million-rows-dark.png",
                    ],
                    "limits": "Local single-user demonstration, not a production latency or 100M-row benchmark.",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        browser.close()
        print(
            "PASS: real 1M x 300 Parquet, 10k sampled header summaries, final columns, rows available while summary responses held."
        )


if __name__ == "__main__":
    main()
