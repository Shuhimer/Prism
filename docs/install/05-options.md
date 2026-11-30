# Enable optional features

English · [한국어](05-options.ko.md)

[Installation guide](README.md) · [Full-service deployment](08-full-service.md)

Enable the integrations you need. On Kubernetes, store secrets in `runtime.existingSecret` so API, workers and dispatcher use identical values. Restart processes after secret changes.

## Models, preparation and reports

| Feature | Prerequisites | Guide |
| --- | --- | --- |
| External sources | Read account, drivers and shared `PRISM_CONNECTOR_ENCRYPTION_KEY` | [Connectors](04-connectors.md) |
| Personal or shared AI models | OpenAI-compatible API and `PRISM_AI_ENCRYPTION_KEY` for stored tokens | [AI providers](reference/ai-provider.md) |
| User-written Python | Separate executor image. Team deployments need RWX PVC and a CNI enforcing NetworkPolicy. | [Python executor](reference/python-executor.md) |
| Scheduled emails | SMTP server, sender account, Chromium, fonts and `PRISM_SMTP_ENCRYPTION_KEY` | [Scheduled email](reference/smtp.md) |

File upload, visualization, statistical analysis and GUI preparation work in the base install. Scheduled SQL refresh uses the local scheduler or the cluster dispatcher and batch workers.

<a id="내부망-ai-모델-주소가-거부될-때"></a>
<a id="모델-목록-조회-후-등록이-실패할-때"></a>

For AI errors, distinguish connection failures from token-storage failures. [Allow internal model endpoints](reference/ai-provider.md#allow-an-internal-endpoint) · [Registration fails after listing models](reference/ai-provider.md#discovery-succeeds-but-registration-fails)

## Direct upload, language and time zone

Enable direct S3 uploads with `runtime.directUploadEnabled: true`. Use a browser-reachable `runtime.s3PublicEndpoint`, a private bucket, PUT CORS for the exact service origin and working presigned URLs. An internal endpoint alone cannot serve browser uploads. The default upload limit is 5 GiB. Tune API, proxy and storage timeouts and limits together.

Defaults are `runtime.defaultLanguage: system` and `runtime.defaultTimezone: system`. Administrators can set service defaults and users can override them. Examples of explicit defaults are `ko` and `Asia/Seoul`. The UI's system setting uses the client's settings. Kubernetes CronJob scheduling and user report time zones are independent. Missing translations fall back to English. [Language settings](../product/localization.md)

## Autoscaling

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 \
  -n kube-system --wait
helm upgrade --install keda kedacore/keda --version 2.21.0 \
  -n keda --create-namespace --wait
```

Reuse managed Metrics Server installations and configure kubelet certificate trust. Verify with `kubectl top nodes`, then redeploy with `api.hpa.enabled: true` and `keda.enabled: true`. Check that KEDA can access RabbitMQ and its credentials. Set worker maxima, database connection budgets and node autoscaler capacity separately. HPA and KEDA scale workloads within available node capacity.

## Individual scatter point limit

`PRISM_CHART_MAX_FULL_POINTS` limits individual scatter/bubble points in transit, default 200000. In Helm, set `runtime.chartMaxFullPoints`. Full mode reports an error on overflow. Size the limit against browser, API and result-storage memory. A 2D density chart can aggregate the full distribution for large datasets.
