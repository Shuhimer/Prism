import {AlertTriangle, Clock3, RefreshCw} from 'lucide-react';
import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import type {DatasetInfo, Widget} from '../../types';
import {reportDataStatus} from './reportDataStatus';

export function ReportDataStatus({widgets, datasets}: {widgets: Widget[]; datasets: DatasetInfo[]}) {
  const status = reportDataStatus(widgets, datasets);
  if (!status.total) return null;

  function range(dates: [string, string]) {
    return dates[0] === dates[1] ? formatDate(dates[0]) : `${formatDate(dates[0])} – ${formatDate(dates[1])}`;
  }
  const times = [
    status.sourceTime && `${t('Source time')}: ${range(status.sourceTime)}`,
    status.refreshed && `${t('Last successful refresh')}: ${range(status.refreshed)}`,
    status.registered && `${t('Data registered')}: ${range(status.registered)}`,
    status.unknownSourceTime > 0 && `${t('Source time unknown')}: ${status.unknownSourceTime}`,
  ].filter(Boolean);
  const issues = [
    status.failed > 0 && `${t('Refresh failed')}: ${status.failed}`,
    status.stale > 0 && `${t('Refresh overdue')}: ${status.stale}`,
    status.unavailable > 0 && `${t('Data status unavailable')}: ${status.unavailable}`,
  ].filter(Boolean);
  if (!times.length && !issues.length && !status.refreshing && !status.savedResults) return null;

  return <div className="report-data-status" aria-label={t('Report data status')}>
    {issues.length > 0 && <p className="report-source-warning"><AlertTriangle size={14} aria-hidden="true"/>{issues.join(' · ')}</p>}
    {status.refreshing > 0 && <p><RefreshCw size={13} aria-hidden="true"/>{t('Refresh in progress')}: {status.refreshing}</p>}
    {times.length > 0 && <p><Clock3 size={13} aria-hidden="true"/>{times.join(' · ')}</p>}
    {status.savedResults && <p>{t('Saved analyses, insights and snapshot metrics may use earlier data.')}</p>}
  </div>;
}
