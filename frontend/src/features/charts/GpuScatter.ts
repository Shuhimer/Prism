import {frameTask} from '../../lib/async/frameTask';
import type { EChartsType } from 'echarts/core';
import type { EChartsOption } from 'echarts';

export const GPU_SCATTER_THRESHOLD = 1000;
export type ChartRendererMode = 'auto' | 'webgl' | 'canvas';
export const isSoftwareRenderer = (name: string) => /swiftshader|llvmpipe|softpipe|software|microsoft basic|warp/i.test(name);
type Series = { symbol?:unknown;coordinateSystem?:string; xAxisIndex?:number; yAxisIndex?:number; name?: string; type?: string; data?: unknown[]; symbolSize?: number | ((value: number[]) => number); itemStyle?: { opacity?: number }; emphasis?: object; silent?:boolean; showSymbol?:boolean; z?:number };
// Such lines render behind the points in Canvas and do not own hit targets.
const isPassiveLine = (series:Series) => series.type==='line'&&series.silent&&series.showSymbol===false&&series.z===1;
const isCartesianScatter = (series:Series) => series.type==='scatter'&&(!series.coordinateSystem||series.coordinateSystem==='cartesian2d')&&!series.xAxisIndex&&!series.yAxisIndex;
const getSeries = (option:EChartsOption) => (Array.isArray(option.series)?option.series:[option.series]).filter(Boolean) as Series[];
export function hasScatterRenderer(option:EChartsOption){
 const series=getSeries(option);
 return series.some(isCartesianScatter)&&series.every(item=>isCartesianScatter(item)||isPassiveLine(item));
}
/** This shader draws filled circles only; preserve other semantic glyphs in Canvas. */
export function gpuScatterEligible(option: EChartsOption, interacting = false, threshold = GPU_SCATTER_THRESHOLD) {
  if (interacting||!hasScatterRenderer(option)) return false;
  const series = getSeries(option).filter(isCartesianScatter);
  const points = series.reduce((n, item) => n + (item.data?.length || 0), 0);
  return points >= threshold && series.every(item => (item.symbol===undefined||item.symbol==='circle')
    && !item.data?.some(value=>value&&typeof value==='object'&&!Array.isArray(value)&&'symbol' in value&&(value as {symbol?:unknown}).symbol!=='circle'));
}
// Isolate ECharts internals behind feature checks. Its own affine matrix is
// absent for nonlinear/broken scales; unknown renderer versions use public APIs.
type ScatterRuntime = {
  coordinateSystem?: { type?: string; _transform?: number[]; getAxis: (axis: string) => { scale: { type: string; getExtent: () => number[] } }; getArea: () => { x: number; y: number; width: number; height: number } };
  getData?: () => { indexOfRawIndex: (index: number) => number; getItemVisual: (index: number, key: string) => Record<string, unknown>; getVisual: (key: string) => unknown };
};
export function scatterAccess(chart: EChartsType, seriesIndex: number) {
  let runtime: ScatterRuntime | undefined;
  try { runtime = (chart as unknown as { getModel?: () => { getSeriesByIndex: (index: number) => ScatterRuntime } }).getModel?.().getSeriesByIndex(seriesIndex); } catch { /* Public API fallback. */ }
  let project: ((x: number, y: number) => number[] | null) | undefined;
  let color: ((index: number) => unknown) | undefined;
  try {
    const coord = runtime?.coordinateSystem;
    const matrix = coord?._transform;
    if (coord?.type === 'cartesian2d' && matrix?.length === 6 && matrix.every(Number.isFinite)
      && ['x', 'y'].every(axis => ['interval', 'time'].includes(coord.getAxis(axis).scale.type))) {
      const area = coord.getArea();
      const m = matrix.slice();
      const x = coord.getAxis('x').scale.getExtent(), y = coord.getAxis('y').scale.getExtent();
      const probes = [[x[0], y[0]], [x[1], y[1]], [x[0] / 2 + x[1] / 2, y[0] / 2 + y[1] / 2]];
      // Validate the captured transform against the public API before using it.
      const valid = probes.every(value => {
        const pixel = chart.convertToPixel({ seriesIndex }, value) as number[];
        const px = m[0] * value[0] + m[2] * value[1] + m[4], py = m[1] * value[0] + m[3] * value[1] + m[5];
        return pixel?.length === 2 && Number.isFinite(px) && Number.isFinite(py) && Math.abs(px - pixel[0]) < 1e-6 && Math.abs(py - pixel[1]) < 1e-6;
      });
      if (valid && [area.x, area.y, area.width, area.height].every(Number.isFinite) && area.width > 0 && area.height > 0) {
        project = (x, y) => {
          const px = m[0] * x + m[2] * y + m[4], py = m[1] * x + m[3] * y + m[5];
          return px >= area.x && px <= area.x + area.width && py >= area.y && py <= area.y + area.height ? [px, py] : null;
        };
      }
    }
  } catch { /* Missing or incompatible runtime shape: public coordinate fallback. */ }
  try {
    const data = runtime?.getData?.(), drawType = data?.getVisual('drawType');
    if (data && typeof data.indexOfRawIndex === 'function' && typeof data.getItemVisual === 'function' && typeof drawType === 'string') {
      // Match getVisual's raw→filtered index lookup, including visualMap and
      // per-datum colors. Never infer uniform color from a sample of points.
      color = index => data.getItemVisual(data.indexOfRawIndex(index), 'style')?.[drawType];
    }
  } catch { /* Public visual fallback. */ }
  return { project, color };
}
/** Read legend state without getOption() cloning every plotted point. */
export function legendSelections(chart:EChartsType):{selected?:Record<string,boolean>}[]|undefined {
  try {
    const model=(chart as unknown as {getModel?:()=>{eachComponent?:(type:string,visit:(legend:{get:(name:string)=>Record<string,boolean>})=>void)=>void}}).getModel?.();
    if(typeof model?.eachComponent==='function'){
      const values:{selected?:Record<string,boolean>}[]=[];
      model.eachComponent('legend',legend=>values.push({selected:legend.get('selected')}));
      return values;
    }
  } catch { /* Fall back for unsupported ECharts runtimes. */ }
  return chart.getOption().legend as {selected?:Record<string,boolean>}[]|undefined;
}
const originals = new WeakMap<EChartsType, EChartsOption>();
export const originalChartOption = (chart: EChartsType): EChartsOption => {
  const current = chart.getOption() as EChartsOption, original = originals.get(chart);
  return original ? { ...current, series: original.series } : current;
};

