# Email scheduled dashboard reports

English · [한국어](smtp.ko.md)

[Installation guide](../README.md) · [Optional services](../05-options.md)

1. Generate a separate Fernet key and supply `PRISM_SMTP_ENCRYPTION_KEY` to all API and worker processes.
2. In the administrator SMTP and reports settings, save the host, sender, credentials and transport (typically STARTTLS on 587 or TLS on 465).
3. Test the saved connection to check TLS and authentication. This step does not deliver email.
4. Configure SPF, DKIM, DMARC, sender permissions, egress ports and provider quotas.
5. In the user's report schedules, choose the dashboard, test recipient and time zone. Send a test and verify delivery history, the PNG attachment and delivery time.

The standard image includes Chromium and Korean fonts. Source installations need Chromium, fonts, a frontend build and Python dependencies. Example for Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y chromium fonts-noto-core fonts-noto-cjk tzdata
npm --prefix frontend ci
npm --prefix frontend run build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
export PRISM_CHROMIUM_PATH=/usr/bin/chromium
```

Cluster installations schedule and send through the dispatcher and batch workers. Local installations use the app scheduler. Each report captures a saved dashboard using its owner's current access. Upload report images into Prism so rendering does not depend on arbitrary HTML or external URLs.

Keep the encryption key and SMTP password out of logs and Helm values. SMTP TLS verifies the system CA. Plaintext is disabled by default and can be explicitly enabled for testing with `PRISM_SMTP_ALLOW_PLAINTEXT=1`. Supply this variable, `PRISM_CHROMIUM_PATH` and the key through the runtime Secret or deployment environment. They have no dedicated Helm values. A failed delivery may require manual review to avoid duplicate mail. [Report operations](../../operations/retention-reporting.md)
