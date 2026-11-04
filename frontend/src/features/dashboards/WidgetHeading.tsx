import type { ReactNode } from 'react';
import { widgetTitleVisible, type Widget } from '../../types';
export function WidgetHeading({widget, children}: {widget: Widget; children?: ReactNode}) {
  return <div className={`widget-heading ${widgetTitleVisible(widget) ? '' : 'widget-heading-hidden'}`}>
    {widgetTitleVisible(widget) && <h3>{widget.config?.title}</h3>}
    <div className="widget-tools" data-export-ignore="true">{children}</div>
  </div>;
}
