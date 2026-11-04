import type { ReactNode } from 'react';
import type { Widget } from '../../types';
export function WidgetHeading({widget, children}: {widget: Widget; children?: ReactNode}) {
  return <div className={`widget-heading ${widget.showTitle === true ? '' : 'widget-heading-hidden'}`}>
    {widget.showTitle === true && <h3>{widget.config?.title}</h3>}
    <div className="widget-tools" data-export-ignore="true">{children}</div>
  </div>;
}
