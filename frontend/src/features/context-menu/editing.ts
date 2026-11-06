export type TextField = HTMLInputElement | HTMLTextAreaElement;
export function editableSelection(input: TextField): boolean {
  return !input.disabled && !input.readOnly && input.selectionStart !== null && input.selectionEnd !== null;
}
/** Native editing preserves browser undo when supported; fallback also updates React. */
export function replaceSelection(input: TextField, text: string, start: number, end: number): void {
  input.focus({preventScroll:true});input.setSelectionRange(start,end);
  const doc=input.ownerDocument;
  if(doc.execCommand?.('insertText',false,text))return;
  const value=input.value.slice(0,start)+text+input.value.slice(end);
  const win=doc.defaultView;
  const prototype=input.tagName==='TEXTAREA'?win?.HTMLTextAreaElement.prototype:win?.HTMLInputElement.prototype;
  const setter=prototype&&Object.getOwnPropertyDescriptor(prototype,'value')?.set;
  if(setter)setter.call(input,value);else input.value=value;
  input.setSelectionRange(start+text.length,start+text.length);
  input.dispatchEvent(new (win?.Event||Event)('input',{bubbles:true}));
}
