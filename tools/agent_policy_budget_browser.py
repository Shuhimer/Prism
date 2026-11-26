"""Check clearing a workspace run budget in the production policy form."""
import functools
import subprocess
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BUILD_FORM = """
import { build } from 'esbuild';
await build({
  stdin: {
    contents: `import {createRoot} from 'react-dom/client';
      import {AgentPolicy} from './src/features/ai/AgentPolicy';
      createRoot(document.getElementById('root')).render(<AgentPolicy/>);`,
    resolveDir: process.cwd(),
    loader: 'tsx'
  },
  bundle: true, format: 'esm', jsx: 'automatic',
  define: {'import.meta.glob': '__prismGlob'}, banner: {js: 'const __prismGlob=()=>({});'},
  outdir: process.argv[1], entryNames: 'app', loader: {'.css': 'css'}
});
"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_form(page, url):
    policy = {
        'allow_personal_models': True, 'restrict_destinations': False,
        'approved_origins': [], 'revision': 1, 'run_retention_days': 30,
        'run_max_calls': None, 'run_max_tokens': None, 'can_manage': True,
    }
    writes = []

    def handle(route):
        if route.request.method == 'PUT':
            writes.append(route.request.post_data_json)
            policy.update(writes[-1], revision=2)
        route.fulfill(json=policy)

    page.route('**/api/ai-models/policy', handle)
    page.goto(url)
    page.get_by_text('Workspace AI access policy', exact=True).click()
    calls = page.get_by_label('Maximum model calls per run')
    tokens = page.get_by_label('Maximum tokens per run')
    expect(calls).to_have_value('')
    expect(tokens).to_have_value('')
    calls.fill('25')
    tokens.fill('10000')
    calls.fill('')
    tokens.fill('')
    page.get_by_role('button', name='Save AI policy').click()
    expect(page.get_by_role('status')).to_contain_text('AI policy saved.')
    assert writes[0]['run_max_calls'] is None and writes[0]['run_max_tokens'] is None


def main():
    with tempfile.TemporaryDirectory(prefix='prism-policy-') as directory:
        subprocess.run(['node', '--input-type=module', '-e', BUILD_FORM, directory],
                       cwd=ROOT / 'frontend', check=True)
        (Path(directory) / 'index.html').write_text(
            '<html lang="en"><div id="root"></div><script type="module" src="/app.js"></script></html>')
        handler = functools.partial(Handler, directory=directory)
        with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
                    check_form(browser.new_page(locale='en-US'), f'http://127.0.0.1:{server.server_port}')
                    browser.close()
            finally:
                server.shutdown()


if __name__ == '__main__':
    main()
