# Installation requirements

English · [한국어](00-requirements.ko.md)

[Installation guide](README.md) · [Local installation](01-local.md) · [Team installation](02-cluster.md)

## Requirements by deployment mode

| Item | Local source/development | Single Docker container | Kubernetes |
| --- | --- | --- | --- |
| Installer host | Bash, GNU Make, Python, Node.js and npm as below | Bash, Docker CLI and running engine | Bash, Python 3, Helm 3, kubectl and cluster access |
| Operating system | Linux recommended or WSL2 on Windows | Docker with Linux containers | Linux nodes matching image architecture |
| Python | Installer requires Python 3.12 | Included in image | Included in image |
| Node.js / npm | Node.js 26 LTS recommended (tested in CI), installer accepts 22 or later, `npm ci` | Included in build stage | No runtime requirement |
| Source or image | Git clone or extracted GitHub ZIP | Source or ZIP containing Dockerfile | Images from build machine or deployment registry |
| Docker / BuildKit | Required for arbitrary Python execution | Required with Dockerfile frontend 1.7 secret mounts | Build host/CI needs it. Nodes may use containerd or another compatible runtime. |
| Kubernetes / kubectl / Helm | None | None | Supported Kubernetes release, compatible kubectl and Helm 3. CI uses Helm 3.17.3. |
| Metadata | Automatically created SQLite | SQLite on persistent volume | PostgreSQL with schema creation and upgrade privileges |
| Job queue | In-process executor | Same as local | RabbitMQ, dispatcher and two Celery worker classes |
| Sources and results | Local disk | Persistent volume | S3-compatible bucket with read/write access |
| Authentication | One local user | One local user | OIDC/JWT issuer, authentication proxy and workspace claim |
| Domain | localhost | localhost | DNS, HTTPS certificate and Ingress controller |

<a id="다중-사용자-설치-여부"></a>

### Multi-user support

| Deployment | Users | Identity and isolation | Account provisioning |
| --- | --- | --- | --- |
| Source, built client or single Docker container in `local` mode | One | Every request uses the same `local` administrator. Workspaces have separate SQLite databases and files. | Use loopback on a personal computer. Additional sign-in accounts are unavailable. |
| Base or full Helm deployment in `cluster` mode | Multiple | A validated JWT's `sub` identifies each person. Workspaces isolate data. Workspace datasets are shared by default, while dashboards have their own permissions. | Prepare an IdP, browser authentication proxy, team memberships and bootstrap administrator IDs per workspace. PostgreSQL, RabbitMQ and S3 are required even in the base configuration. |

Opening one local installation in two browsers shares its server-side profile, data, administration and audit identity. Choose cluster mode for individual permissions and audit history. External databases, AI, SMTP and arbitrary Python can be added to either mode.

The chart uses `apps/v1`, `batch/v1`, `autoscaling/v2`, `policy/v1` and `networking.k8s.io/v1`. Use a supported Kubernetes release. Install Metrics Server for HPA or the KEDA CRDs/controller for KEDA. Provision PostgreSQL, RabbitMQ, S3, IdP, Ingress controller and CSI separately.

For a single container, use the [local Docker launcher](01-local.md). For multiple users, use [Kubernetes](02-cluster.md). The repository has no runtime Compose configuration under `deploy/local/`. `make cluster-up` provisions disposable development infrastructure.

## Packages and system libraries

Use `backend/requirements-runtime.lock` for runtime dependencies, `backend/requirements-dev.lock` for development and tests, and `frontend/package-lock.json` for the web client. Installing only the top-level libraries can leave connector, report and preparation dependencies missing.

| Feature | Requirements | Standard app image |
| --- | --- | --- |
| Files, statistics, ML and GUI preparation | Polars, Arrow, DuckDB, pandas, scipy, scikit-learn and related packages | Included |
| Additional analyses | statsmodels, `arch`, Prophet/CmdStanPy, XGBoost CPU, LightGBM, CatBoost and UMAP | CPU runtime installed from lock |
| SQL, cloud and SSH connectors | Database/cloud drivers from lock | Included. Supply destinations and permissions. |
| SQL Server | unixODBC and FreeTDS ODBC (`tdsodbc`) | Included. URIs requiring Microsoft's driver need a custom image. |
| Oracle | python-oracledb thin mode | Included. Thick-mode Instant Client requires separate installation. |
| Custom JDBC | JRE, JPype and administrator-approved JAR | JRE/JPype included. Deploy and register vendor JARs separately. |
| Scheduled reports | Chromium, Korean/multilingual fonts and SMTP | Chromium/Noto fonts included. Supply SMTP. |
| Arbitrary Python | Separate pandas/Polars executor image | **Build separately.** |
| AI agent | OpenAI-compatible model endpoint | Supply a provider. Using a remote endpoint requires no application GPU. |