// ECharts retains its transparent point hit targets, axes, tooltip and legend. Only
// the point rasterization moves to WebGL; brush/selected states use Canvas.
export class GpuScatter {
  private canvas: HTMLCanvasElement;
  private gl: WebGLRenderingContext | null = null;
  private geometry: Float32Array | null = null;
  private layout: { width: number; height: number; ratio: number } | null = null;
  private indices: Int32Array[] = [];
  private colorContext: CanvasRenderingContext2D | null = null;
  private previousHoverIndex = -1;
  private readonly hoverPointSize = new Float32Array(1);
  private program: WebGLProgram | null = null;
  private buffer: WebGLBuffer | null = null;
  private locations: {outline:WebGLUniformLocation|null;position:number;size:number;color:number}|null=null;
  private pointSizeLimit:number|undefined;
  private option: EChartsOption | null = null;
  private active = false;
  private started = 0;
  private failed = false;
  private software = false;
  private hovered: [number, number] | null = null;
  private hoverTask:ReturnType<typeof frameTask>|null=null;
  private outline:number[]|null=null;
  constructor(private chart: EChartsType, private host: HTMLDivElement, private onRenderer?: (renderer: 'webgl' | 'canvas') => void) {
    this.canvas = document.createElement('canvas');
    this.canvas.setAttribute('aria-hidden', 'true');
    Object.assign(this.canvas.style, { position: 'absolute', inset: '0', pointerEvents: 'none', zIndex: '1', display: 'none' });
    host.appendChild(this.canvas);
    this.canvas.addEventListener('webglcontextlost', this.lost);
    chart.on('finished', this.refresh);
    chart.on('datazoom', this.invalidate);
    chart.on('legendselectchanged', this.invalidate);
    chart.on('mouseover', this.over);
    chart.on('mouseout', this.out);
  }
  private initialize(mode: ChartRendererMode) {
    try { this.gl ||= this.canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, antialias: false }); } catch { this.failed = true; return; }
    if (!this.gl) { this.failed = true; return; }
    if (this.gl) {
      const gl = this.gl;
      const debug = gl.getExtension('WEBGL_debug_renderer_info');
      this.software = isSoftwareRenderer(String(gl.getParameter(debug ? debug.UNMASKED_RENDERER_WEBGL : gl.RENDERER)));
      this.host.dataset.gpuImplementation = this.software ? 'software' : 'hardware-or-unidentified';
      if (this.software && mode === 'auto') return;
      const shader = (type: number, source: string) => {
        const value = gl.createShader(type)!; gl.shaderSource(value, source); gl.compileShader(value);
        if (!gl.getShaderParameter(value, gl.COMPILE_STATUS)) { gl.deleteShader(value); throw Error('WebGL shader compilation failed'); }
        return value;
      };
      try {
        const vertex = shader(gl.VERTEX_SHADER, 'attribute vec2 position; attribute float size; attribute vec4 color; varying vec4 tint; void main(){gl_Position=vec4(position,0.,1.);gl_PointSize=size;tint=color;}');
        const fragment = shader(gl.FRAGMENT_SHADER, 'precision mediump float; varying vec4 tint; uniform vec3 outline; void main(){float r=length(gl_PointCoord-vec2(.5));if(r>.5)discard;gl_FragColor=vec4(mix(tint.rgb,outline,smoothstep(.38,.47,r)),tint.a*(1.-smoothstep(.43,.5,r)));}');
        this.program = gl.createProgram()!; gl.attachShader(this.program, vertex); gl.attachShader(this.program, fragment); gl.linkProgram(this.program); gl.deleteShader(vertex); gl.deleteShader(fragment);
        if (!gl.getProgramParameter(this.program, gl.LINK_STATUS)) throw Error('WebGL link failed');
        this.buffer = gl.createBuffer();
      } catch { this.failed = true; }
    }
  }
  invalidate = () => {
    this.hoverTask?.cancel();
    this.geometry = null;
    this.hovered = null;
  };
  private refresh = () => { this.hoverTask?.cancel(); this.draw(); if (this.started) { this.host.dataset.renderMs = (performance.now() - this.started).toFixed(2); this.host.dataset.renderSequence = String(Number(this.host.dataset.renderSequence || 0) + 1); this.started = 0; } };
  private requestHover() {
    if(!this.active||!this.geometry)return;
    this.hoverTask ||= frameTask(()=>this.draw());this.hoverTask.request(undefined);
  }
  private over = (event: unknown) => {
    const item=event as {seriesIndex?:number;dataIndex?:number};
    const next:[number,number]|null=item.seriesIndex!=null&&item.dataIndex!=null?[item.seriesIndex,item.dataIndex]:null;
    if(next?.[0]===this.hovered?.[0]&&next?.[1]===this.hovered?.[1])return;
    this.hovered=next;this.requestHover();
  };
  private out = () => {if(!this.hovered)return;this.hovered=null;this.requestHover();};
  private lost = (event: Event) => { this.hoverTask?.cancel(); event.preventDefault(); this.failed = true; this.active = false; this.started = performance.now(); this.canvas.style.display = 'none'; this.host.dataset.renderer = 'canvas'; this.onRenderer?.('canvas'); if (this.option) this.chart.setOption(originalChartOption(this.chart), { notMerge: true }); };
  private canRender(option: EChartsOption, interacting: boolean, mode: ChartRendererMode) {
    if (interacting || mode === 'canvas' || this.failed || (mode === 'auto' && this.software)) return false;
    if (!gpuScatterEligible(option, false, mode === 'webgl' ? 1 : GPU_SCATTER_THRESHOLD)) return false;
    if (!this.program) this.initialize(mode);
    return Boolean(this.gl && this.program && !this.failed);
  }
  private renderOption(option: EChartsOption, active: boolean) {
    this.outline=null;
    this.started = performance.now();
    originals.set(this.chart, option); this.option = option;
    this.invalidate();
    this.active = active;
    this.host.dataset.renderer = this.active ? 'webgl' : 'canvas';
    this.onRenderer?.(this.active ? 'webgl' : 'canvas');
    this.canvas.style.display = this.active ? 'block' : 'none';
    if (!this.active) return option;
    return { ...option, series: getSeries(option).map(item => item.type==='scatter'?{ ...item, itemStyle: { ...item.itemStyle, opacity: 0 }, emphasis: { ...item.emphasis, itemStyle: { opacity: 0 } } }:item) } as EChartsOption;
  }
  apply(option: EChartsOption, interacting = false, mode: ChartRendererMode = 'auto') {
    return this.renderOption(option, this.canRender(option, interacting, mode));
  }
  updateRenderer(interacting: boolean, mode: ChartRendererMode) {
    if (!this.option) return null;
    const active = this.canRender(this.option, interacting, mode);
    if (active === this.active) return null;
    // A renderer transition preserves the chart's current legend and zoom state.
    return this.renderOption(originalChartOption(this.chart), active);
  }
  private draw = () => {
    if (!this.active || !this.gl || !this.program || !this.option) return;
    const gl = this.gl, width = this.chart.getWidth(), height = this.chart.getHeight();
    if (!width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    const w = Math.round(width * ratio), h = Math.round(height * ratio);
    if (this.layout?.width !== width || this.layout.height !== height || this.layout.ratio !== ratio) {
      if (this.layout) this.invalidate();
      this.layout = { width, height, ratio };
      if (this.canvas.width !== w) this.canvas.width = w;
      if (this.canvas.height !== h) this.canvas.height = h;
      this.canvas.style.width = `${width}px`; this.canvas.style.height = `${height}px`;
      gl.viewport(0, 0, w, h);
    }
    const geometryChanged = !this.geometry;
    const maxSize = this.pointSizeLimit ??= gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE)[1];
    if (!this.geometry) {
      const ctx = this.colorContext ||= document.createElement('canvas').getContext('2d')!;
      const series = getSeries(this.option);
      const colors = new Map<string, Uint8ClampedArray>();
      const legends = legendSelections(this.chart);
      const points = new Float32Array(series.reduce((count, item) => count + (item.type==='scatter'?item.data?.length||0:0), 0) * 7);
      let pointCount = 0;
      this.indices = series.map(item => new Int32Array(item.type==='scatter'?item.data?.length||0:0).fill(-1));
      series.forEach((item, seriesIndex) => {
        if (item.type!=='scatter'||item.name&&legends?.some(legend => legend.selected?.[item.name!] === false)) return;
        const access = scatterAccess(this.chart, seriesIndex);
        item.data?.forEach((datum, dataIndex) => {
          const record = datum as { value?: number[]; itemStyle?: { color?: string; opacity?: number } };
          const value = Array.isArray(datum) ? datum as number[] : record.value;
          if (!value || !Number.isFinite(value[0]) || !Number.isFinite(value[1])) return;
          const pixel = access.project ? access.project(value[0], value[1]) : this.chart.convertToPixel({ seriesIndex }, value) as number[];
          if (!pixel || (!access.project && !this.chart.containPixel({ gridIndex: 0 }, pixel))) return;
          // ECharts resolves palette and per-point colors, including legend filtering.
          const fill = (access.color ? access.color(dataIndex) : this.chart.getVisual({ seriesIndex, dataIndex }, 'color')) as string | undefined;
          if (!fill) return;
          let rgba = colors.get(fill);
          if (!rgba) { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = fill; ctx.fillRect(0, 0, 1, 1); rgba = ctx.getImageData(0, 0, 1, 1).data; colors.set(fill, rgba); }
          const size = typeof item.symbolSize === 'function' ? item.symbolSize(value) : item.symbolSize ?? 8;
          this.indices[seriesIndex][dataIndex] = pointCount;
          const offset = pointCount++ * 7;
          points[offset] = pixel[0] / width * 2 - 1;
          points[offset + 1] = 1 - pixel[1] / height * 2;
          points[offset + 2] = Math.min(maxSize, size * ratio);
          points[offset + 3] = rgba[0] / 255;
          points[offset + 4] = rgba[1] / 255;
          points[offset + 5] = rgba[2] / 255;
          points[offset + 6] = rgba[3] / 255 * (record.itemStyle?.opacity ?? item.itemStyle?.opacity ?? 1);
        });
      });
      this.geometry = points.subarray(0, pointCount * 7);

      const locations=this.locations ||= {outline:gl.getUniformLocation(this.program,'outline'),position:gl.getAttribLocation(this.program,'position'),size:gl.getAttribLocation(this.program,'size'),color:gl.getAttribLocation(this.program,'color')};
      gl.useProgram(this.program);
      if(!this.outline){
        ctx.clearRect(0,0,1,1);ctx.fillStyle=getComputedStyle(document.documentElement).getPropertyValue('--text-muted').trim()||'#737b91';ctx.fillRect(0,0,1,1);
        this.outline=Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3).map(value=>value/255);
      }
      gl.uniform3f(locations.outline,this.outline[0],this.outline[1],this.outline[2]);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer);
      gl.bufferData(gl.ARRAY_BUFFER, this.geometry, gl.DYNAMIC_DRAW);
      this.previousHoverIndex = -1;
      for (const [name, size, offset] of [['position', 2, 0], ['size', 1, 2], ['color', 4, 3]] as const) { const location = locations[name]; gl.enableVertexAttribArray(location); gl.vertexAttribPointer(location, size, gl.FLOAT, false, 28, offset * 4); }
      gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.clearColor(0, 0, 0, 0);
      this.host.dataset.gpuPoints = String(pointCount);
    }

    const vertices = this.geometry;
    const previousHoverIndex = this.previousHoverIndex;
    const nextHoverIndex = this.hovered ? (this.indices[this.hovered[0]]?.[this.hovered[1]] ?? -1) : -1;
    if (!geometryChanged && nextHoverIndex === previousHoverIndex) return;
    for (const [index, grow] of [[previousHoverIndex, 0], [nextHoverIndex, 3 * ratio]]) {
      if (index < 0) continue;
      const sizeOffset = index * 7 + 2;
      this.hoverPointSize[0] = Math.min(maxSize, vertices[sizeOffset] + grow);
      gl.bufferSubData(gl.ARRAY_BUFFER, sizeOffset * Float32Array.BYTES_PER_ELEMENT, this.hoverPointSize);
    }
    this.previousHoverIndex = nextHoverIndex;
    let partialPaint = false;
    if (!geometryChanged) {
      // Scissor the preserved framebuffer while keeping the original blending order.
      let left = w, bottom = h, right = 0, top = 0;
      for (const index of [previousHoverIndex, nextHoverIndex]) {
        if (index < 0) continue;
        const offset = index * 7;
        const x = (vertices[offset] + 1) * w / 2, y = (vertices[offset + 1] + 1) * h / 2;
        // Leave one pixel on each side for point rasterization rounding.
        const radius = Math.max(1, Math.min(maxSize, vertices[offset + 2] + 3 * ratio)) / 2 + 1;
        left = Math.min(left, Math.max(0, Math.floor(x - radius)));
        bottom = Math.min(bottom, Math.max(0, Math.floor(y - radius)));
        right = Math.max(right, Math.min(w, Math.ceil(x + radius)));
        top = Math.max(top, Math.min(h, Math.ceil(y + radius)));
      }
      if (right > left && top > bottom && (right - left) * (top - bottom) < w * h) {
        gl.scissor(left, bottom, right - left, top - bottom);
        gl.enable(gl.SCISSOR_TEST);
        partialPaint = true;
      }
    }
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.POINTS, 0, vertices.length / 7);
    if (partialPaint) gl.disable(gl.SCISSOR_TEST);
    this.host.dataset.gpuError = String(gl.getError());
  };
  dispose() { this.hoverTask?.cancel(); this.chart.off('finished', this.refresh); this.chart.off('datazoom', this.invalidate); this.chart.off('legendselectchanged', this.invalidate); this.chart.off('mouseover', this.over); this.chart.off('mouseout', this.out); this.canvas.removeEventListener('webglcontextlost', this.lost); this.gl?.deleteBuffer(this.buffer); this.gl?.deleteProgram(this.program); this.gl?.getExtension('WEBGL_lose_context')?.loseContext(); this.canvas.remove(); originals.delete(this.chart); }
}
