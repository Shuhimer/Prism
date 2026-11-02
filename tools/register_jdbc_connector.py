"""Prepare an admin-controlled JDBC connector manifest (no credentials stored)."""
import argparse
import json
import os
import re
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--manifest',required=True,type=Path,help='JSON manifest to mount as PRISM_EXTERNAL_CONNECTORS')
parser.add_argument('--driver-dir',required=True,type=Path,help='Directory mounted read-only on API and workers')
parser.add_argument('--alias',required=True)
parser.add_argument('--jar',required=True)
parser.add_argument('--driver-class',required=True)
parser.add_argument('--jdbc-url-env',required=True)
parser.add_argument('--username-env',required=True)
parser.add_argument('--password-env',required=True)
parser.add_argument('--table',action='append',required=True)
parser.add_argument('--workspace',action='append',required=True)
args=parser.parse_args()
if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}',args.alias):parser.error('Invalid alias')
if not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+',args.driver_class):parser.error('Invalid driver class')
if any(not re.fullmatch(r'PRISM_[A-Z0-9_]+',name) for name in (args.jdbc_url_env,args.username_env,args.password_env)):parser.error('Use PRISM_ secret environment variable names')
root=args.driver_dir.resolve();jar=(root/args.jar).resolve()
if not jar.is_relative_to(root) or not jar.is_file() or jar.suffix.lower()!='.jar':parser.error('The JAR must already exist in the mounted driver directory')
if any(len(table.split('.'))!=2 or any(not part for part in table.split('.')) for table in args.table):parser.error('Use schema.table for every allowed table')
manifest={}
if args.manifest.exists():manifest=json.loads(args.manifest.read_text())
if not isinstance(manifest,dict):parser.error('Manifest must be a JSON object')
if args.alias in manifest:parser.error('Alias already registered; use a new alias or edit the administrator manifest')
manifest[args.alias]={'kind':'jdbc','jar':jar.name,'driver_class':args.driver_class,'jdbc_url_env':args.jdbc_url_env,'username_env':args.username_env,'password_env':args.password_env,'tables':sorted(set(args.table)),'workspaces':sorted(set(args.workspace))}
args.manifest.parent.mkdir(parents=True,exist_ok=True)
fd=os.open(args.manifest,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
with os.fdopen(fd,'w') as file:json.dump(manifest,file,indent=2);file.write('\n')
os.chmod(args.manifest,0o600)
print(f'Registered {args.alias} in {args.manifest}; deploy the manifest and mounted JAR to API and workers.')
