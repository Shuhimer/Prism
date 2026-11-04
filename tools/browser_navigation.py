"""Open a destination through the user-selected hierarchical navigation."""
from playwright.sync_api import expect

def navigation_item(page,name):
    aliases={'데이터 연결·준비':'데이터 전처리','Data connections & preparation':'Data preprocessing','대시보드':'대시보드 빌더','Dashboard':'Dashboard builder'}
    name=aliases.get(name,name)
    data={'데이터 관리','데이터 탐색','데이터 전처리','데이터 관계 모델','Data management','Data explorer','Explore data','Data preprocessing','Dataset relationships','Data relationship model'}
    visual={'차트 빌더','Chart builder'}
    report={'대시보드 빌더','Dashboard builder','Dashboard'}
    index=0 if name in data else 1 if name in visual else 3 if name in report else 2
    nav=page.locator('.hierarchical-navigation')
    if not nav.is_visible():page.locator('.mobile-toggle').click()
    expect(nav).to_be_visible()
    trigger=nav.locator(':scope > button').nth(index)
    if trigger.get_attribute('aria-expanded')!='true':trigger.click()
    return page.locator('#workspace-navigation-popup').get_by_role('button',name=name,exact=True)
