import { IconAction } from './features/inputs/IconAction';
import { t, tx } from './i18n';
import { useEffect, useState } from 'react';
import { api, number, post } from './api';
import type { Dataset, DatasetInfo } from './types';

type SavedModel = { id: string; name: string; method: string; features: string[]; created_at: string; output_dataset_id: string; source_snapshot_dataset_id: string; inference_supported: boolean; training: { mode: string; used_rows: number; population_rows: number } };
export function ModelLibrary({ datasets, selectedId, open }: { datasets: DatasetInfo[]; selectedId: string; open: (dataset: Dataset) => Promise<void> }) {
  const [models, setModels] = useState<SavedModel[]>([]);
  const [source, setSource] = useState(selectedId || datasets[0]?.id || '');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  useEffect(() => { if (!source && datasets[0]) setSource(datasets[0].id); }, [datasets, source]);
  useEffect(() => {
    const controller = new AbortController();
    api<SavedModel[]>(`/models?limit=20&offset=${offset}`, { signal: controller.signal }).then(setModels).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [offset, version]);
  async function predict(model: SavedModel) {
    setBusy(model.id); setError('');
    try { await open(await api<Dataset>(`/models/${model.id}/predict`, post({ dataset_id: source }))); }
    catch (e) { setError(e instanceof Error ? e.message : t("추론 실패")); }
    finally { setBusy(''); }
  }
  async function show(id: string) {
    try { await open(await api<Dataset>(`/datasets/${id}`)); }
    catch (e) { setError(e instanceof Error ? e.message : t("결과 열기 실패")); }
  }
  return <section className="panel" style={{ padding: 20, gridColumn: '1 / -1' }} aria-label={t("저장된 모델")}>
    <div className="section-heading"><h2>{t("저장된 모델 · 새 데이터 추론")}</h2><IconAction label={t("모델 새로고침")} icon="refresh" onClick={() => setVersion(v => v + 1)}/></div>
    <p className="small-note">{t("통계·마이닝에서 모델 보관을 켜고 실행하세요. 결과 전체 행을 차트·Join·대시보드로 연결할 수 있습니다. 새 데이터에는 학습 변수와 같은 이름의 수치형 컬럼이 필요합니다.")}</p>
    <label className="field"><span>{t("추론할 데이터셋")}</span><select aria-label={t("추론할 데이터셋")} value={source} disabled={!!busy} onChange={e => setSource(e.target.value)}>{datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
    {error && <p role="alert">{error}</p>}
    {!models.length && <p className="small-note">{t("아직 저장된 모델이 없습니다.")}</p>}
    {models.map(model => <div className="panel" key={model.id} style={{ padding: 14, marginTop: 12 }}>
      <strong>{model.name}</strong><p className="small-note">{tx("{0} · {1} / {2}행 · {3}",[model.training.mode === 'sample' ? t("표본 학습") : t("전체 유효 행 학습"),number(model.training.used_rows),number(model.training.population_rows),model.features.join(', ')])}</p>
      <div className="button-row"><button className="button" onClick={() => show(model.output_dataset_id)}>{t("학습 데이터 전체 결과 열기")}</button><button className="button primary" disabled={!source || !!busy || !model.inference_supported} onClick={() => predict(model)}>{busy === model.id ? t("추론 중…") : t("새 데이터로 추론")}</button>{!model.inference_supported && <span className="small-note">{t("DBSCAN은 새 데이터 추론을 정의하지 않습니다.")}</span>}</div>
    </div>)}
    <div className="button-row" style={{ marginTop: 12 }}><IconAction label={t("모델 이전")} icon="previous" disabled={offset === 0} onClick={() => setOffset(v => Math.max(0, v - 20))}/><IconAction label={t("모델 다음")} icon="next" disabled={models.length < 20} onClick={() => setOffset(v => v + 20)}/></div>
  </section>;
}
