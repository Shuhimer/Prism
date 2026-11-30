# Icons and action labels

English · [한국어](ui-actions.ko.md)

Choose the label that lets someone predict the outcome.

| Control | When to use it | Examples |
| --- | --- | --- |
| Icon | Familiar secondary action with a clear target | Refresh, previous/next, zoom, fit, duplicate step, download configuration |
| Icon and text | Navigation, a primary action or creation | Settings, run analysis, report view, send to dashboard |
| Text | Similar choices or decisions with consequences | Build selected/all outputs, infer/change types, change access, permanently delete, save/cancel |

The shared `IconAction` supplies a translated accessible name and hover tooltip. Its default type is `button` so it does not submit a form. The target is 34 px for general input and 44 px on primary touch devices. It preserves visible keyboard focus and disabled conditions.

Preparation auto-layout and object shelf controls for placement and locating a widget use text to explain their effects. Node deletion can use a trash icon in the selected-node context. Dataset and permanent-deletion confirmations use text.

Implement secondary actions with `frontend/src/features/inputs/IconAction.tsx`. Agent actions and browser automation locate controls by accessible name.

## Explanatory text

Use one or two sentences for actions, defaults and constraints. Put detailed model compatibility in expandable help. Keep material distinctions visible, such as idle versus request timeout and default reasoning versus `none`. Show deletion impact, invalid input and analysis scope before the user commits. Apply the same rules to token and image settings, workflow navigation, table scrolling and saving analysis results. Missing translations fall back to English.
