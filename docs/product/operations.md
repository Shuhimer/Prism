# Jobs and operational status

English · [한국어](operations.ko.md)

In **Data preparation → Recent server jobs**, check status and creation time. Open the job and its results to inspect inputs and outputs. Active jobs refresh automatically. After a temporary status lookup failure, **Retry** resumes polling the original job. Cancellation is available only for supported jobs. Some running local operations run to completion.

Under **Settings → Operational status**, active workspace members can inspect queued, running and failed jobs, wait time, pending deliveries and expired-response alerts in the current workspace. Workspace administrators also see detailed capacity and operational information. A minimal installation reports the local process's reservation capacity. Refresh to fetch current values.

Administrators can inspect **Settings → User activity**, filter by account ID, page through records and refresh. An API success records acceptance of the request. Check the job to confirm asynchronous completion. Request bodies, SQL, code and tokens are excluded from the log. Configure deletion under **Log retention policy**.
