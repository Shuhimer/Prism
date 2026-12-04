"""Prepare Helm overrides and runtime Secret input for install-cluster.sh."""
import base64
import json
import os
import re
import sys
from urllib.parse import parse_qs, unquote, urlsplit


RUNTIME_VALUES = {
    "PRISM_RUNTIME_SECRET": "existingSecret",
    "PRISM_DIRECTORY_PROVIDER": "directoryProvider",
    "PRISM_DIRECTORY_URL": "directoryUrl",
    "PRISM_DIRECTORY_TIMEOUT_SECONDS": "directoryTimeoutSeconds",
    "PRISM_PUBLIC_ORIGIN": "publicOrigin",
    "PRISM_JWT_ISSUER": "jwtIssuer",
    "PRISM_JWT_AUDIENCE": "jwtAudience",
    "PRISM_JWKS_URL": "jwksUrl",
    "PRISM_JWT_WORKSPACE_CLAIM": "workspaceClaim",
    "PRISM_JWT_WORKSPACES_CLAIM": "workspacesClaim",
    "PRISM_S3_BUCKET": "s3Bucket",
    "PRISM_S3_ENDPOINT": "s3Endpoint",
    "PRISM_S3_PUBLIC_ENDPOINT": "s3PublicEndpoint",
    "PRISM_S3_ADDRESSING_STYLE": "s3AddressingStyle",
    "AWS_DEFAULT_REGION": "awsRegion",
}
REQUIRED_SECRETS = ("PRISM_DATABASE_URL", "PRISM_BROKER_URL", "PRISM_MODEL_SIGNING_KEY")
OPTIONAL_SECRETS = (
    "PRISM_CONNECTOR_ENCRYPTION_KEY", "PRISM_AI_ENCRYPTION_KEY", "PRISM_SMTP_ENCRYPTION_KEY",
    "PRISM_DIRECTORY_TOKEN", "PRISM_AI_API_KEY", "PRISM_AI_ADMIN_SUBJECTS", "PRISM_MANAGED_SOURCE_ADMINS",
)
S3_CREDENTIALS = {
    "PRISM_S3_ACCESS_KEY_ID": "AWS_ACCESS_KEY_ID",
    "PRISM_S3_SECRET_ACCESS_KEY": "AWS_SECRET_ACCESS_KEY",
    "PRISM_S3_SESSION_TOKEN": "AWS_SESSION_TOKEN",
}


def supplied():
    values = {key: os.environ[key] for key in (*REQUIRED_SECRETS, *OPTIONAL_SECRETS) if os.environ.get(key)}
    for env, key in S3_CREDENTIALS.items():
        if os.environ.get(env):
            values[key] = os.environ[env]
    return values


def connection_url(value, database):
    try:
        url = urlsplit(value)
        if url.scheme not in (("postgres", "postgresql") if database else ("amqp", "amqps")) or not value.startswith(url.scheme + "://"):
            return False
        for component in (url.username, url.password):
            if component and (unquote(component) in ("URL_ENCODED_PASSWORD", "ENCODED_PASSWORD") or unquote(component).startswith("REPLACE_WITH_")):
                return False
        if database and not url.netloc:
            # libpq also accepts a Unix-socket database path or query-supplied host/service.
            query = parse_qs(url.query)
            return bool(url.path.strip("/") or any(query.get(k) for k in ("host", "hostaddr", "service")))
        if not url.hostname:
            return False
        # libpq allows a comma-separated host:port list. urlsplit.port only
        # understands a single port, and raises for malformed numbers/ranges.
        if not database or "," not in url.netloc.rsplit("@", 1)[-1]:
            if url.port == 0:
                return False
        return True
    except ValueError:
        return False


