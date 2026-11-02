/** Bound physical scroll geometry while retaining absolute logical indexes. */
export const MAX_SCROLL_EXTENT = 8_000_000;
export type AxisWindow = { start: number; end: number; extent: number; logicalScroll: number; physicalScroll: number };
export function axisWindow(count: number, itemSize: number, viewport: number, scroll: number, leading: number, overscan: number, logicalAnchor?: number): AxisWindow {
  count = Math.max(0, Math.floor(count));
  const logicalExtent = leading + count * itemSize;
  const extent = Math.min(MAX_SCROLL_EXTENT, logicalExtent);
  const physicalRange = Math.max(0, extent - viewport);
  const logicalRange = Math.max(0, logicalExtent - viewport);
  const physicalScroll = Math.min(physicalRange, Math.max(0, scroll));
  const logicalScroll = logicalAnchor === undefined ? (physicalRange ? physicalScroll * logicalRange / physicalRange : 0) : Math.max(0, Math.min(logicalRange, logicalAnchor));
  return {
    start: Math.max(0, Math.min(count, Math.floor(logicalScroll / itemSize) - overscan)),
    end: Math.min(count, Math.ceil((logicalScroll + Math.max(0, viewport - leading)) / itemSize) + overscan),
    extent, logicalScroll, physicalScroll,
  };
}
export function itemPosition(index: number, size: number, leading: number, window: AxisWindow) {
  return leading + index * size - window.logicalScroll + window.physicalScroll;
}
