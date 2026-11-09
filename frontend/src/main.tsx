import {lazy} from 'react';
import {createRoot} from 'react-dom/client';
import {initializeLanguage} from './i18n';
import {Home} from './features/home/Home';
import {ContextMenuProvider} from './features/context-menu/ContextMenu';
import {DeferredView} from './features/workbench/DeferredView';
import './style.css';
import './context.css';
import './localization.css';

// Home never downloads the chart/editor runtime until a workspace/report opens.
const WorkspaceApp=lazy(()=>import('./WorkspaceApp').then(module=>({default:module.WorkspaceApp})));
const ReportHome=lazy(()=>import('./features/home/ReportHome').then(module=>({default:module.ReportHome})));
void initializeLanguage().then(()=>{
  const params=new URLSearchParams(location.search);
  const content=params.get('view')==='report'?<ReportHome/>:
    params.get('view')==='work'||params.has('board')||params.has('shared')?<WorkspaceApp/>:<Home/>;
  createRoot(document.getElementById('root')!).render(
    <ContextMenuProvider><DeferredView>{content}</DeferredView></ContextMenuProvider>,
  );
});
