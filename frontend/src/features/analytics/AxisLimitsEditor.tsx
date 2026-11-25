import { useState } from 'react';
import { t } from '../../i18n';
import { axisDimensions, type AxisKind, type PlotAxes, type PlotLimits } from './analysisAxisLimits';
import './axisLimits.css';

const fields = {
  x: { min: 'X-axis minimum', max: 'X-axis maximum' },
  y: { min: 'Y-axis minimum', max: 'Y-axis maximum' },
} as const;

function inputText(value: number | undefined, type: AxisKind) {
  if (value === undefined) return '';
  return type === 'time' ? new Date(value).toISOString().slice(0, -1) : String(value);
}

export function AxisLimitsEditor({ axes, limits, onChange }: {
  axes: PlotAxes;
  limits: PlotLimits;
  onChange: (limits: PlotLimits) => void;
}) {
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [invalid, setInvalid] = useState(false);
  if (!axes.x && !axes.y) return null;

  const valueFor = (axis: typeof axisDimensions[number], bound: 'min' | 'max') =>
    draft[fields[axis][bound]] ?? inputText(limits[axis]?.[bound], axes[axis]!);

  function apply() {
    const next: PlotLimits = {};
    for (const axis of axisDimensions) {
      const type = axes[axis];
      if (!type) continue;
      const parse = (value: string) => value === '' ? undefined : type === 'time' ? Date.parse(`${value}Z`) : Number(value);
      const min = parse(valueFor(axis, 'min'));
      const max = parse(valueFor(axis, 'max'));
      const invalidBound = [min, max].some(value => value !== undefined && !Number.isFinite(value));
      const noRoomForAutomaticBound = min === Number.MAX_VALUE || max === -Number.MAX_VALUE;
      if (invalidBound || noRoomForAutomaticBound || min !== undefined && max !== undefined && (min >= max || !Number.isFinite(max - min))) {
        setInvalid(true);
        return;
      }
      if (min !== undefined || max !== undefined) next[axis] = { min, max };
    }
    setInvalid(false);
    setDraft({});
    onChange(next);
  }

  return <details className="analysis-axis-limits">
    <summary>{t('Axis limits')}</summary>
    <form onSubmit={event => { event.preventDefault(); apply(); }}>
      <div className="analysis-axis-limit-fields">
        {axisDimensions.flatMap(axis => axes[axis] ? (['min', 'max'] as const).map(bound => {
          const label = fields[axis][bound];
          const temporal = axes[axis] === 'time';
          return <label className="field" key={label}>
            <span>{t(label)}</span>
            <input type={temporal ? 'datetime-local' : 'number'} step={temporal ? .001 : 'any'}
              placeholder={temporal ? undefined : t('Automatic')} value={valueFor(axis, bound)}
              onChange={event => setDraft(previous => ({ ...previous, [label]: event.target.value }))} />
          </label>;
        }) : [])}
      </div>
      {(axes.x === 'time' || axes.y === 'time') && <p className="small-note">{t('Time limits use UTC.')}</p>}
      {invalid && <p role="alert" className="small-note">{t('Enter valid limits with the minimum below the maximum.')}</p>}
      <div className="button-row">
        <button type="submit" className="button">{t('Apply axis limits')}</button>
        <button type="button" className="text-button" onClick={() => { setDraft({}); setInvalid(false); onChange({}); }}>{t('Reset axis limits')}</button>
      </div>
    </form>
  </details>;
}
