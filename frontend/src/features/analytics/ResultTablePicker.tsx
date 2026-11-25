import {SelectField} from '../inputs/SelectField';
import {t} from '../../i18n';
import type {ResultTable} from '../../types';
import './resultTablePicker.css';

type Props = {
  tables: ResultTable[];
  value: string;
  onChange: (index: string) => void;
};

export function ResultTablePicker({tables, value, onChange}: Props) {
  if (!tables.length) return null;
  if (tables.length === 1) return <span className="result-table-title">{t(tables[0].title)}</span>;

  const label = t('분석 결과 테이블');
  const options = tables.map((table, index) => ({value: String(index), label: t(table.title)}));
  if (options.length > 4) return <div className="result-table-search">
    <SelectField label={label} options={options} value={value} onChange={onChange} searchable required/>
  </div>;

  return <div className="result-table-choices" role="group" aria-label={label}>
    {options.map(option => <button key={option.value} type="button" className="button"
      data-table-index={option.value} aria-pressed={value === option.value}
      onClick={() => onChange(option.value)}>{option.label}</button>)}
  </div>;
}
