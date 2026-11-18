import {Plus} from 'lucide-react';
import {t} from '../../i18n';
import type {RestResource} from './connectionForm';

export function RestResourceFields({rows, onChange}: {
  rows: RestResource[];
  onChange: (rows: RestResource[]) => void;
}) {
  function update(index: number, key: keyof RestResource, value: string) {
    onChange(rows.map((row, i) => i === index ? {...row, [key]: value} : row));
  }
  return (
    <section className="connection-wide rest-resources" aria-label={t('API resources')}>
      <strong>{t('API resources')}</strong>
      {rows.map((row, index) => (
        <div className="rest-resource-row" key={index}>
          <label className="field">
            <span>{t('Resource name')}</span>
            <input value={row.name} placeholder="orders" onChange={event => update(index, 'name', event.target.value)}/>
          </label>
          <label className="field">
            <span>{t('Resource path')}</span>
            <input value={row.path} placeholder="/orders" onChange={event => update(index, 'path', event.target.value)}/>
          </label>
          <button type="button" className="button" onClick={() => onChange(rows.filter((_, i) => i !== index))}>
            {t('Remove resource')}
          </button>
        </div>
      ))}
      <small>{t('Paths start with / and are relative to the base URL. Do not include query strings.')}</small>
      <button className="button" type="button" onClick={() => onChange([...rows, {name: '', path: ''}])}>
        <Plus size={14}/>{t('Add resource')}
      </button>
    </section>
  );
}
