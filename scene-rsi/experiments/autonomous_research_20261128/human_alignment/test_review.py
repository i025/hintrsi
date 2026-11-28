"""Offline browser check with synthetic labels; never used as real human annotations."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BROWSER = '/srv/lab-disks/disk2/users/xymo/outdoorsmodel/fal-worldclaw/.runtime/browsers/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell'
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=BROWSER, args=['--no-sandbox','--disable-gpu'])
    context = browser.new_context(accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.goto((HERE/'review/index.html').as_uri())
    assert page.locator('.card img.reference').count() == 0
    page.locator('#objective').select_option('fidelity')
    assert page.locator('.card').count() > 0
    assert all(page.locator('img').evaluate_all('(xs)=>xs.map(x=>x.complete && x.naturalWidth>0)'))
    assert page.locator('.card select[data-field="preference"]').first.input_value() == ''
    first = page.locator('.card').first
    identifier = first.get_attribute('data-id')
    first.locator('select[data-field="preference"]').select_option('A')
    first.locator('select[data-field="strength"]').select_option('high')
    first.locator('select[data-field="confidence"]').select_option('medium')
    first.locator('[data-defect="orientation"]').check()
    first.locator('textarea').fill('SYNTHETIC ENGINEERING TEST ONLY')
    page.reload()
    page.locator('#objective').select_option('fidelity')
    first = page.locator('.card').first
    assert first.locator('select[data-field="preference"]').input_value() == 'A'
    assert first.locator('[data-defect="orientation"]').is_checked()
    with page.expect_download() as dl:
        page.locator('#export-json').click()
    json_export = dl.value.path()
    exported=json.loads(json_export.read_text())
    assert exported['annotations'][identifier]['reason']=='SYNTHETIC ENGINEERING TEST ONLY'
    with page.expect_download() as dl:
        page.locator('#export-csv').click()
    csv_text=dl.value.path().read_text(encoding='utf-8-sig')
    assert 'SYNTHETIC ENGINEERING TEST ONLY' in csv_text
    page.locator('#objective').select_option('plausibility')
    assert page.locator('.card img.reference').count()==0
    assert page.locator('.card').count()>0
    other=browser.new_context(accept_downloads=True)
    restored=other.new_page()
    restored.goto((HERE/'review/index.html').as_uri())
    restored.locator('#objective').select_option('fidelity')
    assert restored.locator('.card select[data-field="preference"]').first.input_value()==''
    restored.locator('#import').set_input_files(json_export)
    assert restored.locator('.card select[data-field="preference"]').first.input_value()=='A'
    assert restored.locator('.card [data-defect="orientation"]').first.is_checked()
    assert not errors, errors
    print(json.dumps({'kind':'offline_synthetic_engineering_test','case':identifier,'image_load':True,'initial_blank':True,'local_autosave_reload':True,'json_export_import':True,'csv_export':True,'plausibility_hides_reference':True,'javascript_errors':errors},ensure_ascii=False,indent=2))
    other.close()
    context.close()
    browser.close()
