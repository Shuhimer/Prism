"""Operational chart contracts and PromQL rule evaluation."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess

import httpx
import pytest

from app.cluster import metrics
from tests.support.helm import render


METRICS = 'metrics.enabled=true,metrics.databaseSecret=metrics-reader,metrics.tokenSecret=metrics-token,metrics.tlsSecret=metrics-tls,metrics.serviceMonitor.caSecret=metrics-ca'
CRDS = ('--api-versions', 'monitoring.coreos.com/v1/ServiceMonitor',
        '--api-versions', 'monitoring.coreos.com/v1/PrometheusRule')
BACKUP = ('backup.enabled=true,backup.image=registry.test/prism-backup:1,backup.existingEncryptedClaim=encrypted,'
          'backup.sourceSecret=backup-source,backup.authorizationSecret=backup-window')


def get(app, path, **kwargs):
    async def request():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            return await client.get(path, **kwargs)

    return asyncio.run(request())


@pytest.fixture
def inline_metrics_io(monkeypatch):
    async def inline(function, **kwargs):
        return function(**kwargs)

    monkeypatch.setattr(metrics.asyncio, 'to_thread', inline)


@pytest.mark.usefixtures('inline_metrics_io')
def test_listener_requires_authorization_and_exports_bounded_labels(monkeypatch):
    token = 'a' * 32
    calls = []

    def snapshot(*, include_disk):
        calls.append(include_disk)
        return {'jobs': {'queued': 42, 'untrusted-state': 1}, 'oldest_queued_seconds': 330,
                'agent_runs': {'private-label': 2}, 'alerts': []}

    monkeypatch.setattr(metrics, 'snapshot', snapshot)
    app = metrics.listener(token)
    assert get(app, '/metrics').status_code == 401
    assert get(app, '/metrics', headers={'Authorization': 'Bearer wrong'}).status_code == 401
    assert get(app, '/api/operations').status_code == 404
    assert calls == []
    response = get(app, '/metrics', headers={'Authorization': 'Bearer ' + token})
    assert calls == [False]
    assert response.status_code == 200
    assert 'prism_jobs{status="queued"} 42' in response.text
    assert 'prism_oldest_queued_seconds 330' in response.text
    assert 'prism_agent_runs{status="other"} 2' in response.text
    assert 'untrusted-state' not in response.text
    assert 'private-label' not in response.text


@pytest.mark.usefixtures('inline_metrics_io')
def test_listener_returns_failed_scrape_without_error_details(monkeypatch):
    def unavailable(**options):
        raise RuntimeError('private endpoint')

    monkeypatch.setattr(metrics, 'snapshot', unavailable)
    response = get(metrics.listener('a' * 32), '/metrics', headers={'Authorization': 'Bearer ' + 'a' * 32})
    assert response.status_code == 503
    assert response.text == ''


def test_public_application_has_no_metrics_route(monkeypatch):
    from app.bootstrap.application import create_app

    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.delenv('PRISM_STATIC_DIR', raising=False)
    assert get(create_app(), '/metrics').status_code == 404


def test_chart_defaults_keep_metrics_and_recovery_disabled():
    documents = render()
    assert not any(item['kind'] in {'ServiceMonitor', 'PrometheusRule'} for item in documents)
    assert not any(item['metadata']['name'].endswith(('-metrics', '-backup', '-rehearsal')) for item in documents)


def test_missing_metrics_crds_fail_explicitly():
    for kind, option in [('ServiceMonitor', 'serviceMonitor'), ('PrometheusRule', 'rules')]:
        with pytest.raises(subprocess.CalledProcessError) as error:
            render('--set', f'{METRICS},metrics.{option}.enabled=true')
        assert f'Install the {kind} CRD' in error.value.output
    assert any(item['kind'] == 'NetworkPolicy' for item in render('--set', METRICS))


def test_metrics_try_only_private_service_and_authenticated_scraper():
    documents = render('--set', f'{METRICS},metrics.serviceMonitor.enabled=true,metrics.rules.enabled=true,'
                                'metrics.dashboard.enabled=true,ingress.enabled=true', *CRDS)
    name = 'availability-test-prism-metrics'
    rollout = next(item for item in documents if item['kind'] == 'Deployment' and item['metadata']['name'] == name)
    assert rollout['spec']['replicas'] == 1
    assert rollout['spec']['strategy']['type'] == 'Recreate'
    service = next(item for item in documents if item['kind'] == 'Service' and item['metadata']['name'] == name)
    assert service['spec']['type'] == 'ClusterIP'
    ingress = next(item for item in documents if item['kind'] == 'Ingress')
    backends = [path['backend']['service']['name'] for rule in ingress['spec']['rules'] for path in rule['http']['paths']]
    assert backends == ['availability-test-prism']
    peers = next(item['spec']['ingress'][0]['from'] for item in documents if item['kind'] == 'NetworkPolicy')
    assert len(peers) == 1 and set(peers[0]) == {'namespaceSelector', 'podSelector'}
    endpoint = next(item['spec']['endpoints'][0] for item in documents if item['kind'] == 'ServiceMonitor')
    assert endpoint['scheme'] == 'https' and endpoint['authorization']['credentials']['name'] == 'metrics-token'
    dashboard = next(item for item in documents if item['metadata']['name'] == name + '-dashboard')
    for panel in json.loads(next(iter(dashboard['data'].values())))['panels']:
        assert all(target['expr'].startswith('max by (') for target in panel['targets'])


def test_prometheus_fires_on_synthetic_backlog_and_missing_scrapes(tmp_path):
    promtool = os.environ.get('PRISM_PROMTOOL_BIN') or shutil.which('promtool')
    if not promtool:
        pytest.skip('promtool is needed to evaluate the rules')
    yaml = pytest.importorskip('yaml')
    documents = render('--set', f'{METRICS},metrics.rules.enabled=true', *CRDS)
    rules = next(item['spec'] for item in documents if item['kind'] == 'PrometheusRule')
    (tmp_path / 'rules.yml').write_text(yaml.safe_dump(rules))
    cluster = 'default/availability-test'
    base = {'prism_cluster': cluster, 'severity': 'warning'}
    annotations = {rule['alert']: rule['annotations'] for rule in rules['groups'][0]['rules']}

    def expected(name):
        return [{'exp_labels': base, 'exp_annotations': annotations[name]}]

    tests = [{
        'interval': '30s',
        'input_series': [
            {'series': f'up{{prism_cluster="{cluster}",instance="a"}}', 'values': '1+0x7'},
            {'series': f'prism_oldest_queued_seconds{{prism_cluster="{cluster}",instance="a"}}', 'values': '420+0x7 stale'},
            {'series': f'prism_oldest_queued_seconds{{prism_cluster="{cluster}",instance="b"}}', 'values': '420+0x7 stale'},
        ],
        'alert_rule_test': [
            {'eval_time': '3m', 'alertname': 'PrismQueueBacklog', 'exp_alerts': expected('PrismQueueBacklog')},
            {'eval_time': '3m', 'alertname': 'PrismMetricsScrapeStale', 'exp_alerts': []},
            {'eval_time': '7m', 'alertname': 'PrismMetricsScrapeStale', 'exp_alerts': expected('PrismMetricsScrapeStale')},
        ],
    }]
    (tmp_path / 'test.yml').write_text(yaml.safe_dump({'rule_files': ['rules.yml'], 'evaluation_interval': '30s', 'tests': tests}))
    subprocess.run([promtool, 'test', 'rules', 'test.yml'], cwd=Path(tmp_path), check=True)


def test_chart_has_suspended_schedules_with_separate_credentials_and_scoped_patch():
    documents = render('--set', f'{BACKUP},backup.rehearsal.enabled=true,'
                                'backup.rehearsal.restoreSecret=rehearsal-target,backup.rehearsal.authorizationSecret=rehearsal-window')
    jobs = {item['metadata']['name'].split('-')[-1]: item['spec'] for item in documents if item['kind'] == 'CronJob'}
    for key, secret in [('backup', 'backup-source'), ('rehearsal', 'rehearsal-target')]:
        job = jobs[key]
        assert job['suspend'] and job['concurrencyPolicy'] == 'Forbid'
        pod = job['jobTemplate']['spec']['template']['spec']
        assert pod['containers'][0]['envFrom'] == [{'secretRef': {'name': secret}}]
        assert '--quiesced' not in pod['containers'][0]['command']
        assert any(volume.get('persistentVolumeClaim', {}).get('claimName') == 'encrypted' for volume in pod['volumes'])
    rule = next(item['rules'][0] for item in documents if item['kind'] == 'Role' and item['metadata']['name'].endswith('-backup'))
    assert rule['verbs'] == ['patch']
    assert rule['resourceNames'] == ['availability-test-prism-backup', 'availability-test-prism-rehearsal']
