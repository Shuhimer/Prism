# Language and time zone defaults

**English** · [한국어](localization.ko.md)

[Set your language and time zone](../localization.md)

## New workspaces

The Helm values `runtime.defaultLanguage` and `runtime.defaultTimezone` map to `PRISM_DEFAULT_LANGUAGE` and `PRISM_DEFAULT_TIMEZONE`. Both default to `system`. These values initialize new workspaces. Existing saved policies retain their values. Deployment migration includes the `localization-v1` extension.

The English dictionary ships in the base bundle. Other static dictionaries in `frontend/src/locales/*.json` load on demand and missing strings fall back to English. Arabic uses a right-to-left interface while charts, canvas coordinates and code retain left-to-right direction. Docker includes IANA time zone data, Noto and CJK fonts and dictionaries for report rendering.

## Maintain translations

- Extract UI and backend messages with `node scripts/extract-i18n.mjs` and `python tools/localization/extract_backend.py`.
- Generate catalogs offline with `tools/localization/generate_catalogs.py --model PATH`. The project used an int8 CTranslate2 conversion of M2M100 418M (MIT). Model weights and the translation engine are development tools. User data stays out of this workflow. [Model source](https://huggingface.co/gn64/M2M100_418M_CTranslate2)
- Maintain reviewed terms in `tools/localization/core_translations.py`. Long help and error messages include machine translations and benefit from native-language review.
- Run `node scripts/check-locales.mjs` to check UI keys, catalog parity in all 12 languages, placeholders and Korean text in English display values. After reviewing English terminology, use the generator's `--refresh-reviewed` option to refresh affected translations.
- Run `python scripts/localization-qa.py --url http://127.0.0.1:PORT` against a disposable local workspace. It registers test datasets and modifies profile preferences.

## Verification coverage

Unit and API tests cover profile and administrator policy, setting conflicts, workspace isolation, initialization and English fallback. PostgreSQL tests with two API instances cover shared settings, revision conflicts and upgrades. Browser checks cover live switching among the twelve languages, system time zone detection, mobile settings, RTL layout, retention of chart drafts and original dataset names, and English fallback after a language file fails to load.

Report capture waits for the selected language and time zone. A saved schedule retains those settings when the user's profile later changes.
