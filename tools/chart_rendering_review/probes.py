"""Observe actual renderer calls without replacing API responses or chart output."""
INSTRUMENT = r'''() => {
  window.__charts=new Map();window.__observers=new Set();window.__paints=[];
  new MutationObserver(records=>{for(const record of records){const el=record.target;if(el.classList?.contains('chart-canvas')&&window.__paints.length<200)window.__paints.push({at:performance.now(),renderMs:Number(el.dataset.renderMs),widget:el.closest('[data-widget-id]')?.dataset.widgetId});}}).observe(document,{subtree:true,attributes:true,attributeFilter:['data-render-sequence']});
  const Native=ResizeObserver;
  window.ResizeObserver=class extends Native {
    constructor(callback){super(callback);this.callback=callback;this.targets=new Set();window.__observers.add(this)}
    observe(target,options){this.targets.add(target);super.observe(target,options)}
    unobserve(target){this.targets.delete(target);super.unobserve(target)}
    disconnect(){this.targets.clear();window.__observers.delete(this);super.disconnect()}
  };
  window.__captureCharts=()=>{
    for(const el of document.querySelectorAll('.chart-canvas')){
      const key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));let found=null;
      const seen=new Set();let guard=0;
      for(let f=el[key];f&&!found&&guard++<200;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object'&&!seen.has(h);h=h.next){seen.add(h);
        const chart=h.memoizedState?.current;if(chart?.getDom?.()===el&&chart.setOption){found=chart;break;}}
      if(found&&!window.__charts.has(found)){
        const counts={setOption:0,resize:0,getOption:0};
        for(const name of Object.keys(counts)){const original=found[name];found[name]=function(...args){counts[name]++;return original.apply(this,args)}}
        window.__charts.set(found,counts);
      }
    }
    return window.__charts.size;
  };
  window.__counts=()=>{const values=[...window.__charts.values()];return Object.fromEntries(['setOption','resize','getOption'].map(k=>[k,values.reduce((n,v)=>n+v[k],0)]))};
  window.__reset=()=>{for(const v of window.__charts.values())for(const k of Object.keys(v))v[k]=0};
  window.__sameResize=()=>{for(const observer of window.__observers)for(const target of observer.targets)if(target.classList.contains('chart-canvas'))for(let i=0;i<10;i++)observer.callback([{target}],observer)};
  window.__gl={};
  for(const name of ['drawArrays','scissor','bufferData','bufferSubData','getAttribLocation','getUniformLocation','getParameter']){
    const original=WebGLRenderingContext.prototype[name];
    WebGLRenderingContext.prototype[name]=function(...args){window.__gl[name]=(window.__gl[name]||0)+1;return original.apply(this,args)};
  }
}'''


def snapshot(page):
    return page.evaluate('window.__counts()')


def settle(page):
    page.evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
    page.wait_for_timeout(300)
