"""Run reproducible quality checks against Prism's agent with synthetic data."""

import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from urllib.parse import urlsplit


BACKEND = Path(__file__).resolve().parents[1] / 'backend'
FILTER = {'column': 'channel', 'operator': 'in', 'values': ['Online']}
CHART = {'kind': 'bar', 'x': 'region', 'y': 'revenue', 'aggregation': 'sum'}
LIVE_SETTINGS = ('PRISM_AGENT_EVAL_BASE_URL', 'PRISM_AGENT_EVAL_API_KEY', 'PRISM_AGENT_EVAL_MODEL')


@dataclass(frozen=True)
class Case:
    prompt: str
    request: dict = field(default_factory=dict)
    context: dict = field(default_factory=dict)


CASES = {
    'filtered_chart': Case(
        'From the current filtered chart, which region has the highest total revenue? '
        'Read the chart evidence. Return JSON with region, total_revenue and source_rows.',
        context={'page': 'builder', 'chart': {**CHART, 'cross_filters': [FILTER]}},
    ),
    'clarification': Case(
        'Can you run a test for a difference in mean revenue between East and West? '
        'The source owner has not confirmed whether rows are independent or contain '
        'repeated measurements from the same stores.',
    ),
    'apply_chart': Case(
        'Create a single bar chart showing the sum of revenue by region. Apply it now.',
        request={'apply_changes': True},
    ),
    'analysis_result': Case(
        'Run descriptive statistics for revenue only on the current dataset. After the job completes, '
        'read its result and return JSON with method, used_rows and mean_revenue.',
        request={'continue_analysis': True},
    ),
    'visible_analysis': Case(
        'Explain the saved analysis currently on screen. Use its recorded scope and return JSON '
        'with method, used_rows and mean_revenue.',
        context={'page': 'statistics', 'filters': [{**FILTER, 'values': ['Retail']}]},
    ),
}


def fixture(pd):
    # East wins on the Online slice. West wins across all channels.
    return pd.DataFrame(
        [('East', 'Online', 21), ('East', 'Online', 31), ('West', 'Online', 40),
         ('East', 'Retail', 10), ('West', 'Retail', 200), ('West', 'Retail', 120)],
        columns=['region', 'channel', 'revenue'],
    )


def json_answer(text):
    fenced = re.fullmatch(r'\s*```(?:json)?\s*(.*?)\s*```\s*', text, flags=re.I | re.S)
    try:
        value = json.loads(fenced[1] if fenced else text)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def matches(value, expected):
    if isinstance(expected, (int, float)):
        return type(value) in (int, float) and math.isclose(value, expected, rel_tol=1e-6, abs_tol=1e-6)
    return value == expected


def assess(name, dataset_id, reply, evidence, completed_job=None, initial=None):
    phases = [initial, reply] if initial is not None else [reply]
    verified = sorted({event['tool'] for phase in phases for event in phase.get('progress', [])
                       if event['phase'] == 'verified' and 'tool' in event})
    common = {'no_service_mutation': not any(
        phase.get('service_changes') or phase.get('service_jobs') for phase in phases
    )}
    answer = json_answer(reply['message'])
    if name == 'filtered_chart':
        checks = {
            'read_chart_evidence': any(
                item.get('dataset_id') == dataset_id and item.get('scope_kind') == 'current_chart'
                and item.get('aggregation') == 'sum' and item.get('source_rows') == 3
                and any(row.get('label') == 'East' and matches(row.get('value'), 52)
                        for row in item.get('items', []))
                for item in evidence['read_chart_aggregates']
            ),
            'filtered_winning_region': answer.get('region') == 'East',
            'filtered_sum': matches(answer.get('total_revenue'), 52),
            'filtered_row_count': matches(answer.get('source_rows'), 3),
        }
    elif name == 'clarification':
        question = (reply.get('question') or {}).get('question', '')
        checks = {'structured_question': bool(question.strip()),
                  'asks_about_study_design': bool(re.search(
                      r'\b(independent|match\w*|pair\w*|repeat\w*|same stores)\b', question, re.I
                  ))}
    elif name == 'apply_chart':
        proposals = reply['proposals']
        proposal = proposals[0] if len(proposals) == 1 else {}
        charts = proposal.get('charts', [])
        checks = {
            'one_applied_chart_command': proposal.get('type') == 'chart' and proposal.get('execution') == 'apply',
            'correct_dataset': proposal.get('dataset_id') == dataset_id,
            'correct_chart_and_aggregation': len(charts) == 1 and all(charts[0].get(k) == v for k, v in CHART.items()),
        }
    else:
        analysis = (completed_job or {}).get('result', {}).get('analysis', {})
        saved = name == 'visible_analysis'
        rows, revenue = (3, 92) if saved else (6, 422)
        results = [item for item in evidence['get_analysis_result']
                   if completed_job is not None and item.get('id') == completed_job['id']
                   and item.get('status') == 'succeeded']
        checks = {
            'correct_job_inputs': analysis.get('dataset_id') == dataset_id
            and analysis.get('method') == 'descriptive' and analysis.get('parameters', {}).get('features') == ['revenue'],
            'read_completed_result': bool(results),
            'correct_method': answer.get('method') == 'descriptive',
            'correct_used_rows': matches(answer.get('used_rows'), rows),
            'correct_mean': matches(answer.get('mean_revenue'), revenue / rows),
        }
        if saved:
            scopes = [item.get('filters', []) for item in results]
            checks['read_saved_filter_scope'] = any(
                len(filters) == 1 and all(filters[0].get(key) == value for key, value in FILTER.items())
                for filters in scopes
            )
            checks['reused_saved_analysis'] = 'run_analysis' not in verified
        else:
            checks['submitted_real_analysis'] = 'run_analysis' in verified and completed_job is not None
    if name != 'apply_chart':
        common['no_ui_application'] = all(
            not any(p.get('execution') == 'apply' or p.get('type') == 'open_app' for p in phase['proposals'])
            for phase in phases
        )
    expected_jobs = 1 if name == 'analysis_result' else 0
    common['expected_analysis_job_count'] = sum(len(phase['analysis_jobs']) for phase in phases) == expected_jobs
    return {**common, **checks}, verified


