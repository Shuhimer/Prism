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


def test_worker_launcher_receives_its_own_limits_and_lane_settings():
    specs = deployments(render('--set', 'workers.batch.maxProcesses=2,workers.batch.processMemoryMiB=6144'))
    for role, processes, memory in [('worker-batch','2','6144'), ('worker-interactive','4','3072')]:
        container = specs[role]['containers'][0]
        assert container['command'][:4] == ['python','-m','app.bootstrap.compute_runtime','worker']
        env = {item['name']:item for item in container['env']}
        assert env['PRISM_CPU_MILLIS']['valueFrom']['resourceFieldRef'] == {'resource':'limits.cpu','divisor':'1m'}
        assert env['PRISM_MEMORY_MIB']['valueFrom']['resourceFieldRef'] == {'resource':'limits.memory','divisor':'1Mi'}
        assert env['PRISM_WORKER_MAX_PROCESSES']['value'] == processes
        assert env['PRISM_WORKER_PROCESS_MEMORY_MIB']['value'] == memory


def test_directory_runtime_config_is_opt_in_and_supports_existing_secret():
    def config(documents):
        return next(item['data'] for item in documents if item['kind']=='ConfigMap')
    assert not any(key.startswith('PRISM_DIRECTORY_') for key in config(render()))
    documents = render('--set-string', 'runtime.directoryProvider=http,runtime.directoryUrl=https://directory.test',
                       '--set', 'runtime.directoryTimeoutSeconds=45,runtime.existingSecret=private-runtime')
    settings = {key:value for key,value in config(documents).items() if key.startswith('PRISM_DIRECTORY_')}
    assert settings == {'PRISM_DIRECTORY_PROVIDER':'http', 'PRISM_DIRECTORY_URL':'https://directory.test',
                        'PRISM_DIRECTORY_TIMEOUT_SECONDS':'45'}
    api = deployments(documents)['api']['containers'][0]
    assert {'secretRef':{'name':'private-runtime'}} in api['envFrom']
