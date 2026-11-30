# Home and workspaces

English · [한국어](workspaces.ko.md)

The root URL `/` opens the workspace directory. Choose a workspace on the left to see its dashboards on the right. A highlight and check mark identify the selected workspace. Search by name. From the search field press ↓, move with ↑ or ↓, then press Enter to select.

1. Choose the workspace and search its dashboards.
2. **Open workspace** opens the editing environment at the page selected in your preferences.
3. Choose a dashboard directly to open report view. You can filter linked charts and tables, zoom and fit to width. Editing and autosave are disabled in this view.
4. The workspace name at the top of an editing screen takes you back to Home. Your current workspace remains selected.

The directory lists placed object titles and widget counts. On a wide viewport or at lower zoom it uses multiple columns. Actual chart values load when you open a dashboard. Direct dashboard links retain the workspace context.

## Installation modes

| Deployment | Membership | Storage |
| --- | --- | --- |
| Local | Create workspaces on Home, up to 100 including `local` | Separate SQLite, Parquet and model files per workspace |
| Cluster | Select a membership from signed `workspace` / `workspaces` claims | Workspace isolation in PostgreSQL and S3 |

Local mode serves one operating user. Separating workspaces does not authenticate users. In a cluster the identity provider manages workspace creation and membership. Active status, workspace administrator roles and dashboard ACLs still apply.

The URL and each request identify the workspace, so switching in one tab does not switch another. The server validates membership. Save or export drafts before switching. The browser asks before leaving an unfinished dashboard save. Unsent charts and preparation drafts may be lost.

To grant view-only access in a team deployment, the dashboard owner must set the sharing permission to **View only**. Opening report view just selects a presentation mode. An open report rechecks board and data access every 30 seconds. Local users can export a PNG to share. [User guide](user-guide.md)

Existing `?board=...` and `?shared=...` links continue to work. New editing links use `?view=work&workspace=...`. Report links use `?view=report&workspace=...&board=...`.
