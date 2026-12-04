# Scheduled dashboard reports

English · [한국어](report-schedules.ko.md)

Open **Settings → My report schedules**. Select a dashboard you can edit, recipients, a time zone and a delivery frequency. The default is daily. Interval schedules start at five minutes. The service captures the currently saved dashboard as a PNG using the schedule's language and time zone. Check the addresses carefully because recipients can view attachments without signing in.

Saving leaves the current title, recipients and enabled state in the form. Save again to update that schedule. Select **New schedule** to create another. Paused schedules resume automatic delivery only after you enable them. Deleting the schedule being edited resets the form. Leaving with unsaved changes prompts you to continue editing or discard them. If loading fails, select **Retry**.

Administrators configure the server, transport security, credentials and sender in **SMTP and reporting**. Save first, then test the saved connection and authentication. The test does not send email. A saved password is never displayed. Leave it empty to keep the credential for an unchanged endpoint and account. Re-enter it when changing server, port, security mode or account.

To transfer ownership, check the current recipients and the new owner's dashboard edit permission. The transferred schedule defaults to paused. Previously sent mail is not resent. A version or recipient change requires renewed confirmation.

Review delivery history. SMTP acceptance confirms the server accepted the message. In ambiguous cases such as a lost response or partial recipient rejection, automatic retries could duplicate mail and are suppressed. Production delivery requires Chromium for capture, working SMTP settings, a worker and a scheduler.

When transferring a schedule, choose the new owner using the people picker. If a directory is configured, search by name or browse departments. The server checks current workspace membership and dashboard edit access when saving. Mail recipients are maintained separately as email addresses.
