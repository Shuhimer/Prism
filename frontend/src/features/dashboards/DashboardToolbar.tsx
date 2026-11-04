import type {ReactNode,Ref} from 'react';
import {LayoutDashboard,Link2,MoreHorizontal,PanelLeft,Play,Plus} from 'lucide-react';
import {t,tx} from '../../i18n';
import {Sharing} from '../../Sharing';
import type {Board} from '../../types';
import {useContextMenu,type ContextAction} from '../context-menu/ContextMenu';

type Props={board:Board;editable:boolean;shared:boolean;placed:number;unplaced:number;linking:boolean;shelfOpen:boolean;
 rename:(name:string)=>void;toggleLink:()=>void;toggleShelf:()=>void;present:()=>void;reportRef:Ref<HTMLButtonElement>;
 addActions:ContextAction[];moreActions:ContextAction[];exportControl?:ReactNode};
/** One action row; less frequent and destructive operations remain in labelled menus. */
export function DashboardToolbar(props:Props){
 const {board,editable,shared,placed,unplaced,linking,shelfOpen}=props;
 const menu=useContextMenu();
 const linkLabel=tx('위젯 연동 {0}',[linking?'ON':'OFF']).join('');
 const shelfLabel=tx('위젯 목록 {0} · 미배치 {1}개',[shelfOpen?t('접기'):t('펼치기'),unplaced]).join('');
 return <header className="board-toolbar dashboard-toolbar-compact">
  <div className="dashboard-title"><label className="board-name"><LayoutDashboard size={18}/><input aria-label={t('대시보드 이름')} readOnly={!editable} value={board.name} maxLength={80} onChange={e=>props.rename(e.target.value)}/></label><small>{tx('{0} · {1}개 배치 · {2}개 미배치',[shared?t('서버에 자동 저장'):t('로컬 서버 저장'),placed,unplaced])}</small></div>
  <div className="dashboard-toolbar-actions">
   {editable&&<button className="button" aria-haspopup="menu" onClick={e=>menu(e,props.addActions)} title={t('Add dashboard object')}><Plus size={16}/>{t('Add dashboard object')}</button>}
   <button className="icon-button" aria-expanded={shelfOpen} aria-controls="dashboard-object-shelf" aria-label={shelfLabel} title={shelfLabel} onClick={props.toggleShelf}><PanelLeft size={18}/>{unplaced>0&&<span className="dashboard-toolbar-count">{unplaced}</span>}</button>
   <button className={`icon-button ${linking?'link-enabled':''}`} aria-pressed={linking} aria-label={linkLabel} title={`${linkLabel} · ${t('항목을 클릭하면 같은 데이터셋의 차트와 테이블이 함께 바뀝니다.')}`} onClick={props.toggleLink}><Link2 size={18}/></button>
   {shared&&board.role==='owner'&&<Sharing boardId={board.id} compact/>}
   {props.exportControl}
   <button className="icon-button" title={t('Dashboard actions')} aria-label={t('Dashboard actions')} aria-haspopup="menu" onClick={e=>menu(e,props.moreActions)}><MoreHorizontal size={19}/></button>
   <button ref={props.reportRef} className="button primary" data-report-action="present" onClick={props.present}><Play size={15}/>{t('보고 보기')}</button>
  </div>
 </header>;
}