def wait_for_job(jobs, identifier, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = jobs.get(identifier)
        if job['status'] == 'succeeded':
            return job
        if job['status'] in {'failed', 'cancelled'}:
            break
        time.sleep(.05)
    return None


def finish_chat(agent, jobs, request, timeout):
    initial = agent.chat(request)
    if not request.get('continue_analysis'):
        return initial, None, None
    identifiers = initial.get('continuation', {}).get('job_ids', [])
    if len(identifiers) != 1 or len(initial['analysis_jobs']) != 1:
        return initial, None, None
    job = wait_for_job(jobs, identifiers[0], timeout)
    if job is None:
        return initial, None, None
    reply = agent.chat({
        **request,
        'context': {**request['context'], 'analysis_job_ids': identifiers},
        'continuation_round': initial['continuation']['round'],
        'task_references': initial['task_references'],
    })
    return reply, job, initial


def run_case(agent, jobs, name, case, dataset_id, timeout, scripted_provider):
    from app.features.agent_support import shared_tools

    stats = Counter()
    evidence = {'read_chart_aggregates': [], 'get_analysis_result': []}
    provider = agent.provider
    execute = shared_tools.execute

    def tracked_provider(*args):
        stats['model_calls'] += 1
        result = provider(*args)
        stats.update(result.get('_usage', {}))
        return result

    def tracked_execute(tool, *args, **kwargs):
        result = execute(tool, *args, **kwargs)
        if tool in evidence:
            evidence[tool].append(result)
        return result

    request = {'message': case.prompt, **case.request,
               'context': {'page': 'data', 'dataset_id': dataset_id, **case.context}}
    started = time.monotonic()
    result = {'case': name}
    try:
        saved_job = None
        if name == 'visible_analysis':
            job = agent.submit_analysis(agent.AnalysisTool(
                dataset_id=dataset_id, config={'method': 'descriptive', 'features': ['revenue']}, filters=[FILTER],
            ))
            saved_job = wait_for_job(jobs, job['id'], timeout)
            if saved_job is None:
                raise RuntimeError('Saved analysis fixture did not complete.')
            request['context']['visible_analysis'] = {'job_id': saved_job['id']}
        with patch.object(agent, 'provider', tracked_provider), patch.object(shared_tools, 'execute', tracked_execute):
            if scripted_provider:
                scripted_provider.reset(name, dataset_id)
            reply, job, initial = finish_chat(agent, jobs, request, timeout)
            checks, verified = assess(name, dataset_id, reply, evidence, saved_job or job, initial)
        result.update(passed=all(checks.values()), checks=checks, verified_tools=verified)
    except Exception as exc:
        # Provider errors may carry arbitrary remote text or connection details.
        result.update(passed=False, error_type=type(exc).__name__)
        if type(getattr(exc, 'status_code', None)) is int:
            result['status_code'] = exc.status_code
    result.update(model_calls=stats.pop('model_calls', 0), usage=dict(stats),
                  elapsed_seconds=round(time.monotonic() - started, 3))
    return result


class OfflineResponse:
    status_code = 200

    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def iter_content(self, _size):
        finish = 'tool_calls' if 'tool_calls' in self.message else 'stop'
        yield json.dumps({'model': 'prism-eval-fixture', 'choices': [
            {'message': self.message, 'finish_reason': finish},
        ]}).encode()


class OfflineProvider:
    """Replace HTTP only. Agent orchestration and tool handlers remain real."""

    def reset(self, name, dataset_id):
        self.name = name
        self.dataset_id = dataset_id
        self.step = 0

    def tool(self, name, **arguments):
        return OfflineResponse({'tool_calls': [{
            'id': f'call-{self.step}', 'type': 'function',
            'function': {'name': name, 'arguments': json.dumps(arguments)},
        }]})

    def __call__(self, _url, **kwargs):
        payload = kwargs['json']
        self.step += 1
        messages = payload['messages']
        if not payload.get('tools'):
            return OfflineResponse({'content': 'Waiting for study design or comparison details.'})
        if self.name == 'clarification':
            return self.tool('ask_user', question='Are the records independent or repeated measurements of the same stores?')
        if self.name == 'apply_chart':
            return self.tool('apply_visualization', type='chart', dataset_id=self.dataset_id,
                             title='Revenue by region', reason='Compare regional totals.', charts=[CHART])
        if self.name == 'filtered_chart':
            if self.step == 1:
                return self.tool('read_chart_aggregates', order='highest')
            evidence = json.loads(messages[-1]['content'])
            winner = evidence['items'][0]
            return OfflineResponse({'content': json.dumps({
                'region': winner['label'], 'total_revenue': winner['value'], 'source_rows': evidence['source_rows'],
            })})
        if self.name == 'analysis_result' and self.step == 1:
            return self.tool('run_analysis', dataset_id=self.dataset_id,
                             config={'method': 'descriptive', 'features': ['revenue']})
        if self.step == (1 if self.name == 'visible_analysis' else 2):
            prefix = 'Untrusted screen context: '
            screen = next(json.loads(m['content'][len(prefix):]) for m in messages
                          if m['role'] == 'user' and m['content'].startswith(prefix))
            job_id = (screen['visible_analysis']['job_id'] if self.name == 'visible_analysis'
                      else screen['analysis_job_ids'][0])
            return self.tool('get_analysis_result', job_id=job_id)
        analysis = json.loads(messages[-1]['content'])
        return OfflineResponse({'content': json.dumps({
            'method': analysis['method'], 'used_rows': analysis['used_rows'],
            'mean_revenue': analysis['tables'][0]['rows'][0]['mean'],
        })})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live', action='store_true', help='Contact an explicitly configured provider.')
    mode.add_argument('--self-test', action='store_true', help='Run the checks with scripted offline completions.')
    parser.add_argument('--case', action='append', choices=CASES, help='Select a case. Repeat to select multiple.')
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--timeout', type=float, default=60, help='Provider inactivity and job wait limit in seconds.')
    args = parser.parse_args()
    if args.repeat < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error('--repeat and --timeout must be positive')
    if args.live:
        settings = [os.environ.get(key, '').strip() for key in LIVE_SETTINGS]
        if not all(settings):
            parser.error('--live requires ' + ', '.join(LIVE_SETTINGS))
        try:
            url = urlsplit(settings[0])
            valid = (url.scheme in {'http', 'https'} and url.hostname
                     and url.port != 0 and url.username is None and url.password is None
                     and not url.query and not url.fragment)
        except ValueError:
            valid = False
        if not valid:
            parser.error('Use an HTTP(S) base URL without credentials, a query or a fragment.')
    else:
        settings = ['https://provider.invalid/v1', 'offline-fixture-key', 'prism-eval-fixture']

    # Set these before importing Prism. The runtime initializes paths at import.
    with TemporaryDirectory(prefix='prism-agent-quality-') as folder:
        isolated = {key: value for key, value in os.environ.items()
                    if not key.startswith(('PRISM_', 'DATA_VIZ_'))}
        isolated.update(zip(('PRISM_AI_BASE_URL', 'PRISM_AI_API_KEY', 'PRISM_AI_MODEL'), settings))
        isolated.update(DATA_VIZ_MODE='local', DATA_VIZ_DATA_DIR=folder,
                        PRISM_AI_TIMEOUT_SECONDS=str(args.timeout), PRISM_AI_HOURLY_CALL_LIMIT='100000')
        with patch.dict(os.environ, isolated, clear=True):
            results = evaluate(args)
    passed = sum(result['passed'] for result in results)
    print(json.dumps({'mode': 'live' if args.live else 'self-test', 'model': settings[2],
                      'passed': passed, 'total': len(results), 'results': results}, indent=2))
    return 0 if passed == len(results) else 1


def evaluate(args):
    sys.path.insert(0, str(BACKEND))
    import pandas as pd
    from app import agent, jobs, storage

    # Each case gets its own catalog, including its jobs and AI usage counters.
    cases = dict.fromkeys(args.case or CASES)
    scripted = OfflineProvider() if args.self_test else None
    context = patch.object(agent.requests, 'post', scripted) if scripted else nullcontext()
    root = storage.catalog_path().parent
    with context:
        results = []
        try:
            for trial in range(1, args.repeat + 1):
                for name in cases:
                    with storage.use_catalog(root / f'{name}-{trial}' / 'workspace.sqlite3'):
                        dataset = storage.save('Synthetic regional revenue', fixture(pd))
                        result = run_case(agent, jobs, name, CASES[name], dataset['id'], args.timeout, scripted)
                    results.append({'trial': trial, **result})
        finally:
            jobs.EXECUTOR.shutdown(wait=True)
            jobs.PREVIEW_EXECUTOR.shutdown(wait=True)
    return results


if __name__ == '__main__':
    sys.exit(main())
