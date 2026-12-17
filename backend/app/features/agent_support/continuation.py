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


def build_checkpoint(*, phase, handoff, messages, current_screen, current_goal,
                     workspace_index, window_tools, action_retry, output_retries,
                     tool_rejected, last_safe_reply, prompt_receipts):
    """Keep terminal handoffs compact and resumable turns wire-compatible."""
    from .tool_window import SELECT

    value = {'phase': phase, 'handoff': handoff}
    if not handoff or handoff.get('continuation'):
        value.update(
            messages=checkpoint_messages(messages, screen=current_screen, goal=current_goal, workspace_index=workspace_index),
            selected_tools=[schema['function']['name'] for schema in window_tools.schemas
                            if schema['function']['name'] != SELECT] if window_tools.on_demand else [],
            action_retry=action_retry, output_retries=output_retries, tool_rejected=tool_rejected,
            **{key: last_safe_reply[key] for key in ('proposals', 'analysis_jobs', 'provider_model', 'progress')},
            trace=last_safe_reply['tools'], prompt_receipts=prompt_receipts,
        )
    return value
