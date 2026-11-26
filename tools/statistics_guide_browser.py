"""Focused browser acceptance review for the guided statistics workflow.

Uses the production frontend build and a disposable local API. All generated
screenshots and the browser report go to /tmp/prism-statistics-flow/after.
"""
import argparse
import math
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT))
from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium, execute_analysis


def csv_data(rows=48):
    values = ['hours,score,group']
    for index in range(rows):
        group = 'A' if index < rows // 2 else 'B'
        hours = index / 4
        score = 20 + hours * 1.8 + (2.2 if group == 'B' else 0) + math.sin(index) * 1.3
        values.append(f'{hours:.2f},{score:.4f},{group}')
    return ('\n'.join(values) + '\n').encode()


def choose(page, option):
    control = page.locator(f'[data-guide-option="{option}"]')
    expect(control).to_be_visible()
    control.click()


def label(language, english):
    korean = {
        'Analysis guide': '분석 길잡이',
        'Choose an analysis': '분석 선택',
        'Start over': '처음부터 다시',
        'Different independent people or units': '서로 다른 독립된 사람 또는 단위',
        'The same or explicitly matched units': '동일하거나 명시적으로 짝지은 단위',
        'Send to dashboard': '대시보드로 보내기',
        'Place in dashboard': '대시보드에서 배치',
    }
    return korean.get(english, english) if language == 'ko' else english


def open_guide(page, url, language):
    page.goto(url + '/?view=work')
    page.wait_for_load_state('networkidle')
    if language == 'ko':
        nav = page.locator('.hierarchical-navigation')
        nav.locator(':scope > button').nth(2).click()
        page.locator('#workspace-navigation-popup').get_by_role(
            'button', name=label(language, 'Analysis guide'), exact=True).click()
    else:
        navigation_item(page, 'Analysis guide').click()
    expect(page.locator('.analysis-guide')).to_be_visible(timeout=15000)


def result_path(page, outcome='numeric', design='independent', groups='two'):
    choose(page, 'compare')
    choose(page, outcome)
    if outcome == 'unknown':
        return
    choose(page, design)
    if outcome == 'numeric' and design == 'independent':
        choose(page, groups)


