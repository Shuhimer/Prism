"""Large synthetic asset catalogs; no dataset queries or external services."""
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050})
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(navigation_position='left',show_library=True)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    datasets=[{'id':f'fixture-data-{i}','name':f'Library dataset {i:03d}','rows':1000000+i,'column_count':325,'created_at':'2026-01-01'} for i in range(250)]
    # The first item is real so the main workspace remains usable.
    existing=page.request.get(args.url+'/api/datasets').json();assert existing
    page.route('**/api/datasets',lambda route:route.fulfill(json=[existing[0],*datasets]) if route.request.method=='GET' else route.continue_())
    boards=[{'id':f'fixture-board-{i}','name':f'Library dashboard {i:03d}','widgets':[],'revision':1} for i in range(200)]
    page.route('**/api/dashboards',lambda route:route.fulfill(json=boards) if route.request.method=='GET' else route.continue_())
    page.goto(args.url.rstrip('/')+'/?view=work')
    library=page.locator('.sidebar-library');expect(library).to_be_visible()
    page.locator('#library-data-tab').click()
    listing=library.locator('.dataset-list')
    expect(listing.locator('button').first).to_be_visible()
    assert listing.evaluate('(n)=>n.clientHeight>220')
    assert listing.locator('button').count()<25
    listing.evaluate('(n)=>n.scrollTop=n.scrollHeight')
    expect(listing.get_by_role('button',name='Library dataset 249',exact=False)).to_be_visible()
    search=library.locator('input[type=search]');search.fill('dataset 249')
    expect(listing.locator('button')).to_have_count(1)
    search.fill('');library.locator('select').select_option('name')
    before=listing.evaluate('(n)=>n.clientHeight')
    library.locator('button[aria-pressed=false]').click()
    assert listing.evaluate('(n)=>n.clientHeight')>before+100
    expect(page.locator('.sidebar>nav')).to_be_visible()
    library.locator('button[aria-pressed=true]').click()
    expect(page.locator('.sidebar>nav')).to_be_visible()
    page.locator('#library-data-tab').focus();page.keyboard.press('ArrowRight')
    expect(page.locator('#library-boards-tab')).to_be_focused()
    expect(library.locator('.board-list')).to_be_visible()
    board_list=library.locator('.board-list')
    assert board_list.locator('button').count()<25
    board_list.evaluate('(n)=>n.scrollTop=n.scrollHeight')
    expect(board_list.get_by_role('button',name='Library dashboard 199',exact=False)).to_be_visible()
    search.fill('dashboard 199');expect(board_list.locator('button')).to_have_count(1);search.fill('')
    for width,height in [(1440,700),(390,844)]:
        page.set_viewport_size({'width':width,'height':height})
        if not page.locator('.sidebar').is_visible():page.locator('.mobile-toggle').click()
        page.locator('#library-data-tab').click()
        assert listing.evaluate('(n)=>n.clientHeight>=64')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        expect(library.locator('.upload-sidebar')).to_have_count(0)
        expect(library.locator('.library-toolbar button')).to_have_count(0)
        page.screenshot(path=f'/tmp/prism-library-{width}.png')
    assert not errors, errors
    browser.close()
    print('PASS: 250 dataset / 200 dashboard catalogs, bounded DOM, last item, search/sort, expanded list, keyboard tabs, short desktop/mobile layout')
