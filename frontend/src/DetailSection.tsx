import type { ReactNode } from 'react';
import { ChevronDown } from 'lucide-react';

/** Secondary context stays discoverable without competing with the primary task. */
export function DetailSection({ title, description, children, className = '' }: {
  title: string; description?: string; children: ReactNode; className?: string;
}) {
  return <details className={`detail-section ${className}`}>
    <summary><span>{title}</span><ChevronDown size={16} aria-hidden="true" /></summary>
    <div className="detail-section-body">
      {description && <p className="detail-description">{description}</p>}
      {children}
    </div>
  </details>;
}
