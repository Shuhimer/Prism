"""Disposable UI checks for profile drafts, AI setup and chart/table scrolling."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-ux-recovery');args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(args.url+'/?view=work')
 p.get_by_role('button',name='설정 열기',exact=True).click()
 name=p.get_by_label('표시 이름',exact=True);original=name.input_value();name.fill('unsaved UX draft')
 p.get_by_role('button',name='설정 닫기',exact=True).click()
 confirm=p.get_by_role('alertdialog',name='저장하지 않은 설정',exact=True);expect(confirm).to_be_visible()
 p.screenshot(path=str(out/'01-discard-choice.png'))
 confirm.get_by_role('button',name='계속 편집',exact=True).click();expect(name).to_have_value('unsaved UX draft')
 p.keyboard.press('Escape');expect(confirm).to_be_visible();p.keyboard.press('Escape');expect(name).to_have_value('unsaved UX draft')
 p.get_by_role('button',name='설정 새로고침',exact=True).click();expect(confirm).to_be_visible()
 confirm.get_by_role('button',name='변경사항 버리기',exact=True).click();expect(name).to_have_value(original)
 p.get_by_role('button',name='설정 닫기',exact=True).click();expect(p.locator('.settings-dialog')).to_have_count(0)
 p.get_by_role('button',name='AI 에이전트',exact=True).click()
 p.locator('.agent-empty').get_by_role('button',name='AI 모델 설정',exact=True).click()
 expect(p.locator('.settings-dialog')).to_be_visible();expect(p.locator('.agent-models-content')).to_be_visible()
 p.get_by_role('button',name='설정 닫기',exact=True).click();p.get_by_role('button',name='에이전트 닫기',exact=True).click()
 navigation_item(p,'차트 빌더').click()
 expect(p.locator('.chart-gallery')).to_be_visible()
 p.locator('.data-preview').get_by_role('button',name='펼치기',exact=True).click()
 expect(p.locator('#builder-data-preview')).to_be_visible();expect(p.locator('.builder-main')).to_have_css('position','static')
 p.set_viewport_size({'width':1440,'height':600});expect(p.locator('.builder-main')).to_have_css('position','static')
 p.screenshot(path=str(out/'02-short-viewport.png'))
 assert not errors,errors
 b.close();print('PASS: discard/keep/Escape/refresh, direct AI setup, short-screen and expanded-table scrolling')
