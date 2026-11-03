import { useState } from 'react';
import { readMeasurements } from './measurements';
import { t } from './i18n';
import { Table } from './components';
export function Diagnostics(){const [rows,setRows]=useState(readMeasurements);return <details><summary>{t("Performance diagnostics")}</summary><p>{t("Last 200 tab-local measurements. Request time includes network and job polling; next frame is not GPU completion. No dataset identifiers are recorded.")}</p><button className="button" onClick={()=>setRows(readMeasurements())}>{t("Refresh")}</button><Table columns={['phase','milliseconds','at']} rows={rows}/></details>;}
