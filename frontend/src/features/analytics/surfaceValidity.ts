/** Keep incomplete grid edits out of requests and saved scenarios. */
export type SurfaceBounds={x:string;y:string;x_lower:number;x_upper:number;y_lower:number;y_upper:number;points:number};
export function validSurfaceBounds(grid:SurfaceBounds):boolean{
 return !!grid.x&&!!grid.y&&grid.x!==grid.y&&Number.isInteger(grid.points)&&grid.points>=2&&grid.points<=21&&
  [grid.x_lower,grid.x_upper,grid.y_lower,grid.y_upper,grid.x_upper-grid.x_lower,grid.y_upper-grid.y_lower].every(Number.isFinite)&&
  grid.x_lower<grid.x_upper&&grid.y_lower<grid.y_upper;
}
