"""Validate the recorded debate and tabulate the agents' own ballots, without ranking synthesis."""
from pathlib import Path
import collections
import hashlib
import json
import re

root=Path(__file__).resolve().parent
roles=['product','ux','data','performance','security','sre','statistics','ml','ai','delivery']
candidates=[f'F{i:02d}' for i in range(15)]
records=[]
for round_number in range(1,11):
    snapshot=(root/f'round-{round_number:02d}.md').read_text()
    for role in roles:
        path=root/f'r{round_number:02d}_{role}.md'
        content=path.read_text()
        assert content.strip() and content in snapshot,(path.name,'missing contribution in round snapshot')
        references=[other for other in roles if other!=role and re.search(r'(?<![a-z])'+other+r'(?![a-z])',content,re.I)]
        if round_number>1:assert len(references)>=2,(path.name,'fewer than two named peer perspectives')
        records.append({'round':round_number,'role':role,'file':path.name,'sha256':hashlib.sha256(content.encode()).hexdigest(),'peer_references':references})
counts={candidate:{'support':0,'conditional':0,'defer':0,'oppose':0,'top6_mentions':0,'phases':{'now':0,'next':0,'later':0}} for candidate in candidates}
orders=collections.Counter()
for role in roles:
    ballot=json.loads((root/f'votes_{role}.json').read_text())
    assert ballot['role']==role and ballot['round']==10
    assert len(ballot['top6'])==6 and len(set(ballot['top6']))==6
    assert set(ballot['top6'])<=set(candidates)
    assert len(ballot['votes'])==15 and {v['id'] for v in ballot['votes']}==set(candidates)
    assert ballot['pilot_order'] in ['A_first','B_first','depends_on_evidence','parallel_if_capacity']
    orders[ballot['pilot_order']]+=1
    for item in ballot['votes']:
        assert item['position'] in ['support','conditional','defer','oppose']
        assert item['phase'] in ['now','next','later'] and item['condition'].strip()
        counts[item['id']][item['position']]+=1
        counts[item['id']]['phases'][item['phase']]+=1
    for candidate in ballot['top6']:counts[candidate]['top6_mentions']+=1
    assert ballot['dissent'].strip() and ballot['changed_position'].strip()
report={'baseline_commit':'4fc7183a8b63270c72af0ab5f2f6c49fb626a096','model':'gpt-6.1-sol','reasoning_effort':'medium','agents':roles,'rounds':10,'contributions':records,'ballots':10,'candidate_votes':counts,'pilot_order_votes':dict(orders),'interpretation':'Votes concern the scopes and conditions in each ballot, not unrestricted implementation or production approval. Top6 mentions are frequency, not an ROI score.'}
(root/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(f'Validated {len(roles)} roles × 10 rounds = {len(records)} contributions; 10 ballots × 15 candidates = 150 votes.')
for candidate,value in counts.items():print(candidate,json.dumps(value))
print('Pilot order:',dict(orders))
