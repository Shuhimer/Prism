"""Opt-in chart render contracts. Set PRISM_HELM_BIN when Helm is not on PATH."""
import os
from pathlib import Path
import shutil
import subprocess
import pytest


ROOT = Path(__file__).resolve().parents[3]


def render(*args):
    helm = os.environ.get('PRISM_HELM_BIN') or shutil.which('helm')
    if not helm:
        pytest.skip('Helm is required for chart render acceptance')
    yaml = pytest.importorskip('yaml')
    output = subprocess.check_output([helm, 'template', 'availability-test',
                                      str(ROOT / 'deploy/helm/prism'), *args], text=True)
    return [item for item in yaml.safe_load_all(output) if item]


def deployments(documents):
    return {item['metadata']['labels']['app.kubernetes.io/component']:item['spec']['template']['spec']
            for item in documents if item['kind']=='Deployment'}


def test_default_dispatcher_probe_does_not_restart_on_dependency_failure():
    documents = render()
    dispatcher = deployments(documents)['dispatcher']['containers'][0]
    assert 'startupProbe' in dispatcher and 'readinessProbe' in dispatcher
    assert 'livenessProbe' not in dispatcher
    budgets = [item for item in documents if item['kind']=='PodDisruptionBudget']
    assert len(budgets)==1 and budgets[0]['spec']['selector']['matchLabels']['app.kubernetes.io/component']=='api'


def test_single_replica_budget_allows_drain_and_spread_is_role_scoped():
    documents = render('-f', str(ROOT / 'deploy/helm/prism/values-production.example.yaml'),
                       '--set', 'api.hpa.enabled=false,api.replicas=1,workers.interactive.replicas=1,workers.batch.replicas=1,dispatcher.replicas=1')
    budgets = [item for item in documents if item['kind']=='PodDisruptionBudget']
    assert len(budgets)==4
    for item in budgets:
        assert item['spec']['maxUnavailable']==1 and 'minAvailable' not in item['spec']
    for role, spec in deployments(documents).items():
        spread = spec['topologySpreadConstraints'][0]
        assert spread['whenUnsatisfiable']=='ScheduleAnyway'
        assert spread['labelSelector']['matchLabels']=={
            'app.kubernetes.io/instance':'availability-test', 'app.kubernetes.io/component':role}


def test_operator_can_tune_grace_and_explicitly_enable_liveness():
    documents = render('--set', 'workers.batch.terminationGracePeriodSeconds=900,dispatcher.probes.livenessEnabled=true,dispatcher.probes.livenessMaxAgeSeconds=600')
    specs = deployments(documents)
    assert specs['worker-batch']['terminationGracePeriodSeconds']==900
    assert specs['worker-interactive']['terminationGracePeriodSeconds']==3660
    probe = specs['dispatcher']['containers'][0]['livenessProbe']
    assert probe['exec']['command'][-1]=='600' and probe['failureThreshold']==3
