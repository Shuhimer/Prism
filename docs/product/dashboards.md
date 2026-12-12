# Build and share an interactive dashboard

**English** · [한국어](dashboards.ko.md)

[User guide](user-guide.md) · [Chart Builder](charts.md) · [Dataset relationships](dataset-relationships.md)

![Dashboard report with interactive charts and tables](../images/en-guide/dashboard-report.webp)

## Place objects

From Chart Builder or an analysis result choose **Send to dashboard**. In Dashboard Builder, **Add dashboard object** also creates a table, text, Markdown or image. New objects appear on the unplaced shelf. Search or filter by type and placement status, then choose **Place** or drag onto the canvas. The chart thumbnails identify types without querying source data. For a blank dashboard, **Create chart** opens the builder and lets you send your finished chart back.

When two or more eligible unplaced widgets match the shelf filter, **Auto-place N widgets** arranges them in arrival order, up to two per row. A new table spans its row. Existing widgets stay where they are. Undo auto-placement to return the group to the shelf. Place backgrounds individually. Set an image file or HTTPS URL before placing an image or background.

## Position, size and edit

Drag the move handle or lower-right resize handle. Nearby edges snap. Escape cancels an active drag. With keyboard focus on a widget or resize handle, arrows move/resize by 10 px and Shift+arrows by 1 px. For precise placement use the position/size fields. Layer controls and the context menu bring objects to the front or send them back.

**Align with another widget** matches an edge, width or height to a chosen reference. **Swap positions** exchanges their X and Y coordinates, preserving sizes and layer order. Chart titles default on; other widget titles default off. Select a widget to change title visibility.

Use the pencil to edit a chart alongside its preview. A presentation-only change reuses data and retains linked selections. Changing axes or aggregation computes a new result. Save once the new mapping is valid and the preview is ready. The metric information icon on a saved metric shows the pinned source version and expression.

## Filter across widgets

Click a native chart mark or table cell, or brush a supported chart range. Filter chips identify each condition. Remove one chip, pause/resume a chart's filter group, or reset all selections. **Undo linked filter change** and **Redo linked filter change** steps through up to 20 changes. Making a new selection after undo starts a new history. Changes to source versions or widget data bindings invalidate old selection history.

**Filter targets** identifies charts and tables reached through the same dataset or a saved directed relationship. The selecting chart receives conditions from other widgets. To keep a baseline fixed, switch off **Receive dashboard filters** for that widget. Its selections can still filter the rest. Saved widget filters and incoming selections combine. If a chart fixed to East receives West and becomes empty, clear the incoming selection from the empty chart. Other widgets receiving that same selection update as well. Unrelated and saved conditions remain intact.

Sampled-point badges show drawn points when a scatter/bubble exceeds the display budget. Counts can differ across axes because only valid pairs are plotted. Saved statistical widgets retain their run. Regenerating an AI insight uses the current filters, including mapped conditions. A stale explanation is marked and a shared explanation retains its generation-time data.

## Present, save and share

**View report** offers a fitted canvas and a single-column **Reading view**. In a narrow report area, reading view opens automatically and orders widgets by top position, then left position. It includes text, Markdown, and images but omits background layers. Switch to **Canvas** for overlapping designs. Changing views preserves the saved layout and filters. Escape or the return button (**← Back to …**) returns to the previous screen and restores the editor viewport.

In report canvas view, **Fit to width** fits the dashboard horizontally; **Fit to one screen** scales all placed widgets into the available area. The editor calls the latter action **Fit all widgets**. Automatic fitting adjusts when the available area changes. In a narrow toolbar, choose these options from **Canvas fit**; **Manual zoom** preserves a manually adjusted view. Nearby charts and tables load first, then additional widgets as they approach the viewport.

Check source/registration time and last successful refresh under the report title. Unknown source time and failed or delayed refreshes have explicit states. Commit a name with Enter or blur; Escape restores the saved name. Other edits autosave. On a revision conflict the draft is retained. **Load server copy (keep draft)** creates a separate recovery draft you can reopen.

In cluster mode the owner manages internal permissions, external invitations and revocation. Shared users see saved widgets and permitted queries. **Dashboard actions → Delete dashboard → Move to trash** removes the dashboard and leaves source datasets intact.

## Export

From the download menu choose dashboard PNG, configuration JSON or print/PDF. PNG and printing wait for every widget, including offscreen charts, tables and images. Resolve loading errors first. Changing filters, view or configuration during export requires another attempt. PNG shows active filter indicators, omits empty controls and captures the virtual table's current viewport.

For the full dataset choose the source-data export and confirm its name. A single Excel sheet supports 1,048,575 data rows plus a header, 16,384 columns and 32,767 characters per cell. Unsupported control characters or oversize cells fail explicitly. Large integers, Decimal values, timestamps with zones and sub-millisecond timestamps may use strings for precision. Use CSV or Parquet for larger output.

A dashboard stores up to 100 objects including unplaced ones and 4 MiB of UTF-8 widget settings/content. Split PNG layouts over 8,192 px. [Schedule a report](report-schedules.md)

For internal sharing, search by name or stable account ID. With an organization directory connected, you can browse departments. Confirm the account ID before inviting someone with a common name. A known ID also works before first sign-in. Guest invitations use the destination workspace and account ID. [Directory setup](../install/reference/enterprise-directory.md)
