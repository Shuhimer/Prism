import {t} from '../../i18n';
import {formatDate} from '../../preferences';
import type {DatasetInfo,Widget} from '../../types';
import {reportDataStatus} from './reportDataStatus';
export function ReportDataStatus({widgets,datasets}:{widgets:Widget[];datasets:DatasetInfo[]}) {
  const status=reportDataStatus(widgets,datasets);
  if(!status.total)return null;
  const range=(dates:[string,string])=>dates[0]===dates[1]?formatDate(dates[0]):`${formatDate(dates[0])} – ${formatDate(dates[1])}`;
  const details=[
    status.sourceTime&&`${t('Source time')}: ${range(status.sourceTime)}`,
    status.refreshed&&`${t('Last successful refresh')}: ${range(status.refreshed)}`,
    status.registered&&`${t('Data registered')}: ${range(status.registered)}`,
    status.unknownSourceTime>0&&`${t('Source time unknown')}: ${status.unknownSourceTime}`,
    status.unavailable>0&&`${t('Data status unavailable')}: ${status.unavailable}`,
    status.failed>0&&`${t('Refresh failed')}: ${status.failed}`,
    status.refreshing>0&&`${t('Refresh in progress')}: ${status.refreshing}`,
    status.stale>0&&`${t('Refresh overdue')}: ${status.stale}`,
  ].filter(Boolean);
  return <div className="report-data-status" aria-label={t('Report data status')}><p>{details.join(' · ')}</p>{status.savedResults&&<p>{t('Saved analyses, insights and snapshot metrics may use earlier data.')}</p>}</div>;
}
