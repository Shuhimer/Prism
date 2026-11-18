# Source provider marks

These five SVGs are vendored unchanged from [Devicon v2.16.0](https://github.com/devicons/devicon/tree/v2.16.0), under the included [MIT license](./LICENSE). A copy of the license is also shipped in `public/third-party/devicon-LICENSE.txt` for built distributions. They are bundled locally; the application makes no external requests for icons. Provider names and marks remain the trademarks of their owners.

| Local file | Upstream file beneath `icons/` |
| --- | --- |
| postgresql.svg | postgresql/postgresql-plain.svg |
| mysql.svg | mysql/mysql-original.svg |
| mariadb.svg | mariadb/mariadb-original.svg |
| microsoftsqlserver.svg | microsoftsqlserver/microsoftsqlserver-plain.svg |
| sqlite.svg | sqlite/sqlite-plain.svg |

Canonical source URL prefix: `https://raw.githubusercontent.com/devicons/devicon/v2.16.0/`.

`SourceTypeIcon` renders these SVGs as decorative monochrome CSS masks using the surrounding text color for both light and dark themes. Full provider names remain visible in pickers. Connectors without a vendored mark use existing Lucide icons by family or function; unknown kinds use the plug fallback.

Oracle uses the semantic database glyph: the upstream wordmark was visually checked and was too small to read at the picker size.
