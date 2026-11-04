/** Supports HTTP deployments as well as secure-context Clipboard API. */
export async function copyText(text: string, doc: Document = document): Promise<void> {
  try {
    const clipboard = doc.defaultView?.navigator.clipboard;
    if (clipboard) { await clipboard.writeText(text); return; }
  } catch { /* Use legacy copy if browser clipboard permission is denied. */ }
  const previous = doc.activeElement as HTMLElement | null;
  const input = doc.createElement('textarea');
  input.value = text;
  input.style.cssText = 'position:fixed;left:0;top:0;opacity:0;pointer-events:none';
  doc.body.append(input); input.focus({preventScroll:true}); input.select();
  try { if (!doc.execCommand('copy')) throw new Error('Copy failed. Select the text and press Ctrl/Cmd+C.'); }
  finally { input.remove(); previous?.focus({preventScroll:true}); }
}
