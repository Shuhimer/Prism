# Analysis information density at browser zoom

The analysis method picker uses its actual available width to show additional methods. At wide widths the preview grows from eight choices to two rows at the available column count, retaining familiar methods and filling additional slots with specialized methods in catalog order. Search, category filters, selected method visibility, and explicit expansion remain available. Other MethodPicker consumers retain their existing preview behavior.

The analysis grid now fits as many 210px method cards as the workbench permits. At 1400px of workbench width, results with both a plot and a table present those outputs alongside each other. Narrower workbenches retain the vertical reading order. Plot and table DOM order and all table actions remain intact.

## Validation

Used a persistent Chromium profile with `partition.default_zoom_level` set to `log(factor) / log(1.2)`, a 1440px browser window, and the local Vite frontend. This changes browser zoom; it does not apply CSS `zoom` or transform the page. The active dataset was synthetic. Statistical tests and a completed linear regression were measured at each zoom.

| Browser zoom | CSS viewport | Workbench width | Method cards | Method columns | Plot and table | Page overflow |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 100% | 1440px | 1132px | 8 | 4 | Stacked | None |
| 80% | 1800px | 1472px | 12 | 6 | Side by side, 522px each | None |
| 200% | 720px | 482px | 8 | 2 | Stacked | None |

The 80% view exposes 50% more method choices and the result chart and selected table simultaneously. The 200% view preserves the narrow layout. The result view was also inspected visually in a screenshot.

`node --test frontend/tests/ui/methodPresentation.test.mjs frontend/tests/ui/analysisInputWorkbench.test.mjs` passes. Added preview behavior coverage verifies additional choices, catalog order, familiar and selected method retention, full catalog availability, and search behavior. `npm run build` passes (existing chunk-size advisory).
