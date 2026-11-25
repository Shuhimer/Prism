export type PreparationPaletteMode = 'icons' | 'grid' | 'list';
export type PreparationPaletteWidths = Partial<Record<'grid' | 'list', number>>;

export function readPreparationPaletteWidths(saved: string | null): PreparationPaletteWidths {
  try {
    const value: unknown = JSON.parse(saved || '{}');
    if (!value || typeof value !== 'object') return {};
    const widths: PreparationPaletteWidths = {};
    for (const mode of ['grid', 'list'] as const) {
      const width = (value as Record<string, unknown>)[mode];
      if (typeof width === 'number' && Number.isFinite(width) && width > 0) widths[mode] = width;
    }
    return widths;
  } catch { return {}; }
}

/** Leave enough canvas visible even when another workbench panel opens. */
export function preparationPaletteBounds(mode: PreparationPaletteMode, availableWidth: number) {
  const available = Number.isFinite(availableWidth) ? Math.max(0, availableWidth) : 0;
  if (mode === 'icons') return { min: Math.min(64, available), max: Math.min(64, available) };
  const graphMinimum = Math.min(320, Math.max(120, available * .45));
  const max = Math.max(0, Math.min(520, available - graphMinimum - 8));
  return { min: Math.min(mode === 'list' ? 160 : 120, max), max };
}

export function preparationPaletteWidth(mode: PreparationPaletteMode, availableWidth: number, widths: PreparationPaletteWidths) {
  const { min, max } = preparationPaletteBounds(mode, availableWidth);
  if (mode === 'icons') return max;
  const preferred = widths[mode] ?? Math.min(mode === 'list' ? 360 : 280, Math.max(mode === 'list' ? 220 : 160, availableWidth * (mode === 'list' ? .32 : .24)));
  return Math.round(Math.min(max, Math.max(min, preferred)));
}

export function resizePreparationPalette(mode: PreparationPaletteMode, availableWidth: number, currentWidth: number, key: string, shift = false, rtl = false) {
  const { min, max } = preparationPaletteBounds(mode, availableWidth);
  const step = (shift ? 32 : 8) * (rtl ? -1 : 1);
  const requested = key === 'Home' ? min : key === 'End' ? max : key === 'ArrowLeft' ? currentWidth - step : key === 'ArrowRight' ? currentWidth + step : currentWidth;
  return Math.min(max, Math.max(min, requested));
}
