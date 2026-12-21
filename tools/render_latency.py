"""Measure first chart and complete four-widget render using real browser signals."""

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from chart_analysis_review.runtime import Review, chromium

OBSERVE = """
() => {
  const charts = document.querySelectorAll('[data-widget-id] .chart-canvas[data-chart-ready="true"]');
  if (charts.length && !window.firstReady) window.firstReady = performance.now();
  return charts.length === 4 && [...charts].every(node => node.clientWidth && node.clientHeight);
}
"""


def measure(dist, samples):
    with TemporaryDirectory(prefix="prism-render-") as folder:
        review = Review(0, dist, Path(folder))
        try:
            with (
                review.server() as url,
                review.client(url) as client,
                sync_playwright() as pw,
            ):
                review.profile(client)
                source = "category,a,b,c,d\n" + "".join(
                    f"{i % 10},{i},{i % 23},{i % 53},{i % 79}\n" for i in range(10000)
                )
                dataset = review.upload(client, "timings.csv", source.encode())
                widgets = [
                    {
                        "id": f"chart-{field}",
                        "kind": "chart",
                        "placed": True,
                        "datasetId": dataset,
                        "layout": {
                            "x": i % 2 * 460,
                            "y": i // 2 * 270,
                            "w": 450,
                            "h": 260,
                            "z": i + 1,
                        },
                        "config": {
                            "kind": "bar",
                            "title": field,
                            "x": "category",
                            "y": field,
                            "aggregation": "sum",
                            "color": "#6c5ce7",
                        },
                    }
                    for i, field in enumerate("abcd")
                ]
                client.put(
                    "/api/dashboards/latency",
                    json={"name": "Latency", "widgets": widgets},
                ).raise_for_status()
                browser, page = chromium(pw, review)
                first, all_ready = [], []
                try:
                    for _ in range(samples):
                        page.goto(
                            url + "/?board=latency", wait_until="domcontentloaded"
                        )
                        page.wait_for_function(OBSERVE, timeout=30000)
                        times = page.evaluate("[window.firstReady, performance.now()]")
                        first.append(round(times[0]))
                        all_ready.append(round(times[1]))
                finally:
                    browser.close()
                if review.report["page_errors"]:
                    raise RuntimeError("Browser reported an uncaught error")
        finally:
            import shutil

            shutil.rmtree(review.work)
    index = math.ceil(0.95 * samples) - 1
    return {
        "samples": samples,
        "rows": 10000,
        "widgets": 4,
        "first_chart_ms": first,
        "all_charts_ms": all_ready,
        "first_chart_p95_ms": sorted(first)[index],
        "all_charts_p95_ms": sorted(all_ready)[index],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--max-p95-ms", type=int)
    args = parser.parse_args()
    if args.samples < 1 or (args.max_p95_ms is not None and args.max_p95_ms < 1):
        parser.error("Samples and limits must be positive")
    report = measure(args.dist.resolve(), args.samples)
    print(json.dumps(report, indent=2))
    raise SystemExit(
        int(
            args.max_p95_ms is not None
            and report["all_charts_p95_ms"] > args.max_p95_ms
        )
    )
