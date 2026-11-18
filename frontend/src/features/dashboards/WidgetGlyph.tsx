import {ChartNoAxesColumn, FileText, FlaskConical, Image, Layers, Sparkles, Table2, Type} from 'lucide-react';
import {t} from '../../i18n';
import {chartKinds, type Widget} from '../../types';
import {ChartThumbnail} from '../charts/ChartThumbnail';

const widgetKinds = {
  table: {Icon: Table2, label: '테이블'},
  analysis: {Icon: FlaskConical, label: '분석 결과'},
  agent: {Icon: Sparkles, label: 'AI 인사이트'},
  text: {Icon: Type, label: '텍스트'},
  markdown: {Icon: FileText, label: 'Markdown'},
  image: {Icon: Image, label: '이미지'},
  background: {Icon: Layers, label: '배경'},
} as const;

const knownCharts = new Set<string>(chartKinds);

export function widgetKindLabel(widget: Pick<Widget, 'kind'>) {
  const kind = widget.kind;
  return kind && Object.hasOwn(widgetKinds, kind)
    ? t(widgetKinds[kind as keyof typeof widgetKinds].label)
    : t('차트');
}

export function widgetTitle(widget: Widget) {
  if (widget.kind === 'text' || widget.kind === 'markdown') {
    return (widget.content || widgetKindLabel(widget)).split('\n')[0].replace(/^#+\s*/, '').slice(0, 50);
  }
  return widget.config?.title || widgetKindLabel(widget);
}

export function WidgetGlyph({widget, size}: {widget: Widget; size: number}) {
  const {kind, config} = widget;
  if ((!kind || kind === 'chart') && config && knownCharts.has(config.kind)) {
    return <ChartThumbnail kind={config.kind}/>;
  }
  const Icon = kind && Object.hasOwn(widgetKinds, kind) ? widgetKinds[kind as keyof typeof widgetKinds].Icon : ChartNoAxesColumn;
  return <Icon size={size} aria-hidden="true" focusable="false"/>;
}
