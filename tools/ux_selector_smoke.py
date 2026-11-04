"""Interactive selector regression against the local Vite dev server."""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1100,'height':900})
    page.goto('http://127.0.0.1:5173/?view=work')
    page.wait_for_timeout(600)
    page.evaluate('''async () => {
      const React=(await import('/node_modules/.vite/deps/react.js')).default;
      const {createRoot}=(await import('/node_modules/.vite/deps/react-dom_client.js')).default;
      const {MethodPicker}=await import('/src/MethodPicker.tsx');
      const {FeatureSelector}=await import('/src/FeatureSelector.tsx');
      const {SelectField}=await import('/src/components.tsx');
      const {analysisPickerItems}=await import('/src/pickerCatalog.ts');
      const h=React.createElement;
      const host=document.createElement('main');host.style.cssText='padding:24px;max-width:900px;margin:auto';document.body.replaceChildren(host);
      function Test(){
        const [method,setMethod]=React.useState('descriptive');
        const [selected,setSelected]=React.useState(['column_000']);
        const [single,setSingle]=React.useState('column_000');
        const columns=Array.from({length:350},(_,i)=>'column_'+String(i).padStart(3,'0'));
        return h('div',{},h('section',{className:'panel'},h(MethodPicker,{title:'통계 방법',items:analysisPickerItems(false),value:method,onChange:setMethod})),h('section',{className:'panel',style:{padding:20,marginTop:16}},h(SelectField,{label:'X축',options:columns.map(value=>({value,label:value})),value:single,onChange:setSingle}),h(FeatureSelector,{label:'분석 피처',options:columns,value:selected,onChange:setSelected,limit:30})));
      }
      createRoot(host).render(h(Test));
    }''')
    summary=page.locator('.method-picker summary')
    assert not page.locator('.picker-body').is_visible()
    summary.focus();page.keyboard.press('Enter')
    page.get_by_label('통계 방법 검색').fill('ridge')
    assert page.locator('.picker-grid button').count()==1
    page.locator('.picker-grid button').click()
    assert not page.locator('.picker-body').is_visible()
    assert 'Ridge' in summary.inner_text()
    assert summary.evaluate('(el)=>el===document.activeElement')
    page.get_by_label('X축',exact=True).click()
    page.keyboard.type('349')
    assert page.locator('.search-select-popup').get_by_role('option').count()==1
    page.keyboard.press('Enter')
    assert page.get_by_label('X축',exact=True).input_value()=='column_349'
    page.get_by_label('분석 피처 검색').fill('349')
    page.get_by_role('group',name='분석 피처').get_by_role('checkbox').check()
    assert page.get_by_role('button',name='column_000 선택 해제').is_visible()
    assert page.get_by_role('button',name='column_349 선택 해제').is_visible()
    page.get_by_label('분석 피처 검색').fill('no-such-column')
    assert page.get_by_text('조건에 맞는 컬럼이 없습니다.').is_visible()
    page.get_by_role('button',name='column_000 선택 해제').click()
    page.get_by_role('button',name='검색·보기 초기화').click()
    page.get_by_label('선택만 보기').check()
    assert page.get_by_role('group',name='분석 피처').get_by_role('checkbox').count()==1
    for theme in ['light','dark']:
        page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
        page.screenshot(path=f'/workspace/artifacts/prism-selectors-{theme}.png')
    page.set_viewport_size({'width':390,'height':844})
    summary.click()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    browser.close()
    print('PASS: keyboard picker, collapse/focus, 350-column search, retained selection, chips, empty state, themes and mobile width')
