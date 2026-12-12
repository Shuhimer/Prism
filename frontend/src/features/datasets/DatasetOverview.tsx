import {useMemo} from 'react';
import {Database} from 'lucide-react';
import {sourceStatus} from '../../managedSources';
import {number} from '../../api';
import {t, tx} from '../../i18n';
import type {Dataset} from '../../types';
import {HelpTip} from '../inputs/HelpTip';
import {missingCellSummary} from './explorationMetadata';

export function DatasetOverview({dataset, onInspectMissing, compact=false}: {dataset: Dataset; onInspectMissing: () => void; compact?:boolean}) {
  const quality = useMemo(() => missingCellSummary(dataset), [dataset]);
  const sourceLabel = dataset.managed_source ? sourceStatus(dataset.managed_source)
    : dataset.classification === 'derived' ? t('Derived') : dataset.classification === 'source' ? t('Source') : '';
  return <section className={compact?'overview dataset-overview compact':'overview dataset-overview'} aria-label={t('선택한 데이터')}>
    <div className="overview-source">
      <span className="overview-icon"><Database size={20} aria-hidden="true"/></span>
      <div><span className="tiny-label">{t('선택한 데이터')}</span><strong title={dataset.name}>{dataset.name}</strong>
        {sourceLabel && <span className="dataset-status">{sourceLabel}</span>}
      </div>
    </div>
    <div className="overview-stat"><span>{t('전체 행')}</span><strong>{number(dataset.rows)}</strong></div>
    <div className="overview-stat"><span>{t('컬럼')}</span><strong>{number(dataset.columns.length)}</strong></div>
    <div className="overview-stat dataset-missing-stat">
      <span>{t('Missing cells')}{quality && <HelpTip label={t('데이터 완전성')}>{tx('Non-missing cells: {0} of {1} ({2}%).', [
        number(quality.total-quality.cells), number(quality.total), number(Number((100*(quality.total-quality.cells)/quality.total).toFixed(2))),
      ])}</HelpTip>}</span>
      <strong>{quality ? number(quality.cells) : '—'}
        <small>{quality ? (quality.affectedColumns ? <button type="button" className="text-button" onClick={onInspectMissing}>{tx('View {0} affected columns',[number(quality.affectedColumns)])}</button> : t('No missing values'))
          : t(dataset.rows && dataset.columns.length ? 'Missing counts unavailable' : 'No data cells')}</small>
      </strong>
    </div>
  </section>;
}
