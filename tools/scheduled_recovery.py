"""Gate scheduled backups and isolated rehearsals on a one-use operator window."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import ssl
import time
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

from filelock import FileLock, Timeout

from . import backup_restore


class WindowExpired(RuntimeError):
    pass


class MaintenanceInterrupted(KeyboardInterrupt):
    pass


def authorization(path, action):
    grant = json.loads(path.read_text())
    if not isinstance(grant, dict) or grant.get('action') != action:
        raise ValueError('Wrong maintenance action')
    identifier = grant.get('id')
    if not isinstance(identifier, str) or not re.fullmatch(r'[a-f0-9]{32}', identifier):
        raise ValueError('Invalid maintenance window ID')
    required = (
        ('writers_paused', 'gc_paused', 'uploads_paused', 'jobs_drained')
        if action == 'backup' else ('fresh_isolated_target', 'traffic_blocked')
    )
    if any(grant.get(key) is not True for key in required):
        raise ValueError('Required maintenance conditions are unconfirmed')
    start = datetime.fromisoformat(grant['starts_at'])
    end = datetime.fromisoformat(grant['expires_at'])
    now = datetime.now(timezone.utc)
    if not start <= now < end or (end - start).total_seconds() > 86400:
        raise ValueError('Maintenance authorization is outside its window')
    return identifier, time.monotonic() + (end - now).total_seconds()


@contextmanager
def stop_at_expiry(seconds):
    if seconds <= 0:
        raise WindowExpired('Maintenance authorization expired')

    def interrupt(signum, frame):
        if signum == signal.SIGTERM:
            raise MaintenanceInterrupted
        raise WindowExpired('Maintenance authorization expired')

    alarm = signal.signal(signal.SIGALRM, interrupt)
    terminate = signal.signal(signal.SIGTERM, interrupt)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGTERM, terminate)
        signal.signal(signal.SIGALRM, alarm)


def suspend():
    """Suspend both release-local schedules; the persistent interlock also blocks work."""
    service_account = Path('/var/run/secrets/kubernetes.io/serviceaccount')
    namespace = (service_account / 'namespace').read_text().strip()
    token = (service_account / 'token').read_text().strip()
    tls = ssl.create_default_context(cafile=str(service_account / 'ca.crt'))
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls))
    for name in os.environ['PRISM_RECOVERY_CRONJOBS'].split(','):
        request = Request(
            f'https://kubernetes.default.svc/apis/batch/v1/namespaces/{namespace}/cronjobs/{name}',
            data=b'{"spec":{"suspend":true}}',
            headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/merge-patch+json'},
            method='PATCH',
        )
        try:
            with opener.open(request, timeout=5):
                pass
        except Exception:
            print(json.dumps({'status': 'suspension_patch_failed', 'cronjob': name}), flush=True)


def sync_directory(path):
    directory_fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def write_atomic(path, value):
    temporary = path.with_name('.' + path.name + '.tmp')
    with temporary.open('w') as handle:
        handle.write(value)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)
    sync_directory(path.parent)


def verify_and_sync_archive(directory):
    manifest = backup_restore.verify(directory)
    files = [directory / 'manifest.json', directory / manifest['database']['file']]
    files.extend(directory / item['file'] for item in manifest['objects'])
    for path in files:
        with path.open('rb') as file:
            os.fsync(file.fileno())
    for path in (directory / 'objects', directory, directory.parent, directory.parent.parent):
        sync_directory(path)


def run(root, permit, action):
    os.umask(0o077)
    state = root / 'state'
    state.mkdir(mode=0o700, exist_ok=True)
    sync_directory(root)
    latch = state / 'recovery-interlock'
    latest = state / 'last-verified'
    try:
        with FileLock(str(state / 'maintenance.lock'), timeout=0):
            if latch.exists():
                suspend()
                return 'blocked_by_interlock'
            try:
                identifier, deadline = authorization(permit, action)
            except (OSError, ValueError, TypeError, KeyError):
                return 'waiting_for_authorization'
            used = state / ('used-' + identifier)
            if used.exists():
                return 'waiting_for_authorization'
            # Publish the interlock before consuming authorization or contacting either target.
            # It survives pod loss and leaves partial restores designated for quarantine.
            write_atomic(latch, json.dumps({'action': action, 'window': identifier,
                                            'target_must_remain_isolated': action == 'rehearse'}))
            try:
                with stop_at_expiry(deadline - time.monotonic()):
                    write_atomic(used, action)
                    if action == 'backup':
                        directory = root / 'archives' / identifier
                        report = backup_restore.run_operation('backup', directory, quiesced=True)
                        if report['status'] != 'passed':
                            return 'backup_failed'
                        verify_and_sync_archive(directory)
                        write_atomic(latest, identifier + '\n')
                    else:
                        archive = latest.read_text().strip()
                        if not re.fullmatch(r'[a-f0-9]{32}', archive):
                            raise ValueError('Invalid verified archive reference')
                        directory = root / 'archives' / archive
                        manifest = backup_restore.verify(directory)
                        if backup_restore.blobs.bucket() == manifest['source_bucket']:
                            raise ValueError('Scheduled rehearsal requires a different bucket name from the source')
                        report = backup_restore.run_operation('rehearse', directory,
                                                              confirm_empty_target=True)
                        if report['status'] != 'passed':
                            return 'rehearsal_failed'
                    latch.unlink()
                    sync_directory(state)
                    print(json.dumps(report), flush=True)
                    return 'passed'
            finally:
                if latch.exists():
                    suspend()
    except Timeout:
        return 'maintenance_already_running'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('backup', 'rehearse'))
    parser.add_argument('--root', type=Path, default=Path('/backups'))
    parser.add_argument('--authorization', type=Path, default=Path('/maintenance/window.json'))
    args = parser.parse_args()
    try:
        status = run(args.root, args.authorization, args.action)
    except (Exception, KeyboardInterrupt):
        status = 'failed'
    print(json.dumps({'action': args.action, 'status': status}), flush=True)
    return 0 if status in {'passed', 'waiting_for_authorization', 'maintenance_already_running'} else 1


if __name__ == '__main__':
    raise SystemExit(main())