def run(review, language='en'):
    review.theme = 'light'
    with review.server() as url, review.client(url) as client:
        review.profile(client)
        profile = client.get('/api/me').json()
        profile['preferences'].update(language=language, theme='light', auto_recommend=False)
        client.patch('/api/me', json={key: profile[key] for key in
                                      ('display_name', 'preferences', 'revision')}).raise_for_status()
        with sync_playwright() as playwright:
            browser, page = chromium(playwright, review)
            try:
                # Verify the guide remains useful with no active dataset.
                open_guide(page, url, language)
                result_path(page, 'numeric', 'unknown')
                expect(page.locator('.guide-clarification')).to_be_visible()
                expect(page.locator('[data-guide-method="descriptive"]')).to_be_disabled()
                expect(page.locator('.guide-dataset-needed')).to_be_visible()
                review.capture(page, '00-no-dataset-clarification.png')

                # Add two fresh synthetic datasets through the API, then reload.
                review.upload(client, 'guided-study.csv', csv_data())
                review.upload(client, 'second-study.csv', csv_data(24))
                page.goto(url + '/?view=work')
                page.wait_for_load_state('networkidle')
                # The dataset list is populated from the same real API upload.
                expect(page.locator('.dataset-list button').filter(has_text='guided-study.csv')).to_be_visible()
                open_guide(page, url, language)
                expect(page.locator('[data-guide-option]')).to_have_count(7)
                review.capture(page, '01-guide-root-desktop.png')

                # Numeric independent two-group route and focus transfer.
                heading = page.locator('.guide-question-heading h2')
                choose(page, 'compare')
                expect(page.locator('.guide-question-heading h2')).to_be_focused()
                choose(page, 'numeric')
                choose(page, 'independent')
                choose(page, 'two')
                expect(page.locator('[data-guide-method="ttest"]')).to_be_visible()
                review.capture(page, '02-independent-two-groups-result.png')
                # The Korean review deliverable is the two requested public guide screens.
                if language == 'ko':
                    review.check('Korean guide root and independent two-group shortlist render from the localized production build')
                    return

                # Rewind an earlier answer; descendants must be replaced.
                page.locator('.guide-answer-trail button').nth(2).click()
                choose(page, 'paired')
                choose(page, 'two')
                expect(page.locator('[data-guide-method="paired_t"]')).to_be_visible()
                expect(page.locator('[data-guide-method="ttest"]')).to_have_count(0)
                review.capture(page, '03-paired-result.png')
                page.locator('[data-guide-method="paired_t"]').click()
                expect(page.locator('.analysis-method-choice')).not_to_have_attribute('open', '')
                expect(page.locator('.analysis-workbench:visible .feature-list input:checked:visible')).to_have_count(0)
                expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_disabled()
                page.locator('.page-actions').get_by_role('button', name='Choose by purpose').click()
                expect(page.locator('[data-guide-method="paired_t"]')).to_be_visible()

                # Unknown design must clarify and offer descriptive exploration.
                page.locator('.guide-answer-trail button').nth(2).click()
                choose(page, 'unknown')
                expect(page.get_by_role('status').filter(has_text='Check the study design')).to_be_visible()
                expect(page.locator('[data-guide-method="descriptive"]')).to_be_visible()
                review.capture(page, '04-unknown-design-clarification.png')

                # A category can start a study question before picking a named test.
                jobs = []
                page.on('request', lambda request: jobs.append(request.url)
                        if '/analysis?background=true' in request.url else None)
                page.goto(url + '/?view=work')
                navigation_item(page, 'Statistical inference & tests').click()
                page.locator('.analysis-purpose-entry [data-purpose-id="compare"]').click()
                expect(page.locator('.guide-question-heading h2')).to_have_text('What kind of value are you comparing?')
                expect(page.locator('.guide-answer-trail button')).to_have_count(1)

                # The Explorer's explicit distribution column follows the dataset into descriptive setup.
                navigation_item(page, 'Explore data').click()
                page.get_by_role('tab', name='Distribution').click()
                page.locator('.distribution-column-card').filter(has=page.get_by_text('group', exact=True)).click()
                page.get_by_role('button', name=label(language, 'Choose an analysis')).click()
                expect(page.locator('.workspace-context')).to_contain_text('second-study.csv')
                expect(page.locator('.guide-answer-trail button')).to_have_count(0)
                review.capture(page, '05-data-explore-to-guide.png')
                choose(page, 'describe')
                expect(page.locator('.guide-explored-column')).to_contain_text('group')
                with page.expect_request(lambda request: request.method == 'POST' and
                                         '/analysis/validate' in request.url and
                                         request.post_data_json.get('method') == 'descriptive' and
                                         request.post_data_json.get('features') == ['group']):
                    page.locator('[data-guide-method="descriptive"]').click()
                expect(page.locator('#main-content .analysis-workbench')).to_have_count(1)
                fields = page.get_by_role('group', name='Columns to summarize', exact=True)
                expect(fields.get_by_role('checkbox', name='group', exact=True)).to_be_checked()
                expect(fields.get_by_role('checkbox', checked=True)).to_have_count(1)
                assert not jobs, 'Selecting a purpose or column queued an analysis'
                page.locator('.page-actions').get_by_role('button', name='Choose by purpose').click()
                page.get_by_role('button', name=label(language, 'Start over')).click()

                # A dataset change clears the current path; it does not leak answers.
                choose(page, 'compare')
                choose(page, 'numeric')
                page.locator('.dataset-list button').filter(has_text='guided-study.csv').click()
                expect(page.locator('[data-guide-option="describe"]')).to_be_visible()
                expect(page.locator('.guide-answer-trail button')).to_have_count(0)
                review.capture(page, '06-dataset-switch-clears-path.png')

                # Mobile and dark mode checks on the root and a clarification result.
                page.set_viewport_size({'width': 390, 'height': 844})
                expect(page.locator('body')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile root overflows horizontally'
                review.capture(page, '07-mobile-guide-root.png')
                result_path(page, 'unknown')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile result overflows horizontally'
                review.capture(page, '08-mobile-guide-clarification.png')

                # Method setup is a separate action; no analysis job may be queued by guidance.
                page.set_viewport_size({'width': 1440, 'height': 1050})
                page.get_by_role('button', name=label(language, 'Start over')).click()
                result_path(page)
                page.locator('[data-guide-method="ttest"]').click()
                expect(page.get_by_role('button', name='Run analysis', exact=True)).to_be_visible()
                assert not jobs, f'Guide launched analysis before explicit Run analysis: {jobs}'
                expect(page.locator('.analysis-guide')).to_have_count(0)
                from browser_inputs import select_value
                execute = page.get_by_role('button', name='Run analysis', exact=True)
                question = page.locator('.comparison-question:visible')
                group_select = page.get_by_role('combobox', name='Group column', exact=True)
                expect(execute).to_be_disabled()
                expect(group_select).to_have_value('')
                expect(page.locator('.analysis-workbench:visible .feature-list input[type=checkbox]:checked:visible')).to_have_count(0)
                question.get_by_role('button', name='Choose a group column').click()
                expect(group_select).to_be_focused()
                select_value(group_select, 'group')
                expect(execute).to_be_disabled()
                question.get_by_role('button', name='Choose measurements').click()
                expect(page.locator('.analysis-workbench:visible .feature-selector input[type=search]:visible')).to_be_focused()
                page.get_by_role('checkbox',name='score',exact=True).check()
                expect(question).to_contain_text('Across group, do the means of score differ?')
                expect(execute).to_be_enabled(timeout=30000)
                review.capture(page, '09-method-setup-no-auto-run.png')
                # Execute the actual Welch-backed UI method after the explicit click.
                execute_analysis(page, client)
                expect(page.locator('.analysis-results:visible')).to_be_visible()
                review.capture(page, '10-welch-result-reading.png')
                # Reusing settings from the guide preserves the selection and historical output.
                # It is an explicit choice to rerun those retained roles for the current question.
                for restore_saved in (False,True):
                    navigation_item(page,'Analysis guide').click()
                    page.locator('[data-guide-method="ttest"]').click()
                    expect(group_select).to_have_value('group')
                    expect(question).to_contain_text('Across group, do the means of score differ?')
                    expect(execute).to_be_disabled()
                    if restore_saved:
                        page.locator('summary[aria-label="Saved analysis runs"]:visible').click()
                        saved=page.get_by_role('combobox',name='Saved analysis runs')
                        expect(saved.locator('option').nth(1)).to_be_attached(timeout=15000)
                        saved.select_option(index=1)
                        # Restoring a run opens its result. Reopen settings to inspect Run.
                        expect(page.locator('.analysis-meta:visible')).to_be_visible()
                        page.locator('.analysis-edit-settings:visible').click()
                    else:
                        question.get_by_role('button',name='Confirm these columns').click()
                    expect(execute).to_be_enabled(timeout=30000)
                    expect(page.locator('.analysis-results:visible')).to_be_visible()
                assert len(jobs)==1
                page.get_by_role('button', name=label(language, 'Send to dashboard'), exact=True).click()
                place = page.get_by_role('button', name=label(language, 'Place in dashboard'), exact=True)
                expect(place).to_be_visible(timeout=10000)
                place.click()
                expect(page.locator('.report-workspace')).to_be_visible(timeout=15000)
                review.capture(page, '11-result-staged-on-dashboard.png')
                # Dark theme is loaded from the persisted profile preference.
                profile = client.get('/api/me').json()
                profile['preferences'].update(theme='dark')
                client.patch('/api/me', json={key: profile[key] for key in
                                              ('display_name', 'preferences', 'revision')}).raise_for_status()
                page.goto(url + '/?view=work')
                open_guide(page, url, language)
                page.set_viewport_size({'width': 390, 'height': 844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'dark mobile guide overflows horizontally'
                review.capture(page, '12-dark-mobile-guide.png')
                review.check('Guide branch/backtracking, data entry, keyboard focus, mobile width, and no-auto-run workflow verified against real local API')
            finally:
                browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--language', choices=['en', 'ko'], default='en')
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-statistics-flow/after'))
    args = parser.parse_args()
    if not (args.dist / 'index.html').is_file():
        parser.error(f'Frontend build missing: {args.dist}')
    review = Review(93, args.dist.resolve(), args.output.resolve())
    review.report['language'] = args.language
    try:
        run(review, args.language)
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()
        print(f'Guided statistics browser checks passed; artifacts: {args.output}')


if __name__ == '__main__':
    main()
