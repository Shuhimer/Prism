import {BarChart3, ChevronRight, Database, FlaskConical, LayoutDashboard, X} from 'lucide-react';
import {t, tx} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import './workspaceGuide.css';

export type GuideDestination = 'management' | 'guide' | 'builder' | 'dashboard';

type Props = {
  hasDataset: boolean;
  sharedWorkspace: boolean;
  close: () => void;
  navigate: (destination: GuideDestination) => void;
};

export function WorkspaceGuide({hasDataset, sharedWorkspace, close, navigate}: Props) {
  const dialog = useDialogFocus(close);
  const steps = [
    {destination: 'management', label: t('데이터 관리'), hint: t('Upload a file, paste a table, or import from a connection.'), Icon: Database},
    {destination: 'guide', label: t('Choose by purpose'), hint: t('Choose the question you want to answer to find a suitable analysis.'), Icon: FlaskConical},
    {destination: 'builder', label: t('차트 빌더'), hint: hasDataset ? t('차트 유형을 검색하고 기본 설정에서 제목·축·집계를 정하세요. 필터와 색상은 고급 설정에서 조정할 수 있습니다.') : t('데이터를 선택하세요'), Icon: BarChart3},
    {destination: 'dashboard', label: t('대시보드 빌더'), hint: t('Dashboard placement: Drag widgets to move and resize them. Use arrow keys for 10 px nudges; hold Shift for 1 px.'), Icon: LayoutDashboard},
  ] as const;
  return <div className="modal-backdrop" onClick={close}>
    <div ref={dialog} role="dialog" aria-modal="true" aria-labelledby="help-title" className="modal panel workspace-guide" onClick={event => event.stopPropagation()}>
      <button type="button" className="icon-button modal-close" aria-label={t('가이드 닫기')} onClick={close}><X size={18}/></button>
      <h2 id="help-title">{t('데이터에서 대시보드까지')}</h2>
      <div className="workspace-guide-actions">{steps.map(({destination,label,hint,Icon}) =>
        <button key={destination} type="button" disabled={destination === 'builder' && !hasDataset} aria-labelledby={`guide-${destination}`} aria-describedby={`guide-hint-${destination}`} onClick={() => navigate(destination)}>
          <Icon size={19} aria-hidden="true"/>
          <span><strong id={`guide-${destination}`}>{label}</strong><small id={`guide-hint-${destination}`}>{hint}</small></span>
          <ChevronRight size={16} aria-hidden="true"/>
        </button>
      )}</div>
      <p className="small-note">{t('데이터셋과 대시보드는 워크스페이스 서버에 보관합니다.')} {sharedWorkspace ? t('같은 워크스페이스의 사용자는 데이터와 대시보드를 공유합니다. 동시에 수정하면 충돌을 알려드립니다.') : t('현재는 개인 로컬 개발용 워크스페이스입니다.')}</p>
      <div className="workspace-guide-export"><strong>{t('내보내기')}</strong>
        <p>{tx('{0} JSON 대시보드 내보내기는 설정이며 데이터 파일은 별도로 내보내세요.',[''])}</p>
      </div>
    </div>
  </div>;
}
