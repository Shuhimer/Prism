/** Allow resized charts/tables/images to settle; never export a loading/error screen. */
export async function waitForDashboardReady(node:HTMLElement,assertCurrent:()=>void,timeout=60000) {
  const started=Date.now();let stable=0;
  while(true){
    assertCurrent();
    for(const chart of node.querySelectorAll('[data-chart-deferred="true"]'))chart.dispatchEvent(new Event('prism-render-chart'));
    if(!node.isConnected)throw new Error('The dashboard changed while exporting. Try again.');
    if(node.querySelector('[role="alert"]'))throw new Error('Resolve widget errors before exporting.');
    const images=[...node.querySelectorAll('img')];
    if(images.some(image=>image.complete&&image.naturalWidth===0))throw new Error('An image could not load. Check it before exporting.');
    const pending=!!node.querySelector('.loading,[aria-busy="true"],.chart-canvas[data-chart-ready="false"]')||images.some(image=>!image.complete);
    stable=pending?0:stable+1;
    if(stable>=3)return;
    if(Date.now()-started>=timeout)throw new Error('Widgets are still loading. Try exporting again when they are ready.');
    await new Promise(resolve=>setTimeout(resolve,75));
  }
}
