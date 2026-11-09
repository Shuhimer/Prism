"""Exercise the actual Home -> Open workspace link in dev or built UI."""
import argparse
import json
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    expect.set_options(timeout=30000)
    with httpx.Client(base_url=args.url,timeout=30,trust_env=False) as client:
        profile=client.get('/api/me');profile.raise_for_status();profile=profile.json()
        profile['preferences'].update(language='en',auto_recommend=False)
        client.patch('/api/me',json={key:profile[key] for key in ('display_name','preferences','revision')}).raise_for_status()
    report={'url':args.url,'page_errors':[],'checks':[]}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
        try:
            page.goto(args.url)
            page.get_by_role('link',name='Open workspace',exact=True).click()
            expect(page.locator('.app-shell')).to_be_visible()
            expect(page.get_by_text('Unable to load this screen. Reload and try again.',exact=True)).to_have_count(0)
            report['checks'].append('Actual home link opens an empty workspace')
            page.screenshot(path=str(args.output/'workspace.png'),full_page=True)
            navigation_item(page,'Data preprocessing').click()
            expect(page.locator('.react-flow')).to_be_visible()
            navigation_item(page,'Data relationship model').click()
            expect(page.locator('.react-flow')).to_be_visible()
            page.get_by_role('button',name='Open settings',exact=True).click()
            expect(page.locator('.settings-dialog .settings-navigation')).to_be_visible()
            page.locator('.settings-dialog > header .icon-button').click()
            report['checks'].append('Deferred preprocessing, relationships and settings open')
            assert not report['page_errors'],report['page_errors']
            report['passed']=True
        except BaseException:
            report['passed']=False;page.screenshot(path=str(args.output/'failure.png'),full_page=True);raise
        finally:
            browser.close();(args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f'Home/workspace browser passed: {args.output}')


if __name__=='__main__':main()
