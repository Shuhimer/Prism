"""Bounded OpenAI-compatible JSON/SSE parsing with a progress inactivity deadline."""
import json
import time

# Transport memory guard, independent of provider output-token settings.
MAX_COMPLETION_BYTES=4*1024*1024
MAX_WIRE_BYTES=32*1024*1024


def text_content(value):
    if value is None:return ''
    if isinstance(value,str):return value
    if isinstance(value,list):
        parts=[]
        for block in value:
            if not isinstance(block,dict) or block.get('type') not in {'text','output_text'} or not isinstance(block.get('text'),str):
                raise ValueError('Unsupported text content block')
            parts.append(block['text'])
        return ''.join(parts)
    raise ValueError('Invalid text content')


def normalize_message(value):
    if not isinstance(value,dict):raise ValueError('Invalid message')
    result=dict(value)
    if result.get('content') is not None:result['content']=text_content(result['content'])
    if result.get('refusal') is not None:result['refusal']=text_content(result['refusal'])
    calls=result.get('tool_calls')
    if calls is not None:
        if not isinstance(calls,list):raise ValueError('Invalid tool calls')
        for item in calls:
            if not isinstance(item,dict):raise ValueError('Invalid tool call')
            if item.get('function') is not None and not isinstance(item['function'],dict):raise ValueError('Invalid tool function')
    return result


def read_completion(response, idle_seconds, limit=MAX_COMPLETION_BYTES, *, hard_deadline=None):
    from .. import agent_runs
    run_id = agent_runs.ACTIVE.get()
    next_run_check = 0
    raw=getattr(response,'raw',None)
    # Compatible gateways sometimes omit or mislabel Content-Type. Inspect bytes.
    events=None
    def next_expiry():
        idle_expiry = time.monotonic() + idle_seconds
        return min(idle_expiry, hard_deadline) if hard_deadline is not None else idle_expiry

    expires=next_expiry()
    pending=bytearray();body=bytearray();data_lines=[]
    message={'role':'assistant','content':''};calls={};usage={};finish=None;done=False;provider_model=None
    wire_size=0;text_size=0
    def chunks():
        if raw is None:
            yield from response.iter_content(4096);return
        raw.decode_content=True
        while True:
            remaining=expires-time.monotonic()
            if remaining<=0:raise TimeoutError('AI response stalled')
            try:raw._fp.fp.raw._sock.settimeout(remaining)
            except AttributeError:pass
            chunk=raw.read1(4096)
            if not chunk:return
            yield chunk
            if raw.length_remaining==0 or raw.closed:return
    def consume(data):
        nonlocal done,finish,usage,expires,text_size,provider_model
        if data.strip()==b'[DONE]':done=True;return
        if not data.strip():return
        event=json.loads(data)
        if not isinstance(event,dict) or event.get('error'):raise ValueError('Provider stream error')
        if isinstance(event.get('model'),str):provider_model=event['model'][:200]
        if event.get('usage') is not None:
            if not isinstance(event['usage'],dict):raise ValueError('Invalid usage')
            usage=event['usage']
        choices=event.get('choices')
        if choices is None:choices=[]
        if not isinstance(choices,list):raise ValueError('Invalid choices')
        for choice in choices:
            if not isinstance(choice,dict):raise ValueError('Invalid choice')
            if choice.get('index',0)!=0:continue
            delta=choice.get('delta') if choice.get('delta') is not None else choice.get('message')
            delta={} if delta is None else normalize_message(delta)
            progress=False
            for key in ('content','reasoning_content','reasoning','refusal'):
                text=text_content(delta.get(key))
                if text:
                    message[key]=message.get(key,'')+text;text_size+=len(text.encode('utf-8'));progress=True
            tool_calls = delta.get('tool_calls') or []
            for position, item in enumerate(tool_calls):
                function=item.get('function') or {}
                if choice.get('delta') is None:
                    # Complete messages use list order and normally omit stream indexes.
                    index = position
                elif 'index' in item:
                    index = item['index']
                elif len(tool_calls) == 1 and len(calls) <= 1:
                    index = next(iter(calls), 0)
                else:
                    raise ValueError('Missing parallel tool index')
                if type(index) is not int or not 0<=index<32:raise ValueError('Invalid tool index')
                call=calls.setdefault(index,{'id':'','type':'function','function':{'name':'','arguments':''}})
                for key,value,target in [('id',item.get('id'),call),('name',function.get('name'),call['function']),('arguments',function.get('arguments'),call['function'])]:
                    if value:
                        if not isinstance(value,str):raise ValueError('Invalid tool fragment')
                        # Some compatible servers repeat stable IDs/names in each delta.
                        if key!='arguments' and value==target[key]:continue
                        target[key]+=value;text_size+=len(value.encode('utf-8'));progress=True
            if text_size>limit:raise ValueError('Provider response exceeds limit')
            if progress:expires=next_expiry()
            if choice.get('finish_reason'):finish=choice['finish_reason']
    def line(value):
        nonlocal data_lines
        value=value.rstrip(b'\r').removeprefix(b'\xef\xbb\xbf')
        if not value:
            if data_lines:consume(b'\n'.join(data_lines));data_lines=[]
        elif value.startswith(b'data:'):data_lines.append(value[5:].lstrip(b' '))
        if sum(map(len,data_lines))>limit:raise ValueError('Provider event exceeds limit')
    for chunk in chunks():
        now = time.monotonic()
        if run_id and now >= next_run_check:
            # A long stream may never reach the next tool boundary. Read only
            # the run state here; full asset authorization occurs at tool entry.
            agent_runs.check_stream_current(run_id)
            next_run_check = now + 1
        if now>=expires:raise TimeoutError('AI response stalled')
        wire_size+=len(chunk)
        if wire_size>min(limit*64,MAX_WIRE_BYTES):raise ValueError('Provider response exceeds limit')
        pending.extend(chunk)
        if events is None:
            if len(pending)>limit:raise ValueError('Provider response exceeds limit')
            probe=bytes(pending).lstrip(b'\xef\xbb\xbf \t\r\n')
            if not probe:continue
            if probe.startswith((b'{',b'[')):events=False
            elif probe.startswith((b'data:',b':',b'event:',b'id:',b'retry:')):events=True
            elif len(probe)<8:continue
            else:raise ValueError('Provider response is not JSON or SSE')
        if not events:
            body.extend(pending);pending.clear()
            if len(body)>limit:raise ValueError('Provider response exceeds limit')
            expires=next_expiry();continue
        while b'\n' in pending:
            value,_,rest=pending.partition(b'\n');pending=bytearray(rest)
            line(value)
            if done:break
        if len(pending)>limit:raise ValueError('Provider event exceeds limit')
        if done:break
    if events is False:
        value=json.loads(body)
        if not isinstance(value,dict) or not isinstance(value.get('choices'),list):raise ValueError('Invalid completion')
        for choice in value['choices']:
            if not isinstance(choice,dict):raise ValueError('Invalid choice')
            for field in ('message','delta'):
                if field in choice:choice[field]=normalize_message(choice[field])
        return value
    if pending:line(bytes(pending))
    if data_lines:consume(b'\n'.join(data_lines))
    if not done and not finish:raise ValueError('Incomplete provider stream')
    if calls:message['tool_calls']=[calls[i] for i in sorted(calls)]
    return {'choices':[{'message':message,'finish_reason':finish}],'usage':usage,'model':provider_model}
