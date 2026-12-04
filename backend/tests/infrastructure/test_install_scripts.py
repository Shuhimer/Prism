"""Regression coverage for the public shell installation entry points.

These tests run the scripts from a temporary working directory so dry-run
behavior cannot accidentally rely on the repository as the caller's cwd.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
INSTALL = SCRIPTS / "install.sh"
RUN_LOCAL = SCRIPTS / "run-local.sh"


class InstallScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="install-script-test-")
        self.addCleanup(self.temp.cleanup)
        self.cwd = Path(self.temp.name)
        self.env = os.environ.copy()
        # Keep host configuration from changing deterministic defaults.
        for key in list(self.env):
            if key.startswith(("PRISM_", "DATA_VIZ_")) or key in {
                "AWS_DEFAULT_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"
            }:
                self.env.pop(key, None)

    def run_script(self, script: Path, *args: str, env: dict[str, str] | None = None):
        return subprocess.run(
            [str(script), *args], cwd=self.cwd, env=env or self.env,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
        )

    def test_install_dry_run_modes_are_offline_and_outside_repository(self) -> None:
        # Marker executables make accidental Docker, Kubernetes, cloud, or network
        # calls visible without invoking any real external service.
        bin_dir = self.cwd / "bin"
        bin_dir.mkdir()
        marker = self.cwd / "external-call"
        for command in ("docker", "kubectl", "helm", "curl", "terraform", "aws"):
            stub = bin_dir / command
            stub.write_text(f"#!/bin/sh\nprintf '%s\\n' {command} >> '{marker}'\nexit 91\n")
            stub.chmod(0o755)
        self.env["PATH"] = f"{bin_dir}{os.pathsep}{self.env.get('PATH', '')}"

        for mode in ("local", "docker"):
            with self.subTest(mode=mode):
                result = self.run_script(INSTALL, "--mode", mode, "--dry-run")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("EXAMPLE_INSTALL_SECRET", result.stdout + result.stderr)
        self.assertFalse(marker.exists(), "dry-run invoked an external command")
        self.assertEqual(sorted(p.name for p in self.cwd.iterdir()), ["bin"])

    def test_run_local_default_and_dry_run_from_outside_repo(self) -> None:
        result = self.run_script(RUN_LOCAL, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("127.0.0.1:8000", result.stdout)
        self.assertEqual(list(self.cwd.iterdir()), [])

        bin_dir = self.cwd / "bin"
        bin_dir.mkdir()
        marker = self.cwd / "external-call"
        docker_stub = bin_dir / "docker"
        docker_stub.write_text(f"#!/bin/sh\nprintf '%s\\n' docker >> '{marker}'\nexit 91\n")
        docker_stub.chmod(0o755)
        env = self.env.copy()
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
        docker = self.run_script(RUN_LOCAL, "--mode", "docker", "--dry-run", env=env)
        self.assertEqual(docker.returncode, 0, docker.stderr)
        self.assertIn("prism:local", docker.stdout)
        self.assertIn("prism-local", docker.stdout)
        self.assertFalse(marker.exists(), "local dry-run invoked Docker")

    def test_environment_file_is_literal_and_exported_values_override_it(self) -> None:
        marker = self.cwd / "should-not-exist"
        env_file = self.cwd / "settings.env"
        env_file.write_text(
            "PRISM_LOCAL_PORT=8123\n"
            f"DATA_VIZ_DATA_DIR=$(touch {marker})\n"
        )
        result = self.run_script(RUN_LOCAL, "--mode", "local", "--env-file", str(env_file), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("127.0.0.1:8123", result.stdout)
        self.assertFalse(marker.exists(), "environment file was evaluated as shell code")

        override_env = self.env.copy()
        override_env["PRISM_LOCAL_PORT"] = "8124"
        result = self.run_script(RUN_LOCAL, "--mode", "local", "--env-file", str(env_file), "--dry-run", env=override_env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("127.0.0.1:8124", result.stdout)

    def test_directory_docker_settings_are_forwarded_by_name(self) -> None:
        docker_stub = self.cwd / "docker"
        docker_stub.write_text("#!/bin/sh\n[ \"$1\" = run ] || exit 1\nprintf '%s\\n' \"$@\"\n")
        docker_stub.chmod(0o755)
        env = dict(self.env, PATH=f"{self.cwd}{os.pathsep}{self.env['PATH']}")
        plain = self.run_script(RUN_LOCAL, "--mode", "docker", env=env)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn("PRISM_DIRECTORY_", plain.stdout)
        settings = {"PRISM_DIRECTORY_PROVIDER": "http", "PRISM_DIRECTORY_TIMEOUT_SECONDS": "30",
                    "PRISM_DIRECTORY_URL": "https://directory.test/prism", "PRISM_DIRECTORY_TOKEN": "private-test-token"}
        env_file = self.cwd / "directory.env"
        env_file.write_text("".join(f"{key}={value}\n" for key, value in settings.items()))
        result = self.run_script(RUN_LOCAL, "--mode", "docker", "--env-file", str(env_file), env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for key in settings:
            self.assertIn(f"--env\n{key}\n", result.stdout)
        self.assertNotIn(settings["PRISM_DIRECTORY_TOKEN"], result.stdout + result.stderr)

    def test_directory_cluster_overrides_omit_credentials_and_unset_values(self) -> None:
        import sys
        command = [sys.executable, str(SCRIPTS / "cluster_install_config.py"), "overrides", "existing"]
        def runtime(settings):
            output = subprocess.check_output(command, env={**self.env, **settings}, text=True)
            return json.loads(output)["runtime"]
        self.assertEqual(runtime({"PRISM_DIRECTORY_URL": ""}), {})
        self.assertEqual(runtime({"PRISM_DIRECTORY_URL": "https://directory.test/prism",
                                  "PRISM_DIRECTORY_PROVIDER": "http", "PRISM_DIRECTORY_TIMEOUT_SECONDS": "45"}),
                         {"directoryUrl": "https://directory.test/prism", "directoryProvider": "http", "directoryTimeoutSeconds": "45"})

    def test_cli_mode_overrides_environment_and_env_file(self) -> None:
        env_file = self.cwd / "settings.env"
        env_file.write_text("PRISM_INSTALL_MODE=docker\n")
        env = self.env.copy()
        env["PRISM_INSTALL_MODE"] = "docker"
        result = self.run_script(INSTALL, "--mode", "local", "--env-file", str(env_file), "--dry-run", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("frontend/dist", result.stdout)
        self.assertNotIn("Docker image", result.stdout)

    def test_invalid_modes_and_env_files_fail(self) -> None:
        cases = (
            (INSTALL, ("--mode", "nonsense", "--dry-run")),
            (RUN_LOCAL, ("--mode", "cluster", "--dry-run")),
            (RUN_LOCAL, ("--mode", "nonsense", "--dry-run")),
            (INSTALL, ("--mode", "local", "--env-file", str(self.cwd / "missing.env"), "--dry-run")),
            (RUN_LOCAL, ("--env-file", str(self.cwd / "missing.env"), "--dry-run")),
        )
        for script, args in cases:
            with self.subTest(script=script.name, args=args):
                result = self.run_script(script, *args)
                self.assertNotEqual(result.returncode, 0)

    def test_secret_values_are_never_echoed_by_dry_run(self) -> None:
        secret = "EXAMPLE_INSTALL_SECRET_do_not_print_4e9e"
        env_file = self.cwd / "secrets.env"
        env_file.write_text(f"PRISM_RUNTIME_SECRET={secret}\nPRISM_DATABASE_URL=postgresql://user:{secret}@db/app\n")
        for script, args in (
            (INSTALL, ("--mode", "local", "--env-file", str(env_file), "--dry-run")),
            (RUN_LOCAL, ("--mode", "local", "--env-file", str(env_file), "--dry-run")),
        ):
            with self.subTest(script=script.name):
                result = self.run_script(script, *args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn(secret, result.stdout + result.stderr)
                self.assertNotIn(f"user:{secret}", result.stdout + result.stderr)


    def test_cluster_dry_run_and_secret_lifecycle_with_stubs(self) -> None:
        """Exercise cluster planning and secret lifecycle without a live cluster."""
        helm = shutil.which("helm")
        bundled_helm = REPO_ROOT / ".tools/linux-amd64/helm"
        if not helm and bundled_helm.is_file() and os.access(bundled_helm, os.X_OK):
            helm = str(bundled_helm)
        if not helm:
            self.skipTest("cluster install regression requires helm (PATH or .tools/linux-amd64/helm)")

        fake_bin = self.cwd / "bin"
        fake_bin.mkdir()
        state = self.cwd / "secret-state.json"
        namespace_state = self.cwd / "namespace-state"
        kubectl_log = self.cwd / "kubectl-args.jsonl"
        helm_log = self.cwd / "helm-upgrades.jsonl"
        kubectl = fake_bin / "kubectl"
        kubectl.write_text("""#!/usr/bin/env python3
