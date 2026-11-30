"""Exercise actual PNG/SVG exportImage with live legend/zoom and WebGL state.

Run from the repository root: python tools/chart_export_fidelity_browser.py
Requires frontend dependencies and local Chromium/Playwright.
"""
import json
from pathlib import Path
import subprocess
import tempfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ENTRY = """
import * as echarts from 'echarts/core';
import {exportImage} from './src/features/charts/ChartView';
import {GpuScatter,originalChartOption} from './src/features/charts/GpuScatter';
import {themedChartOption,readChartTheme,chartExportOptions} from './src/features/charts/chartTheme';
window.harness={echarts,exportImage,GpuScatter,originalChartOption,themedChartOption,readChartTheme,chartExportOptions};
"""

with tempfile.TemporaryDirectory(prefix='chart-export-fidelity-') as directory:
    bundle = Path(directory) / 'harness.js'
    build = "import {build} from 'esbuild'; await build({stdin:{contents:" + json.dumps(ENTRY) + ",resolveDir:process.cwd(),loader:'tsx'},bundle:true,format:'iife',define:{'import.meta.glob':'__testGlob'},banner:{js:'const __testGlob=()=>({});'},outfile:" + json.dumps(str(bundle)) + "});"
    subprocess.run(['node', '--input-type=module', '-e', build], cwd=ROOT / 'frontend', check=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        page = browser.new_page()
        page.set_content('<div id="chart" style="width:600px;height:400px"></div>')
        page.add_script_tag(path=str(bundle))
        result = page.evaluate("""async () => {
          const {echarts,exportImage,GpuScatter,originalChartOption,themedChartOption,readChartTheme,chartExportOptions}=harness;
          const chart=echarts.init(document.getElementById('chart'),undefined,{renderer:'canvas',width:600,height:400});
          const gpu=new GpuScatter(chart,document.getElementById('chart'));
          const option={animation:false,legend:{},xAxis:{min:0,max:5000},yAxis:{min:0,max:20},dataZoom:[{type:'inside',xAxisIndex:0}],series:[
            {name:'visible',type:'scatter',symbolSize:5,itemStyle:{color:'#ab1234',opacity:.8},data:Array.from({length:5000},(_,i)=>[i,i%20])},
            {name:'hidden',type:'scatter',itemStyle:{color:'#1234ab'},data:[[2500,10]]}
          ]};
          const downloads=[]; HTMLAnchorElement.prototype.click=function(){downloads.push({href:this.href,name:this.download});};
          const blobs=[]; URL.createObjectURL=blob=>{blobs.push(blob);return 'blob:test-export';};URL.revokeObjectURL=()=>{};
          const checks=[];
          try {
            for(const mode of ['canvas','webgl','fast-canvas']) {
              if(mode==='fast-canvas'){
                option.xAxis.max=12000;
                option.series[0].data=Array.from({length:12000},(_,i)=>[i,i%20]);
              }
              chart.setOption(gpu.apply(option,false,mode),{notMerge:true});
              if(document.getElementById('chart').dataset.renderer!==mode) throw Error(mode+' did not activate');
              chart.dispatchAction({type:'legendUnSelect',name:'hidden'});
              chart.dispatchAction({type:'dataZoom',startValue:1000,endValue:4000});
              exportImage(chart,'snapshot','png');
              const actual=downloads.at(-1);
              if(actual.name!=='snapshot.png') throw Error('PNG filename');
              const expected=echarts.init(document.createElement('div'),undefined,{renderer:'canvas',width:600,height:400});
              try {
                const theme=readChartTheme(),source=themedChartOption(originalChartOption(chart),theme);
                expected.setOption({...source,animation:false,series:source.series.map(series=>({...series,progressive:0}))});
                const data=expected.getModel().getSeriesByIndex(0).getData();
                if(source.series.some(series=>series.large))throw Error('Export retained batched point shapes');
                if(data.count()!==3001)throw Error(`Wrong zoom population: ${data.count()}`);
                if(actual.href!==expected.getDataURL(chartExportOptions(theme)))throw Error(`${mode}: PNG differs from complete independent Canvas render`);
                exportImage(chart,'snapshot','svg');
                const svg=await blobs.at(-1).text();
                const paths=svg.match(/<path[^>]+fill="#ab1234"[^>]*>/g)||[];
                if(paths.length!==3002)throw Error(`${mode}: SVG has ${paths.length} visible marks, expected 3001 points plus legend`);
                if(/<path[^>]+fill="#1234ab"/.test(svg))throw Error('Hidden series leaked into SVG');
                if(!svg.includes('fill-opacity="0.8"'))throw Error('Original point opacity was lost');
                if(chart.getOption().legend[0].selected.hidden!==false)throw Error('Export changed live legend');
                checks.push({mode,visiblePoints:data.count(),pngMatchesCompleteRender:true,svgVisibleMarks:paths.length});
              } finally { expected.dispose(); }
            }
            return checks;
          } finally {gpu.dispose();chart.dispose();}
        }""")
        print(json.dumps(result, indent=2))
        browser.close()
