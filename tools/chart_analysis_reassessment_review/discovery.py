"""Purpose discovery through actual gallery search and keyboard selection."""
import re
from playwright.sync_api import expect
from browser_navigation import navigation_item
from .fixtures import classification
from .helpers import open_dataset


def discovery_checks(review,page,url,client):
    name='Reassessment purpose discovery observations.csv'
    review.upload(client,name,classification())
    open_dataset(page,url,name);navigation_item(page,'Chart builder').click()
    search=page.get_by_label('Search chart types',exact=True)
    cards=page.locator('.chart-gallery-grid button')
    search.fill('구간 비교')
    forest=cards.filter(has_text='Reported estimates with intervals')
    expect(forest).to_have_count(1)
    expect(forest).to_have_attribute('aria-label',re.compile(r'.+\..+'))
    forest.focus();page.keyboard.press('Enter')
    expect(search).to_be_focused()
    expect(page.locator('.chart-gallery-heading')).to_contain_text('Reported estimates with intervals')
    expect(page.locator('.chart-gallery-disclosure')).to_have_attribute('aria-expanded','false')
    expect(page.get_by_role('combobox',name='Supplied lower bound',exact=True)).to_be_visible()
    expect(page.get_by_role('combobox',name='Supplied upper bound',exact=True)).to_be_visible()
    search.fill('Correlation matrix')
    correlation=cards.filter(has_text='Correlation matrix');expect(correlation).to_have_count(1)
    correlation.focus();page.keyboard.press('Enter')
    expect(page.get_by_role('searchbox',name='Search Dimensions',exact=True)).to_be_visible()
    expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
    search.fill('Aggregate heatmap')
    aggregate=cards.filter(has_text='Aggregate heatmap');expect(aggregate).to_have_count(1)
    aggregate.focus();page.keyboard.press('Enter')
    expect(page.get_by_role('combobox',name='Matrix row',exact=True)).to_be_visible()
    expect(page.get_by_label('Aggregation',exact=True)).to_be_visible()
    review.capture(page,'03-purpose-search-keyboard-matrix-role-distinction.png')
    review.check('Korean interval-purpose search finds the supplied-row chart; descriptive accessible cards support keyboard selection and distinguish numeric correlation dimensions from aggregated matrix roles')