For source deployments install system libraries with your Linux package manager. The [Dockerfile](../../Dockerfile) lists exact image packages. Locked dependencies include `statsmodels`, `arch==8.0.0`, `prophet==1.2.2`, `cmdstanpy==1.3.2`, `holidays==0.108`, `importlib-resources==7.1.0` and `stanio==0.5.1`. NumPy is pinned to `2.3.5` for arch compatibility. The image includes `libgomp1` for Prophet. CatBoost, UMAP/Numba/JIT and CmdStan dependencies can increase size and initial compilation or fit time. Analyses run on CPU without an external prediction service. The source archive downloads Python libraries during installation. The runtime image contains application code, built client and locales. Run operational tools from an administrative source checkout.

## Resource estimates

Use these figures as starting points for installation and validation. Memory and disk depend on more than row count.

| Purpose | Starting point or sizing rule |
| --- | --- |
| Local checks | 4 CPUs, 8–16 GiB RAM and at least 20 GiB free SSD |
| Image builds | Start with 4 CPUs and at least 8 GiB RAM. Allow disk for downloads, multi-stage layers and build cache. |
| Default Helm application Pods | Two API, two interactive workers, two batch workers and two dispatchers. Approximate total requests 4.7 CPUs and 9.25 GiB RAM. |
| External platform | Budget PostgreSQL, RabbitMQ, S3, IdP and Ingress separately. |
| One Python Job | Executor and exporter request 300m CPU and 288 MiB total. Limits are 3 CPUs and 2 GiB + 128 MiB. |
| Data storage | Include sources, derivatives, previous versions, models, reports, backups and incomplete uploads. |
| Temporary storage | Upload conversion, DuckDB spill, exports, Python input copies and result handoff. |

See [cluster capacity](reference/cluster-capacity.md) for rolling updates, HPA/KEDA and dynamic Jobs. A dedicated RWX PVC is needed only for Python. Multi-output preparation creates jobs per output and may duplicate processing or temporary space for shared inputs.

Parquet queries use S3 **range reads**. Queries can fetch only required bytes. Upload conversion, certain connectors, exports and spill still need full-file scratch space. The range cache defaults to 64 MiB per process, separate from decoding and computation. Extra Pods increase job concurrency. Each individual job runs within one Pod.

The 100-million-row test used highly compressible synthetic data with four columns. Measure your own wider workload. [Test conditions and results](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/scale.md)

## Network and credentials

| Source → destination | Typical port | Requirements |
| --- | --- | --- |
| Browser → Ingress/authentication proxy | HTTPS 443 | DNS, certificate and login redirect URI |
| Application/proxy → IdP/JWKS | HTTPS 443 | Issuer, audience, JWKS and subject/workspace claims |
| API/worker/dispatcher/migrations → PostgreSQL | Usually 5432 | DB/schema permissions, production `sslmode=verify-full` and trusted CA |
| API/worker/dispatcher → RabbitMQ | Production AMQPS 5671 | Vhost, user, queue permissions and CA validation |
| Application components → S3 | Typically HTTPS 443, provider-specific for private services | Bucket and object/version permissions, Range and conditional GET |
| Browser → S3 | Presigned download/direct upload endpoint | Browser-reachable public endpoint and CORS for direct upload |
| Workers → source databases, SSH, HTTP storage | Destination-specific | Read account, URI, firewall and trusted CA |
| Application/worker → AI | Model endpoint port | HTTP/HTTPS URI, optional token and allowlist for private hosts |
| Report worker → SMTP | Usually 587/465 | TLS mode, sender, account and recipient policy |
| Batch worker → Kubernetes API | Cluster endpoint | Python Job create/get/delete RBAC |

Put passwords, tokens and encryption keys in the runtime Secret. Configure user-facing data-source URIs, models and SMTP through administration settings. See [Full installation](08-full-service.md) for key roles. Provision source servers and vendor JDBC JARs separately.

## Values to collect before installation

- Target domain, namespace, image registry/tag and pull permission.
- PostgreSQL URL, RabbitMQ URL, S3 bucket/endpoint/region and credentials or workload identity.
- IdP issuer, audience, JWKS, user subjects, permitted workspaces and bootstrap administrator subject.
- A stable model-signing key, AI/connector/SMTP encryption keys and separate recovery storage.
- For arbitrary Python, a dedicated RWX StorageClass/PVC, executor image and CNI that enforces NetworkPolicy.

Minimal local mode can run without external infrastructure or the complete key set. [Minimal local installation](01-local.md) · [Full team deployment](08-full-service.md)
