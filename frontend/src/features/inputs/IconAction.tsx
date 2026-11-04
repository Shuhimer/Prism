import type { ButtonHTMLAttributes } from 'react';
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Copy, Download, Maximize2, Minimize2, RefreshCw, Scan, Trash2 } from 'lucide-react';
import './iconAction.css';

const icons = { down: ArrowDown, up: ArrowUp, previous: ChevronLeft, next: ChevronRight, copy: Copy, download: Download, expand: Maximize2, collapse: Minimize2, refresh: RefreshCw, fit: Scan, delete: Trash2 };
type Props = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'aria-label' | 'title'> & { label: string; icon: keyof typeof icons };
/** Familiar secondary actions keep a localized accessible name and a native hover hint. */
export function IconAction({ label, icon, className = '', type = 'button', ...props }: Props) {
  const Icon = icons[icon];
  return <button {...props} type={type} className={`icon-button action-icon ${className}`} aria-label={label} title={label} data-action-label={label}><Icon size={17} aria-hidden="true" focusable="false" /></button>;
}
