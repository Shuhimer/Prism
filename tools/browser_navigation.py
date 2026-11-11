"""Open a destination through the user-selected hierarchical navigation."""
from playwright.sync_api import expect

def navigation_item(page,name):
    aliases={'데이터 연결·준비':'데이터 전처리','Data connections & preparation':'Data preprocessing','대시보드':'대시보드 빌더','Dashboard':'Dashboard builder'}
    aliases.update({'Statistical tests': 'Statistical inference & tests', 'Correlation & associations': 'Exploratory analysis & correlation', 'Regression & classification': 'Regression models', 'Clustering & dimension reduction': 'Cluster analysis', 'Time series & change detection': 'Time series analysis', 'Anomaly detection': 'Anomaly & change detection', '통계검정': '통계적 추론·검정', '기술통계·분포': '기술통계·분포', '상관·연관 분석': 'EDA·상관 분석', '회귀·분류': '회귀 분석', '군집·차원 축소': '군집 분석', '시계열·변화 탐지': '시계열 분석', '이상 탐지': '이상·변화 탐지'})
    name=aliases.get(name,name)
    data={'데이터 관리','데이터 탐색','데이터 전처리','데이터 관계 모델','Data management','Data explorer','Explore data','Data preprocessing','Dataset relationships','Data relationship model'}
    visual={'차트 빌더','Chart builder'}
    report={'대시보드 빌더','Dashboard builder','Dashboard'}
    index=0 if name in data else 1 if name in visual else 3 if name in report else 2
    nav=page.locator('.hierarchical-navigation')
    # The workspace shell and profile can hydrate after page.goto returns. Wait
    # for the chosen navigation mode before deciding whether its mobile drawer
    # needs opening; an eager is_visible() check races the initial render.
    expect(nav).to_be_attached(timeout=15000)
    if not nav.is_visible():
        mobile_toggle=page.locator('.mobile-toggle')
        library_handle=page.locator('.library-edge-handle')
        if mobile_toggle.is_visible():
            mobile_toggle.click()
        elif library_handle.is_visible():
            library_handle.click()
    expect(nav).to_be_visible()
    trigger=nav.locator(':scope > button').nth(index)
    if trigger.get_attribute('aria-expanded')!='true':trigger.click()
    return page.locator('#workspace-navigation-popup').get_by_role('button',name=name,exact=True)
