type Viewport = {x:number;y:number;zoom:number};
type Size = {width:number;height:number};

/** Keep the same graph point at the canvas center as panels/browser dimensions change. */
export function resizePreparationViewport(viewport:Viewport, previous:Size, next:Size):Viewport {
  if (![previous.width,previous.height,next.width,next.height].every(value=>Number.isFinite(value)&&value>0)) return viewport;
  return {...viewport,x:viewport.x+(next.width-previous.width)/2,y:viewport.y+(next.height-previous.height)/2};
}

/** Reveal a click-added node with the smallest pan, without fitting/shrinking the graph. */
export function revealPreparationNode(viewport:Viewport, size:Size, node:{x:number;y:number;width:number;height:number}):Viewport {
  if(size.width<=0||size.height<=0)return viewport;
  const offset=(start:number,length:number,available:number)=>{
    const margin=24;
    if(length>available-margin*2)return available/2-start-length/2;
    if(start<margin)return margin-start;
    if(start+length>available-margin)return available-margin-start-length;
    return 0;
  };
  return {...viewport,x:viewport.x+offset(node.x*viewport.zoom+viewport.x,node.width*viewport.zoom,size.width),y:viewport.y+offset(node.y*viewport.zoom+viewport.y,node.height*viewport.zoom,size.height)};
}
