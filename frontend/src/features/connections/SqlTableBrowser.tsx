import {useState} from 'react';
import {Search,Table2,CornerDownLeft} from 'lucide-react';
import {t,tr} from '../../i18n';

export function SqlTableBrowser({tables,insert,disabled}:{tables:string[];insert:(table:string)=>void;disabled:boolean}){
 const pageSize=5;
 const [query,setQuery]=useState(''),[page,setPage]=useState(0);
 const matches=tables.filter(table=>table.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
 const offset=Math.min(page,Math.max(0,Math.ceil(matches.length/pageSize)-1))*pageSize;
 return <section className="sql-table-browser" aria-label={t('Available tables')}>
  <div className="sql-table-heading"><strong><Table2 size={15}/>{t('Available tables')}</strong><span>{tables.length.toLocaleString()}</span></div>
  <label className="sql-table-search"><Search size={14}/><input type="search" aria-label={t('Search tables')} placeholder={t('Search tables')} value={query} disabled={disabled} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
  <ul>{matches.slice(offset,offset+pageSize).map(table=><li key={table}><code title={table}>{table}</code><button type="button" className="icon-button" disabled={disabled} onClick={()=>insert(table)} aria-label={tr`Insert table ${table}`} title={t('Insert into SQL')}><CornerDownLeft size={15}/></button></li>)}</ul>
  {!matches.length&&<p className="small-note">{t(tables.length?'No matching tables.':'No tables are allowed for this connection. Ask an administrator to configure them.')}</p>}
  {matches.length>pageSize&&<div className="sql-table-pages"><button type="button" className="text-button" disabled={disabled||offset===0} onClick={()=>setPage(Math.max(0,page-1))}>{t('이전')}</button><span>{offset+1}–{Math.min(offset+pageSize,matches.length)} / {matches.length}</span><button type="button" className="text-button" disabled={disabled||offset+pageSize>=matches.length} onClick={()=>setPage(page+1)}>{t('다음')}</button></div>}
 </section>;
}
