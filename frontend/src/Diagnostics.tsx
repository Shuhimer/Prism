import { useState } from 'react';
import { readMeasurements } from './measurements';
import { t } from './i18n';
import { formatDate } from './preferences';
import { Table } from './components';
import { DetailSection } from './DetailSection';
export function Diagnostics() {
  const [rows, setRows] = useState(readMeasurements);
  const labels: Record<string, string> = { client_queue: t("Client queue"), server_compute: t("Server computation"), request_and_job_wait: t("Request and polling"), server_worker_queue: t("Worker queue"), server_worker_execute: t("Worker execution"), server_submission_to_attempt: t("Submission to attempt"), chart_option_submission: t("Chart option submission"), chart_next_frame: t("Chart next frame") };
  return <DetailSection title={t("Performance diagnostics")} description={t("Last 200 tab-local measurements. Request time includes network and job polling; next frame is not GPU completion. No dataset identifiers are recorded.")}>
    <div className="context-actions"><button className="button" onClick={() => setRows(readMeasurements())}>{t("Refresh")}</button><span className="small-note" role="status">{rows.length} / 200</span></div>
    {rows.length ? <Table translateHeaders columns={['Stage', 'Duration (ms)', 'Recorded at']} rows={[...rows].reverse().map(row => ({ Stage: labels[row.phase] || row.phase, 'Duration (ms)': row.milliseconds, 'Recorded at': formatDate(row.at) }))} /> : <p className="context-empty">{t("No measurements yet. Open a chart or run an analysis.")}</p>}
  </DetailSection>;
}
