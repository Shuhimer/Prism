/** Resolve once on dialog mount: keep child overlays in the invoker's modal layer. */
export function dialogHost(anchor?:Element|null,owner:Document=anchor?.ownerDocument??document):HTMLElement {
 const selector='[role="dialog"], [role="alertdialog"]';
 return anchor?.closest<HTMLElement>(selector)||owner.activeElement?.closest<HTMLElement>(selector)||owner.body;
}
