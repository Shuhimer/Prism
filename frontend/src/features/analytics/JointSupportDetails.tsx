import { t } from '../../i18n';
import { number } from '../../api';
import { jointSupportNote, supportLabel, supportReason, type JointSupport } from './inputSupport';
export function JointSupportDetails({value}:{value?:JointSupport}) {
  return <details className="analysis-evaluation">
    <summary>{t('Joint-input diagnostic')} · {t(supportLabel(value?.status))}</summary>
    <p className="small-note">{t(supportReason(value?.reason))}</p>
    <dl>
      {value?.training_rows!=null&&<div><dt>{t('Training rows')}</dt><dd>{number(value.training_rows)}</dd></div>}
      {value?.rank!=null&&<div><dt>{t('Training rank / predictors')}</dt><dd>{number(value.rank)} / {number(value.feature_count)}</dd></div>}
      {value?.distance!=null&&<div><dt>{t('Standardized joint distance')}</dt><dd>{number(value.distance)}</dd></div>}
      {value?.reference_radius!=null&&<div><dt>{t('Heuristic reference radius')}</dt><dd>{number(value.reference_radius)}</dd></div>}
    </dl>
    <p className="small-note">{t(jointSupportNote)}</p>
  </details>;
}
