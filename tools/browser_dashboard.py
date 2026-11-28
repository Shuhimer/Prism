def wait_for_report_charts(page, count):
    """Wake offscreen widgets during full-report checks, including after a responsive remount."""
    page.evaluate("delete window.prismReportReadySince")
    page.wait_for_function('''count => {
        const report = document.querySelector('#dashboard-export');
        if (!report) return false;
        for (const node of report.querySelectorAll('[data-chart-deferred="true"]')) {
            node.dispatchEvent(new Event('prism-render-chart'));
        }
        const ready = report.querySelectorAll('.chart-canvas').length === count &&
            !report.querySelector('.loading, [aria-busy="true"], .chart-canvas[data-chart-ready="false"]');
        // On a resize React may replace the canvas with the reading view after
        // the old canvas briefly reports its previous ready state.
        if (!ready) { delete window.prismReportReadySince; return false; }
        window.prismReportReadySince ??= performance.now();
        return performance.now() - window.prismReportReadySince >= 225;
    }''', arg=count, polling=75, timeout=30000)