def checked_secret(values):
    for key in REQUIRED_SECRETS:
        if not values.get(key):
            sys.exit(f"Missing runtime Secret key: {key}")
    for key in ("PRISM_DATABASE_URL", "PRISM_BROKER_URL"):
        if not connection_url(values[key], key == "PRISM_DATABASE_URL"):
            sys.exit(f"Invalid connection URL or example credentials in {key}.")
    if len(values["PRISM_MODEL_SIGNING_KEY"].encode()) < 32:
        sys.exit("PRISM_MODEL_SIGNING_KEY must be at least 32 bytes.")
    if any(v.startswith("REPLACE_WITH_") for v in values.values()):
        sys.exit("Replace runtime Secret placeholders.")
    for key in ("PRISM_CONNECTOR_ENCRYPTION_KEY", "PRISM_AI_ENCRYPTION_KEY", "PRISM_SMTP_ENCRYPTION_KEY"):
        if key in values:
            try:
                valid = len(base64.b64decode(values[key], altchars=b"-_", validate=True)) == 32
            except ValueError:
                valid = False
            if not valid:
                sys.exit(f"Set {key} to a valid 32-byte base64-encoded Fernet key.")
    if any(key in values for key in S3_CREDENTIALS.values()) and not all(values.get(k) for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")):
        sys.exit("Set both PRISM_S3_ACCESS_KEY_ID and PRISM_S3_SECRET_ACCESS_KEY.")


def valid_admins(admins):
    return isinstance(admins, dict) and all(
        workspace and isinstance(users, list) and all(isinstance(user, str) and user for user in users)
        for workspace, users in admins.items()
    )


def overrides(mode):
    values = supplied()
    if mode == "existing" and values:
        sys.exit("Remove installer Secret variables to use the existing Secret, or select PRISM_SECRET_MODE=create.")
    if mode == "create":
        checked_secret(values)
    runtime = {key: os.environ[env] for env, key in RUNTIME_VALUES.items() if os.environ.get(env)}
    # An empty endpoint selects the native AWS endpoint even over an S3-compatible
    # endpoint in the values file. Unset means "inherit the values file".
    for env in ("PRISM_S3_ENDPOINT", "PRISM_S3_PUBLIC_ENDPOINT"):
        if env in os.environ:
            runtime[RUNTIME_VALUES[env]] = os.environ[env]
    if os.environ.get("PRISM_WORKSPACE_ADMINS"):
        try:
            admins = json.loads(os.environ["PRISM_WORKSPACE_ADMINS"])
            if not valid_admins(admins):
                raise ValueError()
        except ValueError:
            sys.exit('PRISM_WORKSPACE_ADMINS must be a JSON object mapping workspaces to lists of subjects.')
        runtime["workspaceAdmins"] = admins
    image = {key: os.environ[env] for env, key in (("PRISM_IMAGE_REPOSITORY", "repository"), ("PRISM_IMAGE_TAG", "tag")) if os.environ.get(env)}
    print(json.dumps({"runtime": runtime, "image": image}))


def effective():
    # The private settings chart emits one JSON ConfigMap on a single line.
    manifest = next((line for line in sys.stdin if line.startswith("{")), "")
    if not manifest:
        sys.exit("Unable to resolve Helm values.")
    data = json.loads(manifest)["data"]
    runtime = json.loads(data["runtime"])
    secret = runtime.get("existingSecret", "")
    label = r"[a-z0-9](?:[-a-z0-9]*[a-z0-9])?"
    if not isinstance(secret, str) or len(secret) > 253 or not re.fullmatch(label + r"(?:\." + label + r")*", secret):
        sys.exit("Choose a valid Kubernetes Secret name in runtime.existingSecret.")
    for key in ("publicOrigin", "jwtIssuer", "jwksUrl", "s3Endpoint", "s3PublicEndpoint"):
        value = runtime.get(key)
        if not value and key in ("s3Endpoint", "s3PublicEndpoint"):
            continue
        try:
            if not isinstance(value, str):
                raise ValueError()
            url = urlsplit(value)
            if (url.scheme not in ("https", "http") or not url.hostname
                    or url.username is not None or url.password is not None
                    or url.hostname in {"prism.example.com", "analytics.example.com", "identity.example.com", "s3.example.com"}):
                raise ValueError()
            if key == "publicOrigin" and (url.path not in ("", "/") or url.query or url.fragment):
                raise ValueError()
        except (ValueError, TypeError):
            sys.exit(f"Provide a real service URL without credentials for runtime.{key}.")
    for key in ("s3Bucket", "jwtAudience", "workspaceClaim"):
        if not isinstance(runtime.get(key), str) or not runtime[key].strip() or runtime[key].startswith("REPLACE_WITH_"):
            sys.exit(f"Set runtime.{key}.")
    if not valid_admins(runtime.get("workspaceAdmins")):
        sys.exit("Invalid runtime.workspaceAdmins.")
    image = json.loads(data["image"])
    if not all(isinstance(image.get(k), str) and image[k] for k in ("repository", "tag")):
        sys.exit("Set image.repository and image.tag.")
    if image["repository"].split("/", 1)[0] == "registry.example.com" or image["tag"].startswith("REPLACE_WITH_"):
        sys.exit("Replace the example image.repository and image.tag.")
    if any(user.startswith("REPLACE_WITH_") for users in runtime["workspaceAdmins"].values() for user in users):
        sys.exit("Replace the example subject in runtime.workspaceAdmins.")
    preparation = json.loads(data["pythonPreparation"])
    if preparation.get("enabled"):
        runner = preparation.get("image") or ""
        if not runner or runner.startswith("registry.example.com/") or runner.rsplit(":", 1)[-1].startswith("REPLACE_WITH_") or not preparation.get("existingClaim"):
            sys.exit("Provide an executor image and existingClaim for pythonPreparation.")
    print(secret)


def stored(mode):
    raw = sys.stdin.read()
    if not raw.strip():
        print("missing")
        return
    try:
        data = json.loads(raw).get("data") or {}
        keys = set(REQUIRED_SECRETS)
        expected = supplied() if mode == "create" else {}
        keys.update(expected)
        current = {key: base64.b64decode(data[key], validate=True).decode() for key in keys if key in data}
    except (ValueError, TypeError, AttributeError):
        sys.exit("Could not validate the runtime Secret.")
    checked_secret(current)
    if any(current.get(key) != value for key, value in expected.items()):
        sys.exit("The runtime Secret differs from the supplied values. Manage existing keys explicitly before retrying.")
    print("ready")


if __name__ == "__main__":
    action, *args = sys.argv[1:]
    if action == "overrides":
        overrides(*args)
    elif action == "effective":
        effective()
    elif action == "stored":
        stored(*args)
    elif action == "manifest":
        name, namespace = args
        print(json.dumps({"apiVersion": "v1", "kind": "Secret", "type": "Opaque",
                          "metadata": {"name": name, "namespace": namespace}, "stringData": supplied()}))
    else:
        sys.exit("Unknown cluster install configuration action.")
