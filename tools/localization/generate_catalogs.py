"""Offline development tool, never a runtime dependency. MIT M2M100/CT2 weights.
Requires ctranslate2, sentencepiece. Model path must contain the downloaded model.
Output catalogs are reviewed/overridden via core_translations.py and committed.
"""
import argparse,json,re,time
from pathlib import Path
import ctranslate2,sentencepiece as sp
from core_translations import OVERRIDES,LANGS
parser=argparse.ArgumentParser();parser.add_argument('--model',required=True);parser.add_argument('--languages',nargs='+',default=LANGS);parser.add_argument('--threads',type=int,default=4);parser.add_argument('--refresh-reviewed',action='store_true',help='Retranslate English terminology overrides in other languages');args=parser.parse_args()
root=Path(__file__).resolve().parents[2];folder=root/'frontend/src/locales';keys=list(json.loads((folder/'ko.json').read_text()))
translator=ctranslate2.Translator(args.model,device='cpu',compute_type='int8',intra_threads=args.threads,inter_threads=1)
tokenizer=sp.SentencePieceProcessor(model_file=args.model+'/sentencepiece.bpe.model')
pattern=re.compile(r'\{(\d+)\}')
def replace_params(key):return pattern.sub(lambda m:str(8712300+int(m[1])),key)
def restore_params(text,key):
 for index in pattern.findall(key):
  number=str(8712300+int(index));needle=r'[\s,.\u00a0\u202f]*'.join(number)
  text=re.sub(needle,'{'+index+'}',text)
 return text

GLOSSARY={'산점도':'scatter plot','상자그림':'box plot','결측값':'missing values','전처리':'data preparation','표준편차':'standard deviation','대시보드':'dashboard','워크스페이스':'workspace','컬럼':'column','데이터셋':'dataset','분위수':'quantile','회귀':'regression','검정':'statistical test','워크플로':'workflow','가상 피벗':'virtual pivot','이상치':'outlier','군집':'cluster','신뢰구간':'confidence interval','다중공선성':'multicollinearity'}
def prepare(text):
 for key,value in sorted(GLOSSARY.items(),key=lambda item:-len(item[0])):text=text.replace(key,value)
 return re.sub(r'(\{\d+\})\s*(개|건|명|행)',lambda m:m[1]+' '+{'개':'items','건':'records','명':'people','행':'rows'}[m[2]],text)
def save(path,values):
 temp=path.with_suffix('.tmp');temp.write_text(json.dumps(values,ensure_ascii=False,indent=2)+'\n');temp.replace(path)
def batch(texts,source,target):
 inputs=[['__'+source+'__']+tokenizer.encode(text,out_type=str)+['</s>'] for text in texts]
 result=translator.translate_batch(inputs,target_prefix=[['__'+target+'__']]*len(texts),beam_size=2,max_decoding_length=256,max_input_length=512,repetition_penalty=1.1)
 return [tokenizer.decode(item.hypotheses[0][1:]).strip() for item in result]
for lang in args.languages:
 target='zh' if lang=='zh-CN' else lang;path=folder/(lang+'.json');values=json.loads(path.read_text()) if path.exists() else {}
 if args.refresh_reviewed and lang!='en':
  for key in OVERRIDES['en']:values.pop(key,None)
 overrides=OVERRIDES[lang];values.update({key:value for key,value in overrides.items() if key in keys})
 english=json.loads((folder/'en.json').read_text()) if lang!='en' and (folder/'en.json').exists() else None
 pending=[key for key in sorted(keys,key=len) if key not in values];started=time.monotonic()
 for start in range(0,len(pending),24):
  block=pending[start:start+24];source='en' if english else 'ko';texts=[english.get(k,k) if english else prepare(k) for k in block]
  results=batch([replace_params(k) for k in texts],source,target)
  for key,text,value in zip(block,texts,results):
   value=restore_params(value,key)
   if sorted(pattern.findall(value))!=sorted(pattern.findall(key)):
    # Translate separated fixed segments when the model loses/reorders a sentinel.
    segments=re.split(r'(\{\d+\})',text);fixed=[s for s in segments if s.strip() and not pattern.fullmatch(s)]
    translated=iter(batch(fixed,source,target)) if fixed else iter([])
    value=''.join(s if pattern.fullmatch(s) else (' '+next(translated)+' ') if s.strip() else s for s in segments).strip()
   if not value:value=text
   if lang=='en':
    value=value.replace('data set','dataset').replace('Data set','Dataset').replace('workplace','workspace').replace('Workplace','Workspace')
   values[key]=value
  save(path,values)
  print(lang,min(start+24,len(pending)),'/',len(pending),'seconds',round(time.monotonic()-started),flush=True)
 values.update({key:value for key,value in overrides.items() if key in keys});save(path,{k:values[k] for k in keys})
