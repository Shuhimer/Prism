# Accounts, roles and personal settings

**English** · [한국어](accounts.ko.md)

Open **Settings → My profile** to check your display name, account ID, current workspace, role and sign-in method. On a local single-user installation, every connection uses the administrator ID `local`. Adding workspaces or changing your name still uses the same account. Install the team service for separate identities. [Installation requirements](../install/00-requirements.md)

With external authentication, the identity provider handles sign-in and workspace membership. Each workspace administrator manages roles and suspensions within that workspace. Open settings from the workspace header or the profile in the left navigation. Closing settings takes you back to your previous task.

## Personal preferences

**My profile** and **Display and analysis settings** let you change your name, theme, IANA time zone, start screen and automatic AI recommendations after upload. The sun, moon and monitor in the header select light, dark and system mode. System mode follows operating-system changes. The start-screen preference applies when entering the workspace without an explicit destination. Dashboard links open their requested dashboard.

`GET/PATCH /api/me` reads and saves preferences under the workspace and authenticated subject. Local installations use SQLite and clusters use PostgreSQL. A stale revision returns HTTP 409 so that another session's change survives. Look for the unsaved indicator and save confirmation.

## Who can do what?

| Task | Required access |
| --- | --- |
| View and analyze data, change personal preferences | Active member with access to the connection and asset |
| Manage accounts, language/time-zone defaults, retention, SMTP and AI policies, inspect environment report | Workspace administrator |
| Register DB credentials and permitted tables | Workspace administrator. Stored secrets cannot be retrieved. |
| Install JDBC drivers, supply encryption keys, Python runner images, deployment secrets and capacity | Deployment operator |
| Refresh or reschedule SQL datasets | Owner, active workspace administrator, existing delegate in `PRISM_MANAGED_SOURCE_ADMINS`, or bootstrap administrator. Table and connection restrictions apply. |
| Refresh or reschedule a preparation dataset | Owner or active workspace administrator with access to every input |
| Release a stuck SQL run reservation | Existing owner/delegate/bootstrap policy applies independently of workspace administration |
| Read operations status | Active cluster members see their workspace queue and longest wait. Workspace administrators also see capacity. Deployment operators use the service metrics CLI. |
| Manage AI models | Users manage their own if workspace policy allows it. Administrators and designated active `PRISM_AI_ADMIN_SUBJECTS` delegates manage shared models. Only workspace administrators change the access policy. |
| Edit, share, remove or restore dashboards | Dashboard owner/editor/viewer ACLs govern access, including administrator access |
| Schedule reports | Dashboard editors choose recipients. An administrator can transfer a schedule after checking recipients and the new owner's edit access. |

## Account administration

Use `/api/admin/accounts` to search accounts or preregister an external subject. A user with valid workspace authentication is registered as a member on first access. Preregistration creates a Prism record. The identity provider handles invitations, passwords, email, MFA and session policy. At `/api/admin/accounts/{subject}`, admins change roles or suspend/reactivate access with a revision check. Self-administration, bootstrap accounts and the last active administrator have additional protections. Suspension blocks subsequent requests, executions and result publication. Already running reads or computation may take time to finish.

`/api/admin/audit` records registration, role, status and profile changes without raw profile values or secrets. `/api/admin/configuration` shows connector names/types, permitted-table counts and whether isolated Python and AI encryption are configured. DSNs, passwords and encryption keys remain private.

## Bootstrap a team administrator

Apply the database migrations, including `accounts-v1`, `activity-v1`, `assets-v1` and `report-delivery-v1`, before updating the API and workers. Readiness checks these migrations. Explicitly designate bootstrap administrators in Helm:

```yaml
runtime:
  workspaceAdmins:
    analytics-team:
      - external-auth-subject-id
```

Equivalent environment setting:

```text
PRISM_WORKSPACE_ADMINS={"analytics-team":["external-auth-subject-id"]}
```

Match the validated JWT workspace and `sub`. The first visitor receives no implicit admin privileges. To demote or suspend a bootstrap administrator, first remove the subject from the deployment list and then use another administrator account. Local mode supports one administrator.

Run `scripts/settings-qa.py` only against an isolated test URL because it changes test-account names and settings. [Development tests](../development/README.md) · [Retention and reporting](../operations/retention-reporting.md)
