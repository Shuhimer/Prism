"""Disposable UI → local API acceptance for workspace discovery and connected analysis.

Uses the real local application API and a deterministic CSV fixture. It does not
call an external model or modify product code.
"""
import csv
import io
import json
import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

import agent_questions_browser as harness
from browser_inputs import select_value
from browser_navigation import navigation_item

ROOT = harness.ROOT


def csv_bytes(headers, rows):
    target = io.StringIO()
    writer = csv.writer(target)
    writer.writerow(headers)
    writer.writerows(rows)
    return target.getvalue().encode()


def run_browser(url, provider, output, rows):
    del provider, rows
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chromium = os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium') or '/usr/bin/chromium'
        browser = pw.chromium.launch(executable_path=chromium, args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1600, 'height': 1100}, locale='en-US')
        page = context.new_page()
        errors, api_errors, expected_api_errors, chart_requests = [], [], [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        def record_api_response(response):
            if '/api/' not in response.url or response.status < 400:
                return
            item = {'url': response.url, 'status': response.status}
            if response.status == 422 and response.url.endswith('/api/relationships/analysis-plan'):
                expected_api_errors.append(item)
            else:
                api_errors.append(item)
        page.on('response', record_api_response)
        page.on('request', lambda request: chart_requests.append(request.post_data_json)
                if request.method == 'POST' and '/chart' in request.url else None)

        profile = page.request.get(url + '/api/me').json()
        profile['preferences'].update(language='en', theme='light', navigation_position='left', auto_recommend=False)
        response = page.request.patch(url + '/api/me', data={k: profile[k] for k in ['display_name', 'preferences', 'revision']})
        assert response.ok, response.text()

        customers = csv_bytes(['customer_id', 'region_id', 'segment'],
                              [[i, (i - 1) % 4 + 1, ['Enterprise', 'Consumer', 'SMB'][i % 3]] for i in range(1, 121)])
        regions = csv_bytes(['region_id', 'region_name'], [[1, 'North'], [2, 'South'], [3, 'East'], [4, 'West']])
        products = csv_bytes(['product_id', 'category'], [[i, ['Hardware', 'Software', 'Service'][i % 3]] for i in range(1, 13)])
        orders = csv_bytes(['order_id', 'customer_id', 'product_id', 'amount', 'order_month'],
                           [[i, (i - 1) % 120 + 1, (i - 1) % 12 + 1, 10 + i % 90, f'2026-{(i - 1) % 12 + 1:02d}']
                            for i in range(1, 1201)])
        unrelated = csv_bytes(['ticket_id', 'priority', 'minutes'],
                              [[i, ['low', 'normal', 'high'][i % 3], 5 + i % 80] for i in range(1, 81)])
        fixture_files = [
            ('Orders.csv', orders), ('Customers.csv', customers), ('Products.csv', products),
            ('Regions.csv', regions), ('Unrelated support.csv', unrelated),
        ]
        datasets = {}
        for name, content in fixture_files:
            response = page.request.post(url + '/api/datasets', multipart={'file': {
                'name': name, 'mimeType': 'text/csv', 'buffer': content,
            }}, timeout=120000)
            assert response.ok, response.text()
            datasets[name] = response.json()
        ids = {name: item['id'] for name, item in datasets.items()}

        graph = page.request.get(url + '/api/relationships').json()
        response = page.request.put(url + '/api/relationships', data={
            'revision': graph['revision'], 'relationships': [], 'positions': {},
        })
        assert response.ok, response.text()

        page.goto(url + '/?view=work', wait_until='networkidle')
        navigation_item(page, 'Data relationship model').click()
        expect(page.locator('.relationship-model')).to_be_visible()
        page.get_by_role('button', name='Workspace connections', exact=True).click()
        summary = page.locator('.workspace-connection-summary')
        expect(summary).to_contain_text('5 datasets', timeout=30000)
        expect(summary).to_contain_text('5 unlinked')
        expect(summary).to_contain_text('suggestions')
        # Discovery considers uploaded sources that have no model node or saved edge.
        discovery = page.locator('.workspace-connections')
        expect(discovery.locator('.connection-dataset-list li')).to_have_count(5)
        expect(discovery).to_contain_text('Orders.csv')
        expect(discovery).to_contain_text('Unrelated support.csv')
        assert page.request.get(url + '/api/relationships').json()['relationships'] == []
        page.screenshot(path=str(output / '01-workspace-discovery-light.png'), full_page=True)

        # Review a metadata suggestion in the real mapping inspector, inspect overlap evidence,
        # apply it, and save the resulting draft to exercise node creation as well as edge creation.
        suggestions = discovery.locator('.relation-suggestions')
        expect(suggestions.locator('button.button').first).to_be_visible(timeout=30000)
        candidate_buttons = suggestions.locator('button.button')
        candidate = None
        for button in candidate_buttons.all():
            label = button.inner_text()
            if 'Customers.csv' in label and 'Orders.csv' in label and 'customer_id' in label:
                candidate = button
                break
        assert candidate, [button.inner_text() for button in candidate_buttons.all()]
        candidate.click()
        inspector = page.locator('.relationship-inspector')
        expect(inspector.get_by_role('heading', name='Map relationship keys', exact=True)).to_be_visible()
        expect(page.locator('.relation-node')).to_have_count(2)
        evidence_button = inspector.get_by_role('button', name='Check matching keys', exact=True)
        evidence_button.click()
        expect(inspector).to_contain_text('Full key check', timeout=30000)
        expect(inspector).to_contain_text('1,200 / 1,200 rows')
        expect(inspector).to_contain_text('120 / 120 rows')
        evidence_grid = inspector.locator('.relation-evidence-grid')
        expect(evidence_grid).to_be_visible()
        expect(evidence_grid).to_contain_text('1,200')
        expect(evidence_grid).to_contain_text('120')
        measure_evidence = '''node => {
          const panel = node.closest('.relationship-inspector');
          const section = node.closest('.relation-evidence');
          const item = node.getBoundingClientRect(), box = panel.getBoundingClientRect();
          const sectionBox = section.getBoundingClientRect(), style = getComputedStyle(panel);
          return {scroll_top: panel.scrollTop, scroll_height: panel.scrollHeight, client_height: panel.clientHeight,
            scroll_behavior: style.scrollBehavior, panel_box: {top: box.top, bottom: box.bottom},
            section_box: {top: sectionBox.top, bottom: sectionBox.bottom}, evidence_box: {top: item.top, bottom: item.bottom},
            fully_visible_in_panel: item.top >= box.top && item.bottom <= box.bottom,
            fully_visible_in_viewport: item.top >= 0 && item.bottom <= innerHeight};
        }'''
        visibility_now = evidence_grid.evaluate(measure_evidence)
        page.wait_for_timeout(300)
        visibility_300ms = evidence_grid.evaluate(measure_evidence)
        assert visibility_300ms['fully_visible_in_panel'], visibility_300ms
        # Full-page capture resets nested inspector scrolling in Chromium, so preserve
        # the user-visible evidence in the primary viewport capture and keep that quirk
        # as a secondary diagnostic artifact.
        page.screenshot(path=str(output / '02-key-evidence-light.png'), full_page=False)
        page.screenshot(path=str(output / '02-key-evidence-full-page-debug.png'), full_page=True)
        expect(inspector.get_by_role('button', name='Apply', exact=True)).to_be_enabled()
        inspector.get_by_role('button', name='Apply', exact=True).click()
        page.get_by_role('button', name='Save', exact=True).click()
        expect(page.get_by_text('Relationships saved. Dashboard linking is ready.', exact=True)).to_be_visible(timeout=30000)
        saved_graph = page.request.get(url + '/api/relationships').json()
        assert len(saved_graph['relationships']) == 1, saved_graph
        assert {saved_graph['relationships'][0]['source'], saved_graph['relationships'][0]['target']} == {ids['Orders.csv'], ids['Customers.csv']}
        assert set(saved_graph['positions']) == {ids['Orders.csv'], ids['Customers.csv']}

        # Add the two remaining links through the local API to make a deterministic multi-hop
        # graph. Orders → Regions traverses Customers as an intermediate dataset.
        edge = saved_graph['relationships'][0]
        customer_to_order = edge if edge['source'] == ids['Customers.csv'] else {
            **edge, 'source': edge['target'], 'target': edge['source'],
            'keys': [{'source': edge['keys'][0]['target'], 'target': edge['keys'][0]['source']}],
            'cardinality': 'one_to_many' if edge['cardinality'] == 'many_to_one' else edge['cardinality'],
        }
        # A direct, explicit graph makes edge direction/cardinality deterministic for planning.
        relationship = lambda identifier, source, target, source_key, target_key, cardinality: {
            'id': identifier, 'source': source, 'target': target,
            'keys': [{'source': source_key, 'target': target_key}],
            'direction': 'both', 'cardinality': cardinality,
        }
        final_graph = {
            'revision': saved_graph['revision'],
            'positions': {identifier: {'x': index * 360, 'y': 0} for index, identifier in enumerate(
                [ids['Orders.csv'], ids['Customers.csv'], ids['Products.csv'], ids['Regions.csv']])},
            'relationships': [
                customer_to_order,
                relationship('qa-customer-region', ids['Customers.csv'], ids['Regions.csv'], 'region_id', 'region_id', 'many_to_one'),
                relationship('qa-order-product', ids['Orders.csv'], ids['Products.csv'], 'product_id', 'product_id', 'many_to_one'),
            ],
        }
        response = page.request.put(url + '/api/relationships', data=final_graph)
        assert response.ok, response.text()
        saved_graph = response.json()
        assert len(saved_graph['relationships']) == 3
        page.reload(wait_until='networkidle')
        navigation_item(page, 'Data relationship model').click()
        expect(page.locator('.relationship-model')).to_be_visible()

        # Deliberately declare the customer path as many-to-many. The real plan API
        # must return 422, and the UI must explain the fanout risk and block creation.
        valid_graph = saved_graph
        fanout_graph = json.loads(json.dumps(valid_graph))
        fanout_graph['relationships'][0]['cardinality'] = 'many_to_many'
        response = page.request.put(url + '/api/relationships', data=fanout_graph)
        assert response.ok, response.text()
        fanout_graph = response.json()
        page.reload(wait_until='networkidle')
        navigation_item(page, 'Data relationship model').click()
        page.get_by_role('button', name='Connected analysis', exact=True).click()
        analysis = page.locator('.connected-analysis')
        plan_requests = []
        page.on('request', lambda request: plan_requests.append(request.post_data_json)
                if request.method == 'POST' and request.url.endswith('/relationships/analysis-plan') else None)
        select_value(analysis.get_by_role('combobox', name='Base dataset', exact=True), ids['Orders.csv'])
        select_value(analysis.get_by_role('combobox', name='Add connected dataset', exact=True), ids['Customers.csv'])
        analysis.get_by_role('button', name='Add connected dataset', exact=True).click()
        expect(analysis.get_by_role('alert')).to_contain_text('This path can multiply base rows', timeout=30000)
        expect(analysis.get_by_role('button', name='Create analysis dataset', exact=True)).to_be_disabled()
        assert expected_api_errors and expected_api_errors[-1]['status'] == 422, expected_api_errors
        page.screenshot(path=str(output / '03-fanout-blocked-light.png'), full_page=True)
        restore = {**valid_graph, 'revision': fanout_graph['revision']}
        response = page.request.put(url + '/api/relationships', data=restore)
        assert response.ok, response.text()
        saved_graph = response.json()
        page.reload(wait_until='networkidle')
        navigation_item(page, 'Data relationship model').click()
        expect(page.locator('.relationship-model')).to_be_visible()

        # Preview must leave the workspace dataset count unchanged; select orders as the grain,
        # then region and product, requiring Customers to be inserted as an intermediate join.
        before = page.request.get(url + '/api/datasets').json()
        expect(page.get_by_role('button', name='Connected analysis', exact=True)).to_be_visible()
        page.get_by_role('button', name='Connected analysis', exact=True).click()
        analysis = page.locator('.connected-analysis')
        expect(analysis.locator('h2')).to_contain_text('Connected analysis')
        select_value(analysis.get_by_role('combobox', name='Base dataset', exact=True), ids['Orders.csv'])
        select_value(analysis.get_by_role('combobox', name='Add connected dataset', exact=True), ids['Regions.csv'])
        analysis.get_by_role('button', name='Add connected dataset', exact=True).click()
        select_value(analysis.get_by_role('combobox', name='Add connected dataset', exact=True), ids['Products.csv'])
        analysis.get_by_role('button', name='Add connected dataset', exact=True).click()
        expect(analysis).to_contain_text('Preserve 1,200 base rows', timeout=30000)
        expect(analysis).to_contain_text('Orders.csv')
        expect(analysis).to_contain_text('Customers.csv')
        expect(analysis).to_contain_text('Regions.csv')
        expect(analysis).to_contain_text('Products.csv')
        expect(analysis.get_by_role('button', name='Create analysis dataset', exact=True)).to_be_enabled()
        assert len(page.request.get(url + '/api/datasets').json()) == len(before), 'Preview created a dataset unexpectedly'
        page.screenshot(path=str(output / '03-connected-analysis-preview-light.png'), full_page=True)
        for theme in ['dark', 'light']:
            page.evaluate('(theme) => {document.documentElement.dataset.theme=theme}', theme)
            page.wait_for_timeout(450)
            page.screenshot(path=str(output / f'04-connected-analysis-{theme}.png'), full_page=True)
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Connected analysis has mobile horizontal overflow'
        page.screenshot(path=str(output / '05-connected-analysis-mobile.png'), full_page=True)
        page.set_viewport_size({'width': 1600, 'height': 1100})

        created_name = analysis.get_by_label('New dataset name', exact=True).input_value()
        analysis.get_by_role('button', name='Create analysis dataset', exact=True).click()
        builder_heading = page.get_by_role('heading', name='Chart builder', exact=True)
        expect(builder_heading).to_be_visible(timeout=120000)
        after = page.request.get(url + '/api/datasets').json()
        assert len(after) == len(before) + 1, (len(before), len(after))
        created = next(item for item in after if item['name'] == created_name)
        created_full = page.request.get(url + '/api/datasets/' + created['id']).json()
        assert created_full['rows'] == 1200, created_full['rows']
        assert {'region_name', 'category', 'customer_id', 'product_id', 'amount', 'order_month'} <= {column['name'] for column in created_full['columns']}
        assert len(plan_requests) >= 1 and plan_requests[-1]['base_id'] == ids['Orders.csv']
        assert set(plan_requests[-1]['dataset_ids']) == {ids['Regions.csv'], ids['Products.csv']}
        page.screenshot(path=str(output / '06-created-dataset-builder-light.png'), full_page=True)

        # Query the new dataset through the chart endpoint (the builder preview uses this API).
        # Trigger a chart computation from the Builder controls and verify its actual response.
        select_value(page.get_by_role('combobox', name='X · category, numeric or time', exact=True), 'region_name')
        select_value(page.get_by_role('combobox', name='Y · measure / coordinate', exact=True), 'amount')
        page.get_by_role('textbox', name='Chart title', exact=True).fill('Order revenue by region')
        expect(page.locator('.chart-canvas')).to_be_visible(timeout=30000)
        chart_spec = next((item for item in reversed(chart_requests)
                           if item.get('x') == 'region_name' and item.get('y') == 'amount'), None)
        assert chart_spec, f'Builder did not query the chart API for region_name × amount: {chart_requests}'
        chart_result = page.request.post(url + f"/api/datasets/{created['id']}/chart", data=chart_spec)
        assert chart_result.ok, chart_result.text()
        chart_result = chart_result.json()
        assert chart_result['source_rows'] == 1200, chart_result
        assert chart_spec['aggregation'] == 'sum', chart_spec
        expected_amount = sum(10 + i % 90 for i in range(1, 1201))
        assert chart_result['aggregation']['full_value'] == expected_amount, chart_result['aggregation']
        page.screenshot(path=str(output / '07-created-dataset-chart-light.png'), full_page=True)

        validation = page.request.post(url + f"/api/datasets/{created['id']}/analysis/validate", data={
            'method': 'descriptive', 'features': ['amount'],
        })
        assert validation.ok, validation.text()
        validation_result = validation.json()
        assert validation_result['valid'], validation_result
        assert validation_result['valid_rows'] is None and validation_result['scope']['sampling'], validation_result
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile horizontal overflow'
        page.screenshot(path=str(output / '08-builder-mobile.png'), full_page=True)
        page.set_viewport_size({'width': 1600, 'height': 1100})
        assert not errors, errors
        assert not api_errors, api_errors
        result = {
            'status': 'passed', 'dataset_counts': {'orders': 1200, 'customers': 120, 'products': 12, 'regions': 4, 'unrelated_support': 80},
            'workspace_discovery': {'total': 5, 'all_five_unlinked': True, 'recommendations_reviewed': True,
                                    'review_added_nodes': True, 'full_key_evidence_checked': True, 'reviewed_edge_saved': True},
            'key_evidence_visibility': {'after_result': visibility_now, 'after_300ms': visibility_300ms},
            'connected_analysis': {'base': 'Orders.csv', 'selected': ['Regions.csv', 'Products.csv'],
                                   'automatic_intermediate': 'Customers.csv', 'preserved_rows': 1200,
                                   'preview_did_not_create_dataset': True, 'created_dataset': created['name'],
                                   'fanout_blocked_in_ui': True, 'fanout_api_status': 422},
            'builder_chart_query': {'request': chart_spec, 'source_rows': chart_result['source_rows']},
            'builder_chart_full_value': expected_amount,
            'analysis_validation': validation_result, 'mobile_horizontal_overflow': False,
            'page_errors': errors, 'api_errors': api_errors, 'expected_api_errors': expected_api_errors,
        }
        (output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        browser.close()
        print('PASS: workspace-wide discovery and review, evidence/apply/save, multi-hop connected analysis, 1,200-row output, builder chart query, analysis validation, and 390px layout')


if __name__ == '__main__':
    harness.run_browser = run_browser
    harness.main()
