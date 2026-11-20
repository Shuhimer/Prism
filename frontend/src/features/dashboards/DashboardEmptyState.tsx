import {t} from '../../i18n';
import './dashboardEmptyState.css';

type DashboardEmptyStateProps = {
  shelfOpen?: boolean;
  placed: number;
  unplaced: number;
  editable: boolean;
  presenting: boolean;
  onCreateChart: () => void;
  onShowObjects: () => void;
};

/** Authoring help stays outside the export surface and disappears once an object is placed. */
export function DashboardEmptyState({
  shelfOpen, placed, unplaced, editable, presenting, onCreateChart, onShowObjects,
}: DashboardEmptyStateProps) {
  if (placed > 0 || presenting || (editable && shelfOpen && unplaced > 0)) return null;

  const hasObjects = unplaced > 0;
  const authorHint = hasObjects
    ? 'Open the object list, then choose Place to add an object to the canvas.'
    : 'Create a chart, send it to this dashboard, then place it on the canvas.';
  return (
    <section className="dashboard-empty-state" data-export-ignore="true" aria-label={t('Start your dashboard')}>
      <div>
        <strong>{t(hasObjects ? 'Objects are ready to place' : 'Your canvas is empty')}</strong>
        <p>{t(editable ? authorHint : 'The dashboard owner can add and place objects here.')}</p>
      </div>
      {editable && (
        <button
          type="button"
          className="button primary"
          aria-controls={hasObjects ? 'dashboard-object-shelf' : undefined}
          onClick={hasObjects ? onShowObjects : onCreateChart}
        >
          {t(hasObjects ? 'Show unplaced objects' : '차트 만들기')}
        </button>
      )}
    </section>
  );
}
