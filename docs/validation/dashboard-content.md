# Dashboard content-first review

2026-11-04. Local Chromium, 2,400 synthetic rows, eight charts and one virtual table.

1. Editing: repeated provenance, title, selector and row-count captions crowded each chart. Chart titles default on (explicit hiding is retained); other widget titles default off; select a widget's move bar and enable **Show widget title** in the geometry panel. The setting persists and passes through shared-board sanitization. Editing move bars remain available.
2. Reporting: charts retain axes, legends and linked selection. Routine captions and renderer controls are absent. Tools appear on hover/focus, or always on touch devices. Active filters, errors, partial/sample results and fixed-analysis status remain visible. Titles authored inside Markdown are content and remain visible.
3. Table: default view contains the virtual grid with header filtering/sorting. Row navigation opens on demand. Linked cell selection and active filter indication remain available.

Validation: frontend build and 22 test files; dashboard backend tests including title persistence validation and shared serialization; `tools/dashboard_content_browser.py` verifies chart title defaults and explicit hiding, opt-in/save/reload, report rendering, selection, table filtering and linked selection. Run after `tools/dashboard_toolbar_browser.py --url URL` against a disposable local instance.

Screenshot review covers light and dark desktop reports. It is not a full accessibility or mobile touch audit. Existing bundler size warning remains.

[Light report](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/guide/33-dashboard-content-light.png)
