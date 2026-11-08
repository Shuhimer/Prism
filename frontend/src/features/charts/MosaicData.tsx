import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function MosaicData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),evidence=result.mosaic;
 if(!evidence)return null;
 const rows=result.data as {label:string;group:string;count:number;row_total:number;column_total:number;joint_fraction:number;row_fraction:number;column_fraction:number}[];
 const columns=['First category','Second category','Count','First category total','Second category total','Total share','Within first category','Within second category'];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Mosaic data')}</summary>{open&&<>
  <p>{t('Tile area = count / complete category rows')} · {t('Complete category rows')}: {number(evidence.valid_rows)} · {t('Excluded rows')}: {number(evidence.excluded_rows)}</p>
  <Table label={t('Mosaic data')} columns={columns} translateHeaders rows={rows.map(row=>({'First category':JSON.stringify(row.label),'Second category':JSON.stringify(row.group),'Count':row.count,'First category total':row.row_total,'Second category total':row.column_total,'Total share':row.joint_fraction,'Within first category':row.row_fraction,'Within second category':row.column_fraction}))}/>
 </>}</details>;
}
