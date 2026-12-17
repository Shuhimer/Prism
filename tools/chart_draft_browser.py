"""Browser coverage for chart draft navigation, durable sends and browser unload."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from chart_analysis_review.runtime import Review, chromium


def run(dist, output):
    review = Review(0, dist.resolve(), output.resolve())
    with review.server() as url, review.client(url) as api, sync_playwright() as playwright:
        profile = api.get('/api/me').json()
        profile['preferences'].update(language='en', default_page='builder', auto_recommend=False)
        api.patch('/api/me', json={key: profile[key] for key in
                                 ('preferences', 'display_name', 'revision')}).raise_for_status()
        datasets = {name: review.upload(api, name + '.csv', 'region,sales,profit\nEast,10,2\nWest,20,5\n')
                    for name in ('North', 'South')}
        api.put('/api/dashboards/draft-test', json={'name': 'Draft test', 'widgets': []}).raise_for_status()
        assert api.get('/prism.svg').status_code == 200
        browser, page = chromium(playwright, review)
        page.goto(url + '/?view=work')
        title = page.get_by_role('textbox', name='Chart title')
        dialog = page.get_by_role('alertdialog', name='Unsaved chart changes')
        library = page.locator('.sidebar-library')
        boards = library.get_by_role('button', name='Draft test')
        beforeunload = """() => window.dispatchEvent(new Event('beforeunload', {cancelable:true}))"""
        expect(title).to_be_visible()
        expect(page.locator('.chart-canvas[data-chart-ready="true"]')).to_be_visible()
        initial_title = title.input_value()
        assert page.evaluate(beforeunload)
        title.fill('Sales draft')
        assert not page.evaluate(beforeunload)

        library.locator('#library-boards-tab').click()
        boards.click()
        expect(dialog).to_be_visible()
        page.keyboard.press('Escape')
        expect(dialog).to_have_count(0)
        expect(title).to_have_value('Sales draft')
        boards.click()
        page.mouse.click(4, 4)
        expect(dialog).to_have_count(0)
        expect(title).to_have_value('Sales draft')

        def fail_once(route):
            if route.request.method == 'PUT':
                route.fulfill(status=503, json={'detail': 'Simulated write failure'})
            else:
                route.continue_()
        route_url = '**/api/dashboards/draft-test'
        page.route(route_url, fail_once)
        boards.click()
        dialog.get_by_role('button', name='Send to dashboard').click()
        expect(dialog.get_by_role('alert')).to_contain_text('Simulated write failure')
        assert not page.evaluate(beforeunload)
        dialog.get_by_role('button', name='Keep editing').click()
        expect(title).to_have_value('Sales draft')
        page.unroute(route_url, fail_once)

        deferred = []
        page.route(route_url, lambda route: deferred.append(route) if route.request.method == 'PUT' else route.continue_())
        with page.expect_request(lambda request: request.method == 'PUT' and request.url.endswith('/draft-test')):
            page.get_by_role('button', name='Send to dashboard', exact=True).click()
        title.fill('Newer edit')
        deferred[0].fulfill(response=deferred[0].fetch())
        expect(page.get_by_role('button', name='Place in dashboard')).to_be_visible()
        expect(title).to_have_value('Newer edit')
        assert not page.evaluate(beforeunload)
        assert api.get('/api/dashboards').json()[0]['widgets'][0]['config']['title'] == 'Sales draft'
        title.fill('Sales draft')
        assert page.evaluate(beforeunload)
        page.unroute(route_url)

        # Only a real edit triggers the native reload prompt.
        title.fill('Reload check')
        reload_dialogs = []
        def stay(event):
            reload_dialogs.append(event.type)
            event.dismiss()
        page.on('dialog', stay)
        with page.expect_event('dialog'):
            page.evaluate('() => { setTimeout(() => location.reload(), 0) }')
        expect(title).to_have_value('Reload check')
        assert reload_dialogs == ['beforeunload'], reload_dialogs
        page.remove_listener('dialog', stay)

        alternate = 'North' if 'South' in page.locator('.workspace-context').inner_text() else 'South'
        page.evaluate("""datasetId => {
          const proposal = {type:'chart',dataset_id:datasetId,charts:[{
            kind:'bar',x:'region',y:'sales',title:'AI replacement',aggregation:'sum',
            group:'',size:'',bins:15,color:'#075fb8',filter_column:'',filter_op:'contains',filter_value:'',
          }]};
          window.chartAction = new Promise(resolve => {
            window.dispatchEvent(new CustomEvent('prism-agent-app-action', {
              cancelable:true,detail:{proposal,resolve,reject:() => resolve('cancelled')},
            }));
          });
        }""", datasets[alternate])
        expect(dialog).to_be_visible()
        dialog.get_by_role('button', name='Keep editing').click()
        assert page.evaluate('() => window.chartAction') == 'cancelled'
        expect(title).to_have_value('Reload check')

        library.locator('#library-data-tab').click()
        library.get_by_role('button', name=alternate + '.csv', exact=False).first.click()
        expect(dialog).to_be_visible()
        dialog.get_by_role('button', name='Discard changes').click()
        expect(page.locator('.workspace-context')).to_contain_text(alternate)
        expect(title).to_have_value(initial_title)
        assert page.evaluate(beforeunload)

        page.get_by_role('button',name='Multiple charts',exact=True).click()
        assert not page.evaluate(beforeunload)
        page.get_by_role('button',name='Single chart',exact=True).click()
        assert page.evaluate(beforeunload)

        title.fill('Sent before navigation')
        library.locator('#library-boards-tab').click()
        boards.click()
        dialog.get_by_role('button', name='Send to dashboard').click()
        expect(dialog).to_have_count(0)
        expect(title).to_have_count(0)
        saved = api.get('/api/dashboards').json()[0]['widgets']
        assert [widget['config']['title'] for widget in saved] == ['Sales draft', 'Sent before navigation']
        assert not review.report['page_errors'], review.report['page_errors']
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dist', type=Path, default=Path('frontend/dist'))
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-chart-draft'))
    args = parser.parse_args()
    run(args.dist, args.output)
