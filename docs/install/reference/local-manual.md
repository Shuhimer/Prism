# Local development and manual Docker startup

English · [한국어](local-manual.ko.md)

[Installation guide](../README.md) · [Local installation](../01-local.md)

Run Vite and the API separately to see source changes immediately. Use the Docker commands below to control mounts or log collection yourself.

## Development with live reload

The minimal install runs in unauthenticated single-user local mode using SQLite and local files. Additional workspaces share the same identity. Use a [cluster installation](../02-cluster.md) for multiple users with sign-in.

| Method | Host prerequisites | Additional features to provision |
| --- | --- | --- |
| Source development | Git, GNU Make, Python **3.12** with venv/pip, Node.js **22**, npm and Bash | Chromium/fonts, native drivers for selected databases and Java |
| Docker image | Git, Docker Engine/CLI or Docker Desktop for Linux containers, BuildKit | Separate executor for arbitrary Python, external connections, AI and SMTP settings |

The Python lock targets Python 3.12 on Linux. Match Node.js 22 in `.nvmrc`. Use WSL2 on Windows. Obtain read access for a restricted Git clone. Downloads require access to Git, PyPI and npm registries.

```bash
git clone https://github.com/Shuhimer/prism.git
cd prism
make setup PYTHON=python3.12
.venv/bin/python -m pip check
make api
```

In a second terminal:

```bash
cd prism
make web
```

Open `http://localhost:5173`. Vite forwards `/api` to the API at `127.0.0.1:8000`. For the development proxy use the dev server rather than `npm run preview`. Check the API:

```bash
curl --fail http://127.0.0.1:8000/api/health
```

Data defaults to `backend/.local/`. Set `DATA_VIZ_DATA_DIR` before starting the API to change it. Export variables or pass uvicorn's `--env-file` explicitly. Keep unauthenticated local mode private and use [cluster mode](../02-cluster.md) for an externally served deployment.

### Serve the built frontend from the API

Stop `make api` before running the following. Set `PRISM_STATIC_DIR` to the built directory. `make setup` installs Python runtime/dev locks and runs `npm ci`. Keep the locked versions.

```bash
make build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

When copying to another server, transfer all of `frontend/dist`. Include the generated `.gz` files alongside JS and CSS in `assets` so Prism can serve precompressed files to browsers supporting gzip.

Source-mode report capture needs the built frontend, Chromium and Noto fonts. Debian-family packages may be named `chromium`, `fonts-noto-core` and `fonts-noto-cjk`. Set `PRISM_CHROMIUM_PATH` if Chromium is outside `/usr/bin/chromium`. JDBC needs a JRE and vendor JAR. ODBC needs unixODBC and the driver's native libraries. [Connectors](../04-connectors.md) · [Optional features](../05-options.md)

## Run one Docker container

Install Docker Engine/CLI or Docker Desktop and run from repository root. Docker builds the Node 22 web stage and Python 3.12 locked runtime without local Node/Python installations. The first build needs access to Docker Hub, Debian repositories, PyPI and npm, and room for images and cache. The runtime includes Chromium, Noto fonts, JRE, unixODBC and FreeTDS. Supply other vendor JDBC/ODBC drivers separately. [Capacity planning](cluster-capacity.md#capacity-planning)

For CAs, proxies, architectures, publishing and updates, see [Build and publish images](../07-images.md). Start the local image with these commands:

```bash
docker build -t prism:local .
docker volume create prism-local
docker run -d --name prism-local \
  --read-only \
  --publish 127.0.0.1:8000:8000 \
  --env DATA_VIZ_MODE=local \
  --mount type=volume,source=prism-local,target=/scratch \
  prism:local
curl --fail --retry 30 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/api/health
```

Open `http://localhost:8000` for both frontend and API. Mount the entire writable `/scratch`. The image runs as **10001:10001**, with `HOME=/scratch`, `TMPDIR=/scratch/tmp` and data under `/scratch/data`. A fresh named volume copies initial contents and permissions. For an existing volume or bind mount, check write permissions and the `tmp` directory. Only for a new, empty bind mount, prepare a dedicated host directory as follows, then change `--mount` to `type=bind,source=/absolute/path/prism-local,target=/scratch`.

```bash
sudo install -d -o 10001 -g 10001 -m 0700 /absolute/path/prism-local
sudo install -d -o 10001 -g 10001 -m 0700 /absolute/path/prism-local/tmp
```

Replace `/absolute/path/prism-local` with an application-specific path. Do not recursively change ownership of existing user data. Removing the container and removing its volume are separate operations.

```bash
docker logs --tail 100 prism-local
docker stop prism-local
docker start prism-local
```

To update, stop the container, back up the entire volume and replace only the container using the new image. `docker volume rm prism-local` deletes data. Stop the app during backup to preserve consistency across SQLite and files.

## Test the cluster path locally

From a full Git checkout, the development integration tools start PostgreSQL, RabbitMQ and S3 in Docker. **The teardown command removes these disposable containers and volumes.**

```bash
make cluster-up
make cluster-test
# Optionally run the image smoke test while dependencies are up.
# .venv/bin/python tools/image_smoke.py --image prism:local
make cluster-down
```

Run `make setup` first. The tools use `/var/run/docker.sock` and pull PostgreSQL 17, RabbitMQ 4.1 and SeaweedFS 3.85. Free host ports 15432, 15672, 15673, 19000 and test API ports 18080/18081. Opt-in browser, backup and isolated Python tests require additional setup beyond `make cluster-test`. [Development guide](../../development/README.md)

Keep generated test credentials in `.cluster-local/` outside Git. These tools do not provision browser OIDC. [Cluster architecture and test conditions](../../architecture/cluster.md)