import base64, json, pathlib, sys
state = pathlib.Path(%r)
namespace_state = pathlib.Path(%r)
log = pathlib.Path(%r)
args = sys.argv[1:]
with log.open('a') as stream:
    stream.write(json.dumps(args) + '\\n')
i = 0
while i < len(args) and args[i] == '--context': i += 2
if i < len(args) and args[i] == '-n': i += 2
command = args[i:]
if command and command[0] == 'get' and len(command) > 1 and command[1] == 'secret':
    if state.exists(): print(state.read_text())
elif command and command[0] == 'get' and len(command) > 1 and command[1] == 'namespace':
    if namespace_state.exists(): print('namespace/' + command[2])
elif command and command[:2] == ['create', 'namespace']:
    namespace_state.write_text(command[2]); print('namespace/' + command[2])
elif command and command[0] == 'create' and '-f' in command:
    manifest = json.load(sys.stdin)
    data = {key: base64.b64encode(value.encode()).decode() for key, value in manifest.get('stringData', {}).items()}
    data['unrelated-existing-key'] = base64.b64encode(b'keep-me').decode()
    state.write_text(json.dumps({'apiVersion': 'v1', 'kind': 'Secret', 'metadata': manifest['metadata'], 'data': data}))
    print('secret/' + manifest['metadata']['name'])
