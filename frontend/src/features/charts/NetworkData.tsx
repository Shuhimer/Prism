import {useState} from 'react';
import {Table} from '../../components';
import {t} from '../../i18n';
import type {ChartResult,NetworkEdge} from '../../types';
export function NetworkData({result}:{result:ChartResult}){const [open,setOpen]=useState(false);if(!result.network)return null;return <details className="distribution-data" data-export-ignore="true" onToggle={e=>setOpen(e.currentTarget.open)}><summary>{t('Network relationships')}</summary>{open&&<Table label={t('Network relationships')} translateHeaders columns={['Source node','Target node','Edge weight','Value text','Count','Self-loop','Reciprocal edge','Value status']} rows={(result.data as NetworkEdge[]).map(row=>({'Source node':row.source_label,'Target node':row.target_label,'Edge weight':row.value,'Value text':row.value_text,'Count':row.count,'Self-loop':row.self_loop,'Reciprocal edge':row.reciprocal,'Value status':row.value_status}))}/>}</details>;}
