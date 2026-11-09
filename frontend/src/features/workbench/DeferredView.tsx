import {Component,Suspense,type ReactNode} from 'react';
import {Loading} from '../../components';
import {t} from '../../i18n';

class LoadBoundary extends Component<{children:ReactNode},{failed:boolean}> {
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed?<div role="alert" className="panel"><p>{t('Unable to load this screen. Reload and try again.')}</p><button type="button" className="button" onClick={()=>window.location.reload()}>{t('Reload')}</button></div>:this.props.children;}
}
/** Load infrequently used screens on demand without suspending the app shell. */
export function DeferredView({children,fallback}:{children:ReactNode;fallback?:ReactNode}) {
  return <LoadBoundary><Suspense fallback={fallback??<Loading/>}>{children}</Suspense></LoadBoundary>;
}
