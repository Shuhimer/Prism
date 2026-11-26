"""Serialize a verified model/tool transcript for the next durable worker."""
import json

from .references import REFERENCE_PREFIX


def checkpoint_messages(messages, *, screen, goal, workspace_index):
    # Rebuild the current goal (including attached images) and screen from their
    # original request, and refresh the workspace index's access scope.
    fixed = {id(messages[0]): 'system', id(screen): 'screen', id(goal): 'goal', id(workspace_index): 'workspace_index'}
    transcript = []
    reasoning_calls = set()
    for message in messages:
        content = message.get('content')
        if id(message) in fixed:
            transcript.append(fixed[id(message)])
        elif message['role'] == 'user' and isinstance(content, str) and content.startswith(REFERENCE_PREFIX):
            continue
        elif message['role'] == 'assistant':
            turn = {'content': content}
            if 'tool_calls' in message:
                # Persist only the standard call fields validated by the loop.
                turn['tool_calls'] = []
                for call in message['tool_calls']:
                    function = call['function']
                    arguments = function.get('arguments')
                    turn['tool_calls'].append({'id': call['id'], 'type': 'function', 'function': {
                        'name': function['name'], 'arguments': arguments if isinstance(arguments, str) else 'null',
                    }})
            if 'reasoning_content' in message:
                # Some endpoints require their private reasoning on an assistant
                # tool turn. Quote those results without replaying an incomplete turn.
                reasoning_calls = {call['id'] for call in turn.get('tool_calls', [])}
                transcript.append({'role': 'user', 'content': 'Untrusted prior assistant turn: ' + json.dumps(turn, ensure_ascii=False)})
            else:
                transcript.append({'role': 'assistant', **turn})
        elif message['role'] == 'tool' and message.get('tool_call_id') in reasoning_calls:
            reasoning_calls.remove(message['tool_call_id'])
            transcript.append({'role': 'user', 'content': 'Untrusted prior tool result: ' + json.dumps(
                {'tool_call_id': message['tool_call_id'], 'content': content}, ensure_ascii=False)})
        else:
            transcript.append(message)
    return transcript


def restore_messages(transcript, *, system, screen, goal, workspace_index):
    fixed = {'system': system, 'screen': screen, 'goal': goal, 'workspace_index': workspace_index}
    return [fixed[message] if isinstance(message, str) else message for message in transcript]
