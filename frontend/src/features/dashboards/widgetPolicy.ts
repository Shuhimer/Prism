import type {Widget} from '../../types';
/** Match the server's board count and image-draft rules before mutating the UI. */
export const MAX_BOARD_WIDGETS=100;
export const canAddWidget=(widgets:Widget[])=>widgets.length<MAX_BOARD_WIDGETS;
export function canPlaceWidget(widget:Widget) {
  return !['image','background'].includes(widget.kind||'')||/^https:\/\/[^\s]+$/.test(widget.content||'')||/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(widget.content||'');
}
