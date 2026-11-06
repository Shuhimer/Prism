// Reference counting preserves the lock when a modal opens another modal.
let locks = 0;
let restore: (() => void) | undefined;
export function lockModalScroll() {
  if (locks++ === 0) {
    const root = document.documentElement;
    const value = root.style.getPropertyValue('overflow');
    const priority = root.style.getPropertyPriority('overflow');
    root.style.setProperty('overflow', 'hidden');
    restore = () => { if (value) root.style.setProperty('overflow', value, priority); else root.style.removeProperty('overflow'); };
  }
  let released = false;
  return () => {
    if (released) return;
    released = true;
    if (--locks === 0) { restore?.(); restore = undefined; }
  };
}
