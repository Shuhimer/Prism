"""Select by domain value through either a native select or searchable combobox."""
import json
from playwright.sync_api import expect

def select_value(control,value):
    expect(control).to_be_visible()
    if control.evaluate('(n)=>n.tagName')=='SELECT':
        control.select_option(value)
        return
    control.click()
    control.fill('')
    identifier=control.get_attribute('aria-controls')
    target=control.page.locator('[id='+json.dumps(identifier)+'] [role=option][data-value='+json.dumps(value,ensure_ascii=False)+']')
    try:
        target.click(timeout=10000)
    except Exception:
        control.page.screenshot(path='/tmp/select-failure.png')
        print('Selector failure:',control.get_attribute('aria-label'),control.get_attribute('aria-expanded'),control.page.locator('.search-select-popup').all_text_contents(),flush=True)
        raise

def open_node_properties(scope):
    closed=scope.locator('.prepare-node-metadata:not([open]) > summary')
    if closed.count():
        closed.click()
