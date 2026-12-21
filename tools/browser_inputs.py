"""Select by domain value through either a native select or searchable combobox."""
import json
from playwright.sync_api import expect

def select_value(control,value):
    expect(control).to_be_visible()
    if control.evaluate('(n)=>n.tagName')=='SELECT':
        control.select_option(value)
        return
    # An auto-focused searchable field can leave its popup over the next field.
    # Dismiss it as a keyboard user can before selecting a different control.
    opened=control.page.locator('[role=combobox][aria-expanded=true]')
    if opened.count() and opened.first.get_attribute('id') != control.get_attribute('id'):
        opened.first.press('Escape')
    control.click()
    control.fill('')
    identifier=control.get_attribute('aria-controls')
    target=control.page.locator('[id='+json.dumps(identifier)+'] [role=option][data-value='+json.dumps(value,ensure_ascii=False)+']')
    try:
        try:
            target.click(timeout=3000)
        except Exception:
            # Long option lists are paged; searching for the value brings it into the first page.
            control.fill(value)
            target.click(timeout=10000)
    except Exception:
        control.page.screenshot(path='/tmp/select-failure.png')
        print('Selector failure:',control.get_attribute('aria-label'),control.get_attribute('aria-expanded'),control.page.locator('.search-select-popup').all_text_contents(),flush=True)
        raise

def open_node_properties(scope):
    properties=scope.locator('.prepare-node-metadata')
    expect(properties).to_be_visible(timeout=15000)
    if properties.get_attribute('open') is None:
        properties.locator(':scope > summary').click()


def select_diagnostic(control, value):
    """Choose a visible recorded diagnostic; retain compatibility with saved-view keys."""
    key = '' if value == '__original_result__' else value
    control.locator('[data-diagnostic-key=' + json.dumps(key) + ']').click()
    evidence = control.page.locator('.analysis-run-details:not([open])')
    if evidence.count():
        evidence.locator(':scope > summary').click()

def select_result_table(scope,index):
    """Use the visible table choices or search a larger collection of tables."""
    choice=scope.locator(f'.result-table-choices [data-table-index="{index}"]')
    if choice.count():
        choice.click()
    else:
        select_value(scope.locator('.result-table-search [role=combobox]'),str(index))
