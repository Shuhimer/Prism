"""OpenAI-compatible SSE assembly with a response-progress inactivity deadline."""
import json
import time


def read_completion(response, idle_seconds, limit=512_000):
    raw = getattr(response, 'raw', None)
    events = 'text/event-stream' in getattr(response, 'headers', {}).get('Content-Type', '').lower()
    expires = time.monotonic() + idle_seconds
    body = bytearray()
    pending = bytearray()
    message = {'role': 'assistant', 'content': ''}
    calls = {}
    usage = {}
    finish = None
    done = False
    wire_size = 0
    text_size = 0
    def chunks():
        if raw is None:
            yield from response.iter_content(4096)
            return
        raw.decode_content = True
        while True:
            remaining = expires - time.monotonic()
            if remaining <= 0: raise TimeoutError('AI response stalled')
            try: raw._fp.fp.raw._sock.settimeout(remaining)
            except AttributeError: pass  # The final buffered chunk may already have closed its socket.
            chunk = raw.read1(4096)
            if not chunk: return
            yield chunk
            if raw.length_remaining == 0 or raw.closed: return
    for chunk in chunks():
        if time.monotonic() >= expires: raise TimeoutError('AI response stalled')
        wire_size += len(chunk)
        if wire_size > limit * (64 if events else 1): raise ValueError('Provider response exceeds limit')
        if not events:
            body.extend(chunk)
            expires = time.monotonic() + idle_seconds
            continue
        pending.extend(chunk)
        while b'\n' in pending:
            line, _, remainder = pending.partition(b'\n'); pending = bytearray(remainder)
            if len(line) > limit: raise ValueError('Provider event exceeds limit')
            line = line.rstrip(b'\r')
            if not line.startswith(b'data:'): continue
            data = line[5:].strip()
            if data == b'[DONE]': done = True; break
            if not data: continue
            event = json.loads(data)
            if event.get('error'): raise ValueError('Provider stream error')
            if event.get('usage'): usage = event['usage']
            for choice in event.get('choices', []):
                if choice.get('index', 0) != 0: continue
                delta = choice.get('delta') or {}
                progress = False
                for key in ('content', 'reasoning_content', 'reasoning'):
                    text = delta.get(key)
                    if text:
                        if not isinstance(text, str): raise ValueError('Invalid stream text')
                        message[key] = message.get(key, '') + text; text_size += len(text.encode('utf-8')); progress = True
                for item in delta.get('tool_calls') or []:
                    index = item.get('index', 0)
                    if not isinstance(index, int) or not 0 <= index < 32: raise ValueError('Invalid tool index')
                    call = calls.setdefault(index, {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                    if item.get('id'): call['id'] += item['id']; text_size += len(item['id'].encode('utf-8')); progress = True
                    for key in ('name', 'arguments'):
                        part = (item.get('function') or {}).get(key)
                        if part: call['function'][key] += part; text_size += len(part.encode('utf-8')); progress = True
                if text_size > limit: raise ValueError('Provider response exceeds limit')
                if progress: expires = time.monotonic() + idle_seconds
                if choice.get('finish_reason'): finish = choice['finish_reason']
        if len(pending) > limit: raise ValueError('Provider event exceeds limit')
        if done: break
    if not events: return json.loads(body)
    if not done and not finish: raise ValueError('Incomplete provider stream')
    if calls: message['tool_calls'] = [calls[index] for index in sorted(calls)]
    return {'choices': [{'message': message, 'finish_reason': finish}], 'usage': usage}
