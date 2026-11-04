"""Browser smoke test against a running Vite dev server (no backend required)."""
import argparse
from playwright.sync_api import sync_playwright
parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:5173/')
args = parser.parse_args()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1200,'height':800}, timezone_id='Asia/Seoul')
    page.goto(args.url.rstrip('/')+'/?view=work')
    page.wait_for_timeout(1000)
    result=page.evaluate('''async () => {
      const {chartOption} = await import('/src/features/charts/localizedChartOptions.ts');
      const {GpuScatter} = await import('/src/features/charts/GpuScatter.ts');
      const echarts = await import('/node_modules/.vite/deps/echarts_core.js');
      const host = document.createElement('div'); host.style.cssText='position:relative;width:900px;height:500px;background:white';document.body.replaceChildren(host);
      const start=Date.UTC(2025,0,1), times=[start,start+86400000,start+9*86400000];
      const option=chartOption({kind:'scatter',x:'time',y:'value'}, {x_axis_type:'time',data:times.map((x,i)=>({x,y:i+1,size:1,group:'A'}))},true);
      const chart=echarts.init(host);const gpu=new GpuScatter(chart,host);chart.setOption(gpu.apply(option,false,'webgl'));
      await new Promise(r=>setTimeout(r,300));
      const pixels=times.map((x,i)=>chart.convertToPixel({seriesIndex:0},[x,i+1]));
      chart.dispatchAction({type:'showTip',seriesIndex:0,dataIndex:0});
      await new Promise(r=>setTimeout(r,100));
      const tooltip=host.textContent;
      const canvas=host.querySelector('canvas[aria-hidden="true"]');
      const gl=canvas?.getContext('webgl'); let colored=0;
      if(gl){const bytes=new Uint8Array(canvas.width*canvas.height*4);gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,bytes);for(let i=3;i<bytes.length;i+=4)if(bytes[i])colored++;}
      const report={ratio:(pixels[2][0]-pixels[1][0])/(pixels[1][0]-pixels[0][0]), renderer:host.dataset.renderer,tooltip,colored};
      gpu.dispose();chart.dispose();return report;
    }''')
    print(result)
    assert abs(result['ratio']-8)<1e-8
    assert result['renderer']=='webgl'
    assert result['colored']>0
    assert '2025-01-01' in result['tooltip'] and '00:00:00' in result['tooltip']
    browser.close()
