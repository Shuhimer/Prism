import { Hexagon } from 'lucide-react';
import './prismBrand.css';

export function PrismBrand() {
  return (
    <span className="prism-brand" dir="ltr">
      <span className="prism-brand-mark" aria-hidden="true">
        <Hexagon size={23} fill="currentColor" strokeWidth={1.3} />
      </span>
      <span>prism<span className="prism-brand-dot">.</span></span>
    </span>
  );
}
