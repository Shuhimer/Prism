type Bounds={left:number;right:number;top:number;bottom:number};
/** Keep a source catalog inside its visible owning dialog, including a mobile keyboard viewport. */
export function catalogPopupPosition(anchor:Bounds,viewport:Bounds,dialog?:Bounds,desiredHeight=440){
  const left=Math.max(viewport.left,dialog?.left??viewport.left)+8;
  const right=Math.min(viewport.right,dialog?.right??viewport.right)-8;
  const top=Math.max(viewport.top,dialog?.top??viewport.top)+8;
  const bottom=Math.min(viewport.bottom,dialog?.bottom??viewport.bottom)-8;
  const width=Math.max(0,Math.min(Math.max(anchor.right-anchor.left,620),right-left));
  const belowTop=Math.max(top,Math.min(bottom,anchor.bottom+4));
  const aboveBottom=Math.min(bottom,Math.max(top,anchor.top-4));
  const below=Math.max(0,bottom-belowTop),above=Math.max(0,aboveBottom-top);
  const upward=below<desiredHeight&&above>below;
  const maxHeight=Math.max(0,Math.min(desiredHeight,upward?above:below));
  return {left:Math.max(left,Math.min(anchor.left,right-width)),width,top:upward?aboveBottom-maxHeight:belowTop,maxHeight};
}
