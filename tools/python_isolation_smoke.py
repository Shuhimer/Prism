"""Render or explicitly run two disposable Kubernetes Jobs to check executor egress.

No deployment is changed by default: stdout contains a Kubernetes List manifest.
--execute creates/deletes ONLY these two uniquely named Jobs in --namespace.
Use reachable, operator-approved numeric IP/port targets (internal and external).
The control must connect to both before blocked executor connections count as PASS.
"""
import argparse
import ipaddress
import json
import subprocess
import sys
import time
from uuid import uuid4


def target(value):
    try:
        host, port = value.rsplit(':', 1)
        address = ipaddress.ip_address(host.strip('[]'))
        number = int(port)
        if address.is_unspecified or address.is_multicast or address.is_loopback or not 1 <= number <= 65535:
            raise ValueError()
        return {'host':str(address), 'port':number}
    except ValueError:
        raise argparse.ArgumentTypeError('Use a reachable numeric IP:port or [IPv6]:port; no credentials or URL.') from None


PROBE = '''import json,socket,sys
targets=json.loads(sys.argv[1]);results=[]
for item in targets:
    try:
        with socket.create_connection((item['host'],item['port']),timeout=5):pass
        connected=True
    except OSError:connected=False
    results.append({'target':item['name'],'connected':connected})
print(json.dumps({'results':results}),flush=True)
'''


def manifests(namespace, image, internal, external, runtime_class='', pull_secrets=(), identifier=None):
    identifier = identifier or uuid4().hex[:12]
    targets = [{**internal, 'name':'internal'}, {**external, 'name':'external'}]
    result = []
    for role in ('control', 'executor'):
        name = f'prism-isolation-{identifier}-{role}'
        labels = {'prism-isolation-smoke':identifier}
        if role == 'executor': labels['prism-python-preparation'] = 'true'
        pod = {
            'restartPolicy':'Never', 'automountServiceAccountToken':False,
            'securityContext':{'runAsNonRoot':True, 'runAsUser':10001, 'runAsGroup':10001,
                               'seccompProfile':{'type':'RuntimeDefault'}},
            'containers':[{'name':'probe', 'image':image, 'command':['python', '-c', PROBE],
                           'args':[json.dumps(targets)],
                           'securityContext':{'allowPrivilegeEscalation':False,
                                              'readOnlyRootFilesystem':True, 'capabilities':{'drop':['ALL']}},
                           'resources':{'requests':{'cpu':'25m', 'memory':'32Mi'},
                                        'limits':{'cpu':'250m', 'memory':'128Mi'}}}],
        }
        if runtime_class: pod['runtimeClassName'] = runtime_class
        if pull_secrets: pod['imagePullSecrets'] = [{'name':name} for name in pull_secrets]
        result.append({'apiVersion':'batch/v1', 'kind':'Job',
                       'metadata':{'name':name, 'namespace':namespace, 'labels':labels},
                       'spec':{'backoffLimit':0, 'activeDeadlineSeconds':90, 'ttlSecondsAfterFinished':600,
                               'template':{'metadata':{'labels':labels}, 'spec':pod}}})
    return result


def evaluate(control, executor):
    def connections(payload):
        rows = payload.get('results', [])
        if len(rows) != 2 or {row.get('target') for row in rows} != {'internal','external'}:
            raise ValueError('Incomplete probe results')
        if any(type(row.get('connected')) is not bool for row in rows):
            raise ValueError('Invalid probe results')
        return [row['connected'] for row in rows]
    if not all(connections(control)):
        return {'status':'blocked', 'detail':'Control cannot reach both targets; isolation was not established.'}
    if any(connections(executor)):
        return {'status':'fail', 'detail':'Executor reached at least one approved target; do not enable untrusted Python.'}
    return {'status':'pass', 'detail':'Control connected and executor was blocked for both approved TCP targets.'}


def execute(jobs, kubectl='kubectl', context=None):
    prefix = [kubectl] + (['--context',context] if context else [])
    namespace = jobs[0]['metadata']['namespace']
    def command(*args, body=None):
        response = subprocess.run([*prefix, '-n', namespace, *args], input=body,
                                  capture_output=True, text=True, timeout=30)
        if response.returncode:
            raise RuntimeError('Kubernetes command failed; inspect Jobs privately in the selected namespace.')
        return response.stdout
    created = []
    results = []
    cleanup_failed = False
    try:
        for job in jobs:
            name = job['metadata']['name']
            command('create', '-f', '-', body=json.dumps(job))
            created.append(name)
            deadline = time.monotonic() + 120
            while True:
                status = json.loads(command('get', 'job', name, '-o', 'json')).get('status', {})
                if status.get('succeeded'):
                    results.append(json.loads(command('logs', 'job/'+name, '-c', 'probe').strip()))
                    break
                if status.get('failed') or time.monotonic() >= deadline:
                    raise RuntimeError('Probe did not complete; image pull, scheduling and runtime must be checked separately.')
                time.sleep(2)
            if len(results)==1 and not all(row.get('connected') is True for row in results[0].get('results', [])):
                return {'status':'blocked', 'detail':'Control did not reach both targets; no isolation conclusion.'}
        return evaluate(*results)
    finally:
        for name in created:
            try: command('delete', 'job', name, '--ignore-not-found=true', '--wait=false')
            except (RuntimeError, subprocess.TimeoutExpired): cleanup_failed = True
        if cleanup_failed:
            print('Cleanup incomplete: inspect only Jobs labelled prism-isolation-smoke; TTL is 600 seconds.', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--namespace', required=True)
    parser.add_argument('--image', required=True, help='Use the same immutable Python executor image as the deployment.')
    parser.add_argument('--internal-target', type=target, required=True)
    parser.add_argument('--external-target', type=target, required=True)
    parser.add_argument('--runtime-class', default='')
    parser.add_argument('--image-pull-secret', action='append', default=[])
    parser.add_argument('--context', help='kubectl context; specify explicitly for execute.')
    parser.add_argument('--execute', action='store_true', help='Create, inspect and remove the two disposable probe Jobs.')
    args = parser.parse_args()
    if args.execute and not args.context:
        parser.error('--execute requires an explicit --context')
    jobs = manifests(args.namespace, args.image, args.internal_target, args.external_target,
                     args.runtime_class, args.image_pull_secret)
    if not args.execute:
        print(json.dumps({'apiVersion':'v1', 'kind':'List', 'items':jobs}, indent=2))
        return 0
    try:
        result = execute(jobs, context=args.context)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        result = {'status':'blocked', 'detail':'Probe unavailable or invalid; inspect selected namespace without sharing credentials.'}
    result['scope'] = 'TCP egress to two targets only; not ingress, DNS, PVC boundaries, other destinations or future policy changes.'
    print(json.dumps(result, indent=2))
    return {'pass':0, 'fail':1, 'blocked':2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
