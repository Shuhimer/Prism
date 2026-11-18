import { IconAction } from './features/inputs/IconAction';
import {modelInputIssues} from './features/analytics/modelInputs';
import { t, tx } from './i18n';
import { useEffect, useRef, useState } from 'react';
import { api, number, post } from './api';
import { SelectField } from './components';
import type { Dataset, DatasetInfo } from './types';

type SavedModel = { id: string; name: string; method: string; features: string[]; created_at: string; output_dataset_id: string; source_snapshot_dataset_id: string; inference_supported: boolean; training: { mode: string; used_rows: number; population_rows: number } };
export function ModelLibrary({ datasets, selectedId, open }: { datasets: DatasetInfo[]; selectedId: string; open: (dataset: Dataset) => Promise<void> }) {
  const [models, setModels] = useState<SavedModel[]>([]);
  const [source, setSource] = useState(selectedId || datasets[0]?.id || '');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [loading,setLoading]=useState(true);
  const [schema,setSchema]=useState<Pick<Dataset,'id'|'columns'|'rows'>|null>(null);
  const [schemaError,setSchemaError]=useState('');
  const sourceInfo=datasets.find(dataset=>dataset.id===source);
  const sourceVersion=JSON.stringify([sourceInfo?.created_at,sourceInfo?.rows,sourceInfo?.column_count,sourceInfo?.managed_source?.current_version_id]);
  const hasModels = models.length > 0;
  useEffect(()=>{
    setSchema(null);setSchemaError('');if(!source || !hasModels)return;
    const controller=new AbortController();
    api<Pick<Dataset,'id'|'columns'|'rows'>>(`/datasets/${encodeURIComponent(source)}/schema`,{signal:controller.signal})
      .then(value=>{if(!controller.signal.aborted)setSchema(value);})
      .catch(reason=>{if(!controller.signal.aborted)setSchemaError(reason instanceof Error?reason.message:String(reason));});
    return()=>controller.abort();
  },[source,sourceVersion,version,hasModels]);
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  useEffect(() => { if (!datasets.some(d=>d.id===source)) setSource(datasets.find(d=>d.id===selectedId)?.id||datasets[0]?.id||''); }, [datasets, source, selectedId]);
  useEffect(() => {
    const controller = new AbortController();setLoading(true);setError('');
    api<SavedModel[]>(`/models?limit=20&offset=${offset}`, { signal: controller.signal }).then(setModels).catch(e => { if (!controller.signal.aborted) setError(e.message); }).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return () => controller.abort();
  }, [offset, version]);
  async function run(id:string,load:(signal:AbortSignal)=>Promise<Dataset>) {
    if(pending.current)return;
    const controller=new AbortController();pending.current=controller;setBusy(id);setError('');
    try { const dataset=await load(controller.signal);if(!controller.signal.aborted)await open(dataset); }
    catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t("결과 열기 실패"));}
    finally{if(pending.current===controller){pending.current=null;if(!controller.signal.aborted)setBusy('');}}
  }
  const compatible=(model:SavedModel)=>{
    if(!schema||schema.id!==source||schema.rows===0)return false;
    const issues=modelInputIssues(model.features,schema.columns);
    return !issues.missing.length&&!issues.nonnumeric.length;
  };
  const predict=(model:SavedModel)=>{if(!compatible(model))return;return run(model.id,signal=>api<Dataset>(`/models/${model.id}/predict`,{...post({dataset_id:source}),signal}));};
  const show=(model:SavedModel)=>run('open:'+model.id,signal=>api<Dataset>(`/datasets/${model.output_dataset_id}`,{signal}));
  return <section className="panel" style={{ padding: 20, gridColumn: '1 / -1' }} aria-label={t("저장된 모델")}>
    <div className="section-heading"><h2>{t("저장된 모델 · 새 데이터 추론")}</h2><IconAction label={t("모델 새로고침")} icon="refresh" disabled={loading||!!busy} onClick={() => setVersion(v => v + 1)}/></div>
    {hasModels&&<>
    <p className="small-note">{t("통계·마이닝에서 모델 보관을 켜고 실행하세요. 결과 전체 행을 차트·Join·대시보드로 연결할 수 있습니다. 새 데이터에는 학습 변수와 같은 이름의 수치형 컬럼이 필요합니다.")}</p>
    <SelectField searchable label={t("추론할 데이터셋")} value={source} disabled={!!busy} options={datasets.map(d=>({value:d.id,label:d.name}))} onChange={setSource}/>

    {source&&(!schema||schema.id!==source)&&!schemaError&&<p role="status" className="small-note">{t('Checking predictor columns…')}</p>}
    {schema?.id===source&&schema.rows===0&&<p role="status" className="small-note">{t('데이터 행이 없습니다.')}</p>}
    {schemaError&&<p role="alert">{schemaError}<button type="button" className="text-button" onClick={()=>setVersion(value=>value+1)}>{t('다시 조회')}</button></p>}
    </>}
    {error && <p role="alert">{error}</p>}
    {loading&&<p role="status">{t("불러오는 중")}</p>}
    {!loading&&!error&&!models.length && <p className="small-note">{t("아직 저장된 모델이 없습니다.")}</p>}
    {models.map(model => {const issues=schema?.id===source?modelInputIssues(model.features,schema.columns):null;return <div className="panel" key={model.id} style={{ padding: 14, marginTop: 12 }}>
      <strong>{model.name}</strong><p className="small-note">{tx("{0} · {1} / {2}행 · {3}",[model.training.mode === 'sample' ? t("표본 학습") : t("전체 유효 행 학습"),number(model.training.used_rows),number(model.training.population_rows),model.features.slice(0,8).join(', ')+(model.features.length>8?` … (+${model.features.length-8})`:'')])}</p>
      {model.features.length>8&&<details><summary>{t("전체 변수")}</summary><p style={{overflowWrap:'anywhere'}}>{model.features.join(', ')}</p></details>}
      <div className="button-row"><button className="button" disabled={!!busy} onClick={() => show(model)}>{t("학습 데이터 전체 결과 열기")}</button><button className="button primary" disabled={!source || !!busy || !model.inference_supported||!compatible(model)} onClick={() => predict(model)}>{busy === model.id ? t("추론 중…") : t("새 데이터로 추론")}</button>{!model.inference_supported && <span className="small-note">{t("DBSCAN은 새 데이터 추론을 정의하지 않습니다.")}</span>}</div>
      {model.inference_supported&&issues&&(['missing','nonnumeric'] as const).map(kind=>issues[kind].length>0&&<div className="small-note" key={kind} style={{overflowWrap:'anywhere'}}>{t(kind==='missing'?'Missing predictors':'Nonnumeric predictors')}: {issues[kind].slice(0,6).join(', ')}{issues[kind].length>6&&<details><summary>+{issues[kind].length-6}</summary>{issues[kind].slice(6).join(', ')}</details>}</div>)}
    </div>;})}
    {(offset>0||models.length===20)&&<div className="button-row" style={{ marginTop: 12 }}><IconAction label={t("모델 이전")} icon="previous" disabled={offset === 0||loading||!!busy} onClick={() => setOffset(v => Math.max(0, v - 20))}/><IconAction label={t("모델 다음")} icon="next" disabled={models.length < 20||loading||!!busy} onClick={() => setOffset(v => v + 20)}/></div>}
  </section>;
}
