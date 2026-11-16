import type {EChartsOption,TooltipComponentOption} from 'echarts';

/** Non-enterable rich-text tips must disappear before ZRender hit testing.
 * ECharts 6 otherwise lets a previous tooltip's background intercept a point.
 * Only public tooltip options/actions are used; chart data is never replayed. */
export function pointerTooltipOption(option:EChartsOption):EChartsOption {
  const tooltip=option.tooltip;
  const adjust=(tip?:TooltipComponentOption):TooltipComponentOption=>tip?.enterable===true?tip:{...tip,hideDelay:0};
  return {...option,tooltip:Array.isArray(tooltip)?tooltip.map(adjust):adjust(tooltip)};
}

export function hasEnterableTooltip(option:EChartsOption):boolean {
  return (Array.isArray(option.tooltip)?option.tooltip:[option.tooltip]).some(tip=>tip?.enterable===true);
}

export function listenForTooltipDismissal(
  node:EventTarget,
  chart:{dispatchAction:(action:{type:string},options:{flush:boolean})=>unknown},
  enabled:()=>boolean,
):()=>void {
  const dismiss=()=>{if(enabled())chart.dispatchAction({type:'hideTip'},{flush:true});};
  const capture={capture:true};
  node.addEventListener('pointerdown',dismiss,capture);
  return()=>node.removeEventListener('pointerdown',dismiss,capture);
}
