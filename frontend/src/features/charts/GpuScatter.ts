import type { EChartsType } from 'echarts/core';
import type { EChartsOption } from 'echarts';

export const GPU_SCATTER_THRESHOLD = 1000;
export type ChartRendererMode = 'auto' | 'webgl' | 'canvas';
export const isSoftwareRenderer = (name: string) => /swiftshader|llvmpipe|softpipe|software|microsoft basic|warp/i.test(name);
type Series = { coordinateSystem?:string; xAxisIndex?:number; yAxisIndex?:number; name?: string; type?: string; data?: unknown[]; symbolSize?: number | ((value: number[]) => number); itemStyle?: { opacity?: number }; emphasis?: object };
export function gpuScatterEligible(option: EChartsOption, interacting = false, threshold = GPU_SCATTER_THRESHOLD) {
  const series = (Array.isArray(option.series) ? option.series : [option.series]).filter(Boolean) as Series[];
  return !interacting && series.length > 0 && series.every(item => item.type === 'scatter' && (!item.coordinateSystem || item.coordinateSystem==='cartesian2d') && !item.xAxisIndex && !item.yAxisIndex) && series.reduce((n, item) => n + (item.data?.length || 0), 0) >= threshold;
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
  private indices: [number, number][] = [];
  private previousHoverIndex = -1;
  private program: WebGLProgram | null = null;
  private buffer: WebGLBuffer | null = null;
  private option: EChartsOption | null = null;
  private active = false;
  private started = 0;
  private failed = false;
  private software = false;
  private hovered: [number, number] | null = null;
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
  invalidate = () => { this.geometry = null; };
  private refresh = () => { this.draw(); if (this.started) { this.host.dataset.renderMs = (performance.now() - this.started).toFixed(2); this.host.dataset.renderSequence = String(Number(this.host.dataset.renderSequence || 0) + 1); this.started = 0; } };
  private over = (event: unknown) => { const item = event as { seriesIndex?: number; dataIndex?: number }; this.hovered = item.seriesIndex != null && item.dataIndex != null ? [item.seriesIndex, item.dataIndex] : null; this.draw(); };
  private out = () => { this.hovered = null; this.draw(); };
  private lost = (event: Event) => { event.preventDefault(); this.failed = true; this.active = false; this.started = performance.now(); this.canvas.style.display = 'none'; this.host.dataset.renderer = 'canvas'; this.onRenderer?.('canvas'); if (this.option) this.chart.setOption(originalChartOption(this.chart), { notMerge: true }); };
  apply(option: EChartsOption, interacting = false, mode: ChartRendererMode = 'auto') {
    this.started = performance.now();
    originals.set(this.chart, option); this.option = option;
    const eligible = mode !== 'canvas' && gpuScatterEligible(option, interacting, mode === 'webgl' ? 1 : GPU_SCATTER_THRESHOLD);
    if (eligible && !this.program && !this.failed) this.initialize(mode);
    this.geometry = null;
    this.active = Boolean(this.gl && this.program && !this.failed && eligible && (mode === 'webgl' || !this.software));
    this.host.dataset.renderer = this.active ? 'webgl' : 'canvas';
    this.onRenderer?.(this.active ? 'webgl' : 'canvas');
    this.canvas.style.display = this.active ? 'block' : 'none';
    if (!this.active) return option;
    const series = (Array.isArray(option.series) ? option.series : [option.series]) as Series[];
    return { ...option, series: series.map(item => ({ ...item, itemStyle: { ...item.itemStyle, opacity: 0 }, emphasis: { ...item.emphasis, itemStyle: { opacity: 0 } } })) } as EChartsOption;
  }
  private draw = () => {
    if (!this.active || !this.gl || !this.program || !this.option) return;
    const gl = this.gl, width = this.chart.getWidth(), height = this.chart.getHeight();
    if (!width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    const w = Math.round(width * ratio), h = Math.round(height * ratio);
    if (this.canvas.width !== w || this.canvas.height !== h) { this.geometry = null; this.canvas.width = w; this.canvas.height = h; }
    this.canvas.style.width = `${width}px`; this.canvas.style.height = `${height}px`;
    gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const points: number[] = [];
    const series = (Array.isArray(this.option.series) ? this.option.series : [this.option.series]) as Series[];
    const ctx = document.createElement('canvas').getContext('2d')!;
    const colors = new Map<string, Uint8ClampedArray>();
    const legends = this.chart.getOption().legend as { selected?: Record<string, boolean> }[] | undefined;
    const maxSize = gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE)[1];
    const geometryChanged = !this.geometry;
    if (!this.geometry) {
    this.indices = [];
    series.forEach((item, seriesIndex) => item.data?.forEach((datum, dataIndex) => {
      if (item.name && legends?.some(legend => legend.selected?.[item.name!] === false)) return;
      const record = datum as { value?: number[]; itemStyle?: { color?: string; opacity?: number } };
      const value = Array.isArray(datum) ? datum as number[] : record.value;
      if (!value || !Number.isFinite(value[0]) || !Number.isFinite(value[1])) return;
      const pixel = this.chart.convertToPixel({ seriesIndex }, value) as number[];
      if (!pixel || !this.chart.containPixel({ gridIndex: 0 }, pixel)) return;
      // ECharts resolves palette and per-point colors, including legend filtering.
      const fill = this.chart.getVisual({ seriesIndex, dataIndex }, 'color') as string | undefined;
      if (!fill) return;
      let rgba = colors.get(fill);
      if (!rgba) { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = fill; ctx.fillRect(0, 0, 1, 1); rgba = ctx.getImageData(0, 0, 1, 1).data; colors.set(fill, rgba); }
      const size = typeof item.symbolSize === 'function' ? item.symbolSize(value) : item.symbolSize ?? 8;
      this.indices.push([seriesIndex, dataIndex]);
      points.push(pixel[0] / width * 2 - 1, 1 - pixel[1] / height * 2, Math.min(maxSize, size * ratio), rgba[0] / 255, rgba[1] / 255, rgba[2] / 255, rgba[3] / 255 * (record.itemStyle?.opacity ?? item.itemStyle?.opacity ?? 1));
    }));
    this.geometry = new Float32Array(points);
    }
    const vertices = this.geometry;
    gl.useProgram(this.program);
    ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--text-muted').trim() || '#737b91'; ctx.fillRect(0, 0, 1, 1);
    const outline = ctx.getImageData(0, 0, 1, 1).data; gl.uniform3f(gl.getUniformLocation(this.program, 'outline'), outline[0] / 255, outline[1] / 255, outline[2] / 255);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer);
    if (geometryChanged) { gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.DYNAMIC_DRAW); this.previousHoverIndex = -1; }
    const hoveredIndex = this.hovered ? this.indices.findIndex(item => item[0] === this.hovered![0] && item[1] === this.hovered![1]) : -1;
    if (hoveredIndex !== this.previousHoverIndex) {
      if (this.previousHoverIndex >= 0) gl.bufferSubData(gl.ARRAY_BUFFER, (this.previousHoverIndex * 7 + 2) * 4, new Float32Array([vertices[this.previousHoverIndex * 7 + 2]]));
      if (hoveredIndex >= 0) gl.bufferSubData(gl.ARRAY_BUFFER, (hoveredIndex * 7 + 2) * 4, new Float32Array([Math.min(maxSize, vertices[hoveredIndex * 7 + 2] + 3 * ratio)]));
      this.previousHoverIndex = hoveredIndex;
    }
    for (const [name, size, offset] of [['position', 2, 0], ['size', 1, 2], ['color', 4, 3]] as const) { const location = gl.getAttribLocation(this.program, name); gl.enableVertexAttribArray(location); gl.vertexAttribPointer(location, size, gl.FLOAT, false, 28, offset * 4); }
    gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.drawArrays(gl.POINTS, 0, vertices.length / 7);
    this.host.dataset.gpuPoints = String(vertices.length / 7);
    this.host.dataset.gpuError = String(gl.getError());
  };
  dispose() { this.chart.off('finished', this.refresh); this.chart.off('datazoom', this.invalidate); this.chart.off('legendselectchanged', this.invalidate); this.chart.off('mouseover', this.over); this.chart.off('mouseout', this.out); this.canvas.removeEventListener('webglcontextlost', this.lost); this.gl?.deleteBuffer(this.buffer); this.gl?.deleteProgram(this.program); this.gl?.getExtension('WEBGL_lose_context')?.loseContext(); this.canvas.remove(); originals.delete(this.chart); }
}
