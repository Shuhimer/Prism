def wait_for_report_charts(page, count):
    """Wake offscreen widgets during full-report checks, including after a responsive remount."""
    page.wait_for_function('''count => {
        const report = document.querySelector('#dashboard-export');
        if (!report) return false;
        for (const node of report.querySelectorAll('[data-chart-deferred="true"]')) {
            node.dispatchEvent(new Event('prism-render-chart'));
        }
        return report.querySelectorAll('.chart-canvas').length === count &&
            !report.querySelector('.loading, [aria-busy="true"], .chart-canvas[data-chart-ready="false"]');
    }''', arg=count, timeout=30000)
