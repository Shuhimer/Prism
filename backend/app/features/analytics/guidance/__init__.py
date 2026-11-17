"""Purpose and study-design guidance shared by the UI and assistant.

This is a bounded decision aid, not a data-dependent model selector. It never
reads a dataset, interprets a normality p-value or submits an analysis job.
"""
from copy import deepcopy
import json
from pathlib import Path

_SPEC = json.loads((Path(__file__).parent / 'catalog.json').read_text())
MAX_ANSWERS = 12


def validate_specification(methods=None):
    """Reject dangling/cyclic paths and non-executable recommendation IDs."""
    nodes = _SPEC['nodes']
    visited = set()

    def visit(identifier, ancestors):
        if identifier not in nodes:
            raise ValueError(f'Unknown guidance destination: {identifier}')
        if identifier in ancestors or len(ancestors) > MAX_ANSWERS:
            raise ValueError('Guidance paths must be acyclic and bounded.')
        node = nodes[identifier]
        visited.add(identifier)
        if node['kind'] == 'question':
            values = [option['value'] for option in node['options']]
            if not values or len(set(values)) != len(values):
                raise ValueError('Guidance question options must be unique and nonempty.')
            for option in node['options']:
                visit(option['next'], ancestors | {identifier})
        elif node['kind'] == 'result':
            if node['status'] not in {'ready', 'clarify'}:
                raise ValueError('Invalid guidance result status.')
            if methods is not None and any(item['method'] not in methods for item in node['recommendations']):
                raise ValueError('Guidance may recommend executable analysis methods only.')
        else:
            raise ValueError('Unknown guidance node kind.')

    visit(_SPEC['start'], set())
    if visited != set(nodes):
        raise ValueError('Every guidance node must be reachable from the start.')


validate_specification()


def specification():
    """Return a caller-owned copy; catalog consumers cannot alter later guidance."""
    return deepcopy(_SPEC)


def guide(answers=None):
    """Resolve only an explicit answer path. Unreachable/stale answers are errors.

    A caller editing an earlier answer must discard its descendant answers.
    Returned recommendations remain subject to the normal input preflight.
    """
    if answers is None:
        answers = {}
    if not isinstance(answers, dict) or len(answers) > MAX_ANSWERS:
        raise ValueError(f'Provide an answer object with at most {MAX_ANSWERS} questions.')
    for identifier, value in answers.items():
        if not isinstance(identifier, str) or not isinstance(value, str):
            raise ValueError('Guidance question IDs and option values must be strings.')
        node = _SPEC['nodes'].get(identifier)
        if node is None or node['kind'] != 'question':
            raise ValueError(f'Unknown guidance question: {identifier[:80]}')
        if value not in {option['value'] for option in node['options']}:
            raise ValueError(f'Choose one of the returned options for {identifier}.')

    identifier = _SPEC['start']
    path = []
    used = {}
    for _ in range(MAX_ANSWERS + 1):
        node = _SPEC['nodes'][identifier]
        if node['kind'] != 'question' or identifier not in answers:
            break
        value = answers[identifier]
        option = next(option for option in node['options'] if option['value'] == value)
        path.append({'node_id': identifier, 'title': node['title'], 'value': value, 'label': option['label']})
        used[identifier] = value
        identifier = option['next']
    else:
        raise ValueError('Guidance path exceeds the supported question limit.')
    if set(answers) != set(used):
        raise ValueError('Answer only questions on the active path; discard later answers when changing an earlier choice.')

    response = {'version': _SPEC['version'], 'node_id': identifier,
                'status': 'question' if node['kind'] == 'question' else node['status'],
                'path': path, 'answers': used, 'title': node['title'],
                'recommendations': [], 'checks': [], 'next_steps': []}
    if node['kind'] == 'question':
        response['question'] = deepcopy(node)
    else:
        response.update({key: deepcopy(node[key]) for key in ('recommendations', 'checks', 'next_steps')})
    return response
