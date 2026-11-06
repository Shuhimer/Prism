import { t } from './i18n';
import { type ReactNode } from 'react';
import { Database, LoaderCircle } from 'lucide-react';
export { VirtualTable as Table } from './features/tables/VirtualTable';
export type { TableViewport, TableProps } from './features/tables/VirtualTable';
export {SelectField} from './features/inputs/SelectField';

export function Empty({ title, children }: { title: string; children?: ReactNode }) { return <div className="empty"><div className="empty-icon"><Database size={28} /></div><h3>{title}</h3><p>{children}</p></div>; }
export function Loading({ text = t("데이터를 준비하고 있습니다…") }: { text?: string }) { return <div className="loading"><LoaderCircle className="spin" size={22} /><span>{text}</span></div>; }
