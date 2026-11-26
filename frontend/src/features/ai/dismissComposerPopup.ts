// The chat can be adopted into a separate window without remounting React.
export function dismissOnOutsideInteraction(anchor: HTMLElement, inside: (path: EventTarget[]) => boolean, dismiss: () => void) {
  const documents = new Set([anchor.ownerDocument, document]);
  function handle(event: Event) {
    if (!inside(event.composedPath())) dismiss();
  }
  const events = ['pointerdown', 'click'] as const;
  for (const doc of documents) {
    for (const event of events) doc.addEventListener(event, handle, true);
  }
  return () => {
    for (const doc of documents) {
      for (const event of events) doc.removeEventListener(event, handle, true);
    }
  };
}
