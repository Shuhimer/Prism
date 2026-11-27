import {tr} from '../../i18n';
import type {categoryValuePresentation} from './distribution';

type Presentation=ReturnType<typeof categoryValuePresentation>;
export function categoryValueLabel(presentation:Presentation){
 const notes=[
  presentation.leadingCount?tr`Leading whitespace: ${presentation.leadingCount}`:undefined,
  presentation.trailingCount?tr`Trailing whitespace: ${presentation.trailingCount}`:undefined,
 ].filter(Boolean);
 return {
  display:presentation.display,
  note:notes.join(' · '),
  accessibleLabel:notes.length?tr`Category value ${JSON.stringify(presentation.core)}; ${notes.join('; ')}.`:undefined,
 };
}
