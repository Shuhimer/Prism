# Delete and recover assets

**English** · [한국어](recover-assets.ko.md)

Deleting a source dataset affects results that depend on it. If you only want to remove one chart from a report, select its widget in Dashboard builder and move it to the **unplaced** list. You can put it back later.

## Delete a source dataset

1. In **Data → Data management**, select the source and choose the delete action. This requires deletion permission.
2. Review the direct and indirect descendant datasets, dashboards, trained models, and saved metrics listed in the confirmation. Metrics that use this source are unavailable until the source is restored.
3. If an acknowledgment is required, review the datasets that will be removed and the widgets that will be taken off dashboards, then check the box. If a running job or insufficient dashboard edit permission blocks deletion, resolve it and recheck the deletion status.
4. Choose **Move to trash**. Related trained models are permanently deleted. Retrain them after restoring the data if needed.

## Recover from trash

Administrators can find retained assets in **Settings → Asset retention and recovery → Trash**. If a source and its descendants were deleted together, restore each required dataset individually, starting with the source. Recreate and place any removed dashboard widgets from the recovered datasets.

To delete only a dashboard, choose **Delete dashboard** from its actions menu. Its datasets remain available. The workspace retention policy controls available restore points and the number of revisions kept.

## Troubleshoot missing assets

| Symptom | What to check |
| --- | --- |
| Dataset list looks empty | Check the workspace, source/derived filter, and search text. Reset the filters. Use the handle at the left edge to reopen a hidden library. |
| A preparation output has not appeared | Open **Recent server tasks** for the status and output name. After a successful build, refresh the list and look for a derived dataset. |
| SQL refresh is blocked | Check the last successful refresh and schema change in Data management. Restore the expected source schema and retry, or register the revised SQL as a new dataset. |
| A chart was sent but is missing from the report | Open the destination dashboard, find the widget in the unplaced list, and place it. |
| A dashboard save conflicts with someone else’s edits | Use the action to keep your draft and load the server copy. Reapply the changes you want to retain. |

[SQL refresh and recovery](../sql-refresh.md) · [Permissions](../accounts.md) · [User guide](../user-guide.md)
