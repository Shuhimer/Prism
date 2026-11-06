import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location('python_isolation_smoke', Path(__file__).resolve().parents[3]/'tools/python_isolation_smoke.py')
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def result(internal, external):
    return {'results':[{'target':'internal', 'connected':internal}, {'target':'external','connected':external}]}


def test_network_absence_is_not_mistaken_for_isolation():
    assert smoke.evaluate(result(False, False), result(False, False))['status']=='blocked'
    assert smoke.evaluate(result(True, False), result(False, False))['status']=='blocked'
    assert smoke.evaluate(result(True, True), result(True, False))['status']=='fail'
    assert smoke.evaluate(result(True, True), result(False, False))['status']=='pass'
    with pytest.raises(ValueError): smoke.evaluate(result(True, True), {'results':[]})


def test_manifests_keep_network_policy_selector_and_runtime_boundaries():
    jobs = smoke.manifests('analytics', 'approved@sha256:example', smoke.target('10.0.0.10:443'),
                          smoke.target('203.0.113.10:443'), 'sandbox', ['registry'], identifier='test')
    for index, job in enumerate(jobs):
        template = job['spec']['template']
        assert (template['metadata']['labels'].get('prism-python-preparation')=='true') == bool(index)
        pod = template['spec']
        assert not pod['automountServiceAccountToken']
        assert pod['runtimeClassName']=='sandbox' and pod['imagePullSecrets']==[{'name':'registry'}]
        assert not pod.get('volumes') and not pod.get('hostNetwork', False)
        assert pod['containers'][0]['securityContext']['readOnlyRootFilesystem']
        assert job['spec']['activeDeadlineSeconds']==90 and job['spec']['backoffLimit']==0
