import { useEffect, useRef } from 'react';
import { lockModalScroll } from './features/inputs/modalScroll';

/** Shared keyboard behavior for dashboard editors; restore the exact invoking control. */
export function useDialogFocus(close: () => void, trap = true, initialFocus?: string) {
  const dialog = useRef<HTMLDivElement>(null);
  const closeRef = useRef(close);
  closeRef.current = close;
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    const previous = element.ownerDocument.activeElement as HTMLElement|null;
    const unlock = trap && element.getAttribute('aria-modal') === 'true' ? lockModalScroll(element.ownerDocument) : undefined;
    const controls = () => [...element.querySelectorAll<HTMLElement>('button, input, select, textarea, summary, a[href], [tabindex]' )].filter(item => !item.matches(':disabled') && item.tabIndex >= 0 && item.getClientRects().length > 0);
    (initialFocus ? element.querySelector<HTMLElement>(initialFocus) || element : controls()[0] || element).focus();
    function keydown(event: KeyboardEvent) {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeRef.current(); }
      if (event.key !== 'Tab'||!trap) return;
      const items = controls();
      const first = items[0], last = items.at(-1);
      if (!first) { event.preventDefault(); element?.focus(); return; }
      if (event.shiftKey && (element?.ownerDocument.activeElement === first || !items.includes(element?.ownerDocument.activeElement as HTMLElement))) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && (element?.ownerDocument.activeElement === last || !items.includes(element?.ownerDocument.activeElement as HTMLElement))) { event.preventDefault(); first.focus(); }
    }
    element.addEventListener('keydown', keydown);
    return () => { element.removeEventListener('keydown', keydown); unlock?.(); if (previous?.isConnected&&typeof previous.focus==='function') previous.focus({preventScroll:true}); };
  }, []);
  return dialog;
}
