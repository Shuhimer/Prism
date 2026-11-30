import {lazy,useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {X} from 'lucide-react';
import {useDialogFocus} from '../../useDialogFocus';
import {t} from '../../i18n';
import {DeferredView} from '../workbench/DeferredView';
const Modeler=lazy(()=>import('../../Modeler').then(module=>({default:module.Modeler})));
import type {DataManagementProps} from './DataManagement';
type SourceDrawerProps = Pick<DataManagementProps, 'datasets' | 'selectedId' | 'onCreated' | 'refreshDatasets' | 'shared' | 'onConnections'> & {close: () => void};
export function SourceDrawer({close, onConnections, ...props}: SourceDrawerProps){
 const [dirty,setDirty]=useState(false);
 const exitTrigger=useRef<HTMLElement|null>(null);
 const [pendingExit,setPendingExit]=useState<'close' | 'settings' | null>(null);
 function continueEditing() {
   setPendingExit(null);
   requestAnimationFrame(()=>{
     const trigger=exitTrigger.current;
     if(trigger?.isConnected&&trigger.getClientRects().length)trigger.focus();
     else focus.current?.querySelector<HTMLElement>('button:not(:disabled)')?.focus();
   });
 }
 function exit(destination: 'close' | 'settings') {
   close();
   if (destination === 'settings') onConnections?.();
 }
 function requestExit(destination: 'close' | 'settings') {
   if (dirty) {exitTrigger.current=document.activeElement as HTMLElement|null;setPendingExit(destination);}
   else exit(destination);
 }
 const requestClose=()=>{if(pendingExit)continueEditing();else requestExit('close');};
 useEffect(()=>{const shell=document.querySelector<HTMLElement>('.app-shell');const wasInert=shell?.inert;const overflow=document.body.style.overflow;if(shell)shell.inert=true;document.body.style.overflow='hidden';return()=>{if(shell)shell.inert=wasInert||false;document.body.style.overflow=overflow;};},[]);
 const focus=useDialogFocus(requestClose);
 return createPortal(<div className="management-drawer-backdrop"><div ref={focus} role="dialog" aria-modal="true" aria-label={t('Import / Connect')} tabIndex={-1} className="management-drawer">
  <header><div><h2>{t('Import / Connect')}</h2><p>{t('Choose a saved connection or import a server file. For databases, test SQL before registration.')}</p></div><button className="icon-button" aria-label={t('Close data registration')} onClick={requestClose}><X size={20}/></button></header>
  {pendingExit&&<div className="management-close-confirm" role="alert"><p>{t('Close this form? Unsaved inputs will be cleared. Submitted jobs continue on the server.')}</p><button className="button" onClick={continueEditing}>{t('Continue editing')}</button><button className="button" onClick={()=>exit(pendingExit)}>{t('Close form')}</button></div>}
  <div className="management-drawer-body" onChangeCapture={()=>setDirty(true)}><DeferredView><Modeler purpose="sources" onConnections={onConnections ? ()=>requestExit('settings') : undefined} datasets={props.datasets} selectedId={props.selectedId} shared={props.shared} refreshDatasets={props.refreshDatasets} onCreated={async value=>{await props.onCreated(value);close();}}/></DeferredView></div>
 </div></div>,document.body);
}
