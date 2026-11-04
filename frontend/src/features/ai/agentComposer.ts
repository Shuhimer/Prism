/** IME confirmation and modified Enter must not submit a partially composed message. */
export function submitOnEnter(event:{key:string;shiftKey:boolean;altKey:boolean;isComposing?:boolean;keyCode?:number}) {
  return event.key==='Enter'&&!event.shiftKey&&!event.altKey&&!event.isComposing&&event.keyCode!==229;
}
export function resizeComposer(element:HTMLTextAreaElement) {
  const style=getComputedStyle(element);
  const line=Number.parseFloat(style.lineHeight)||22;
  const padding=Number.parseFloat(style.paddingTop)+Number.parseFloat(style.paddingBottom);
  const borders=Number.parseFloat(style.borderTopWidth)+Number.parseFloat(style.borderBottomWidth);
  element.style.height='auto';
  const limit=5*line+padding+borders;
  element.style.height=`${Math.min(element.scrollHeight+borders,limit)}px`;
  element.style.overflowY=element.scrollHeight+borders>limit?'auto':'hidden';
}
