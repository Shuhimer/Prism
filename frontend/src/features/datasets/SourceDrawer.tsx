import {lazy,useEffect,useState} from 'react';
import {createPortal} from 'react-dom';
import {X} from 'lucide-react';
import {useDialogFocus} from '../../useDialogFocus';
import {t} from '../../i18n';
import {DeferredView} from '../workbench/DeferredView';
const Modeler=lazy(()=>import('../../Modeler').then(module=>({default:module.Modeler})));
import type {DataManagementProps} from './DataManagement';
export function SourceDrawer({close,...props}:DataManagementProps&{close:()=>void}){
 const [dirty,setDirty]=useState(false),[confirm,setConfirm]=useState(false);
 const requestClose=()=>dirty?setConfirm(true):close();
 useEffect(()=>{const shell=document.querySelector<HTMLElement>('.app-shell');const wasInert=shell?.inert;const overflow=document.body.style.overflow;if(shell)shell.inert=true;document.body.style.overflow='hidden';return()=>{if(shell)shell.inert=wasInert||false;document.body.style.overflow=overflow;};},[]);
 const focus=useDialogFocus(requestClose);
 return createPortal(<div className="management-drawer-backdrop"><div ref={focus} role="dialog" aria-modal="true" aria-label={t('Import / Connect')} tabIndex={-1} className="management-drawer">
  <header><div><h2>{t('Import / Connect')}</h2><p>{t('Choose a connection, test the query, then register your dataset.')}</p></div><button className="icon-button" aria-label={t('Close data registration')} onClick={requestClose}><X size={20}/></button></header>
  {confirm&&<div className="management-close-confirm" role="alert"><p>{t('Close this form? Unsaved inputs will be cleared. Submitted jobs continue on the server.')}</p><button className="button" onClick={()=>setConfirm(false)}>{t('Continue editing')}</button><button className="button" onClick={close}>{t('Close form')}</button></div>}
  <div className="management-drawer-body" onChangeCapture={()=>setDirty(true)}><DeferredView><Modeler purpose="sources" datasets={props.datasets} selectedId={props.selectedId} shared={props.shared} refreshDatasets={props.refreshDatasets} onCreated={async value=>{await props.onCreated(value);close();}}/></DeferredView></div>
 </div></div>,document.body);
}
