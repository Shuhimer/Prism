"""Allowlisted CI diagnostics only; never archive runtime configuration or keys."""
import argparse
import json
import os
from release_evidence import smoke_record
from pathlib import Path
import re
import shutil


def sanitize(text):
    text=re.sub(r'(?i)\b(?:postgres(?:ql)?|amqps?|https?)://[^\s<>\"\']+', '[redacted endpoint]',text)
    lines=[]
    for line in text.splitlines():
        if re.search(r'(?i)(authorization|bearer\s|password|secret|access.key|private.key|api[_ .-]?key|token|credential|dsn|eyJ[a-zA-Z0-9_-]+\.)',line):
            lines.append('[redacted sensitive diagnostic]')
        else:lines.append(line)
    return '\n'.join(lines)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path('.tools/cluster-raw'))
    parser.add_argument('--output',type=Path,default=Path('.tools/acceptance/cluster'))
    parser.add_argument('--junit',type=Path,default=Path('.tools/cluster-junit.xml'))
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    smoke = Path('.cluster-local/image-smoke.json')
    if smoke.is_file() and not smoke.is_symlink() and os.environ.get('GITHUB_SHA'):
        raw = json.loads(smoke.read_text())
        record = smoke_record(raw, os.environ['GITHUB_SHA'], raw['image_id'])
        (args.output / 'image-smoke.json').write_text(json.dumps(record, indent=2) + '\n')
    for p in sorted(args.source.rglob('*')):
        if p.is_symlink() or not p.is_file() or p.stat().st_size>5*1024*1024:continue
        if p.suffix not in {'.log','.png'}:continue
        target=args.output/p.relative_to(args.source);target.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix=='.png':shutil.copyfile(p,target)
        else:target.write_text(sanitize(p.read_text(errors='replace')))
    for junit in [args.junit,Path('.tools/acceptance/metric-postgres.xml')]:
        if not junit.exists():continue
        # XML tags remain intact; sanitize text/attributes rather than dropping XML lines.
        from xml.etree import ElementTree as ET
        tree=ET.parse(junit)
        for node in tree.iter():
            if node.text:node.text=sanitize(node.text)
            for key,value in node.attrib.items():node.set(key,sanitize(value).strip())
        tree.write(args.output/('junit.xml' if junit==args.junit else 'metric-postgres.xml'),encoding='utf-8',xml_declaration=True)


if __name__=='__main__':main()
