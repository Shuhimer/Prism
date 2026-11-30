# Language and time zone

English · [한국어](localization.ko.md)

Prism supports English, Korean, Japanese, Simplified Chinese, German, Spanish, French, Portuguese, Russian, Arabic, Hindi and Italian.

The **User guide** link on Home opens the Korean edition when your display language is Korean. All other display languages open the English guide. You can switch editions at the top of either page.

## Set your preferences

Open **Settings → Personal settings → Display and analysis**. Choose your display language and time zone, then save. The same page controls the theme and menu placement.

| Choice | Value used |
| --- | --- |
| Workspace default | Defaults saved by the workspace administrator |
| System | Browser language preferences and IANA time zone |
| Explicit choice | Your selected language and zone, retained across changes to workspace defaults |

## Workspace defaults and fallback

New workspaces default to System. Unsupported languages and missing translations fall back to English. Invalid time zones fall back to UTC. Administrators can change defaults in **Workspace administration → Language and time zone**. Open sessions following the workspace default pick up changes within one minute. Personal overrides remain independent.

## Timestamps and scheduled reports

Operational, access, analysis and delivery timestamps appear in the selected zone. Stored UTC instants, dataset names and values, user titles, Markdown, Python and SQL remain as authored. Time-series data retains its source semantics and existing UTC axes.

New report schedules save a concrete IANA time zone and language from the current screen. Workers have no browser in which to resolve System. A direct API request that omits the zone defaults to UTC. Existing schedules keep their saved zone across preference changes. ZoneInfo accounts for daylight saving. The capture time in report email is explicitly UTC.

[Report schedules](report-schedules.md) · [Deployment defaults and translation catalogs](reference/localization.md)
