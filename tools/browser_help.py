"""Keyboard, hover and touch acceptance for contextual help on the actual UI."""
from playwright.sync_api import expect

def verify_help(page, label, expected, output, name, outside='.sql-dataset textarea'):
    button=page.get_by_role('button',name=label+' · 도움말',exact=True)
    assert button.count()==1,button.count()
    button.scroll_into_view_if_needed()
    # Inspect the current actionable DOM before interacting.
    assert 'button' in button.aria_snapshot()
    button.focus()
    popup=page.get_by_role('tooltip')
    expect(popup).to_be_visible();expect(popup).to_contain_text(expected)
    expect(button).to_have_attribute('aria-expanded','true')
    page.keyboard.press('Escape');expect(popup).to_have_count(0);expect(button).to_be_focused()
    button.hover();expect(popup).to_be_visible()
    page.screenshot(path=str(output/(name+'-help-desktop.png')))
    page.keyboard.press('Escape');expect(popup).to_have_count(0)
    button.click();page.mouse.move(1,1);expect(popup).to_be_visible()
    page.locator(outside).first.click();expect(popup).to_have_count(0)
    old=page.viewport_size
    page.set_viewport_size({'width':390,'height':844})
    button.tap();expect(popup).to_be_visible()
    box=popup.bounding_box()
    assert box and box['x']>=0 and box['x']+box['width']<=390 and box['y']>=0 and box['y']+box['height']<=844,box
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(output/(name+'-help-mobile.png')))
    page.keyboard.press('Escape');expect(popup).to_have_count(0)
    page.set_viewport_size(old)