else:
    sys.exit('unexpected kubectl command')
""" % (str(state), str(namespace_state), str(kubectl_log)))
        kubectl.chmod(0o755)
        helm_shim = fake_bin / "helm"
        helm_shim.write_text("""#!/usr/bin/env python3
import json, pathlib, os, sys
actual = %r
if len(sys.argv) > 1 and sys.argv[1] == 'upgrade':
    with pathlib.Path(%r).open('a') as stream:
        stream.write(json.dumps(sys.argv[1:]) + '\\n')
    print('release upgraded')
else:
    os.execv(actual, [actual, *sys.argv[1:]])
""" % (helm, str(helm_log)))
        helm_shim.chmod(0o755)

        values = self.cwd / "base-values.yaml"
        values.write_text("runtime:\n  existingSecret: baseline-runtime\n")
        overlay = self.cwd / "operator overlay.yaml"
        overlay.write_text("runtime:\n  existingSecret: layered-runtime\n")
        password = "CLUSTER_TEST_SECRET_7d3a_do_not_echo"
        env_file = self.cwd / "cluster.env"
        runtime = (
            "PRISM_PUBLIC_ORIGIN=https://prism.acme.test\n"
            "PRISM_JWT_ISSUER=https://id.acme.test\n"
            "PRISM_JWKS_URL=https://id.acme.test/jwks\n"
        )
        secrets = (
            "PRISM_SECRET_MODE=create\n"
            "PRISM_DIRECTORY_TOKEN=example-directory-token\n"
            f"PRISM_DATABASE_URL=postgresql://app:{password}@db.acme.test/app\n"
            f"PRISM_BROKER_URL=amqp://app:{password}@mq.acme.test/vhost\n"
            "PRISM_MODEL_SIGNING_KEY=long-enough-dry-run-signing-key-123456789\n"
        )
        env_file.write_text(runtime + secrets)
        env = self.env.copy()
        env["PATH"] = f"{fake_bin}{os.pathsep}{Path(helm).parent}{os.pathsep}{env.get('PATH', '')}"
        env["PRISM_HELM_VALUES"] = str(values)
        env["PRISM_HELM_OVERLAY"] = str(overlay)

        dry_run = self.run_script(INSTALL, "--mode", "cluster", "--env-file", str(env_file), "--dry-run", env=env)
        self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
        self.assertIn("secret=layered-runtime", dry_run.stdout)
        self.assertNotIn(password, dry_run.stdout + dry_run.stderr)
        self.assertFalse(kubectl_log.exists(), "cluster dry-run contacted kubectl")
        self.assertFalse(state.exists(), "cluster dry-run created a Secret")

        def install() -> subprocess.CompletedProcess[str]:
            return self.run_script(INSTALL, "--mode", "cluster", "--env-file", str(env_file), env=env)

        created = install()
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertIn("release upgraded", created.stdout)
        self.assertNotIn(password, created.stdout + created.stderr)
        self.assertEqual(len(helm_log.read_text().splitlines()), 1)
        logged_commands = [json.loads(line) for line in kubectl_log.read_text().splitlines()]
        writes = [args for args in logged_commands if "create" in args]
        self.assertEqual(len(writes), 2, "fresh install should create only namespace and Secret")
        command_log = kubectl_log.read_text() + helm_log.read_text()
        self.assertNotIn(password, command_log, "credential appeared in command arguments")
        manifest = json.loads(state.read_text())
        self.assertEqual(manifest["metadata"], {"name": "layered-runtime", "namespace": "prism"})
        self.assertEqual(
            base64.b64decode(manifest["data"]["PRISM_DATABASE_URL"]).decode(),
            f"postgresql://app:{password}@db.acme.test/app",
        )
        self.assertEqual(base64.b64decode(manifest["data"]["unrelated-existing-key"]), b"keep-me")
        self.assertEqual(base64.b64decode(manifest["data"]["PRISM_DIRECTORY_TOKEN"]), b"example-directory-token")
        self.assertNotIn("example-directory-token", command_log + created.stdout + created.stderr + dry_run.stdout + dry_run.stderr)
        state_before_rerun = state.read_text()

        rerun = install()
        self.assertEqual(rerun.returncode, 0, rerun.stderr)
        self.assertEqual(state.read_text(), state_before_rerun, "matching rerun replaced the Secret")
        self.assertEqual(len(helm_log.read_text().splitlines()), 2)
        logged_commands = [json.loads(line) for line in kubectl_log.read_text().splitlines()]
        self.assertEqual(len([args for args in logged_commands if "create" in args]), 2)

        # A conflicting existing value must stop before Helm changes the release.
        manifest["data"]["PRISM_DATABASE_URL"] = base64.b64encode(b"postgresql://other:wrong@db.acme.test/app").decode()
        state.write_text(json.dumps(manifest))
        conflict = install()
        self.assertNotEqual(conflict.returncode, 0)
        self.assertNotIn(password, conflict.stdout + conflict.stderr)
        self.assertEqual(len(helm_log.read_text().splitlines()), 2)
        logged_commands = [json.loads(line) for line in kubectl_log.read_text().splitlines()]
        self.assertEqual(len([args for args in logged_commands if "create" in args]), 2)

        # In existing-secret mode no credentials are supplied or written; a
        # matching Secret is read and Helm uses the same layered resource name.
        env_file.write_text(runtime + "PRISM_SECRET_MODE=existing\n")
        existing = install()
        self.assertEqual(existing.returncode, 0, existing.stderr)
        self.assertIn("release upgraded", existing.stdout)
        self.assertEqual(len(helm_log.read_text().splitlines()), 3)
        self.assertEqual(state.read_text(), json.dumps(manifest))
        logged_commands = [json.loads(line) for line in kubectl_log.read_text().splitlines()]
        self.assertEqual(len([args for args in logged_commands if "create" in args]), 2)
        command_log = kubectl_log.read_text() + helm_log.read_text()
        self.assertNotIn(password, command_log, "credential appeared in command arguments")


if __name__ == "__main__":
    unittest.main()
