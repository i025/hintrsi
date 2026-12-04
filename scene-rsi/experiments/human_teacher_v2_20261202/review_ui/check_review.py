"""Engineering-only browser check; labels go to a separate temporary server."""
import json
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
checks = []
errors = []
with sync_playwright() as engine:
    browser = engine.chromium.launch(executable_path='/tmp/scene-human-review-browser/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell', headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    page = browser.new_page(viewport={'width':1440, 'height':1000})
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/api/annotations', lambda route: route.fulfill(json={'schema':'scene-human-teacher-review-v1','experiment':'human-teacher-01','annotations':{},'exposures':{}}), times=1)
    page.goto('http://127.0.0.1:8767', wait_until='networkidle')
    page.evaluate('document.fonts.ready')
    assert page.locator('figure img').count() == 3
    assert page.locator('input[type=radio]:checked').count() == 0
    checks.append('No prefilled human choices; all three comparison images load')
    page.locator('[data-field=fidelity][value=A]').check()
    page.locator('[data-field=preference][value=B]').check()
    page.locator('[data-field=reason]').fill('ENGINEERING TEST ONLY: independent fidelity and preference choices.')
    page.locator('[data-field=reviewed]').check()
    page.locator('#saveServer').click()
    page.wait_for_function("document.querySelector('#saveState').textContent.startsWith('已保存到项目')")
    page.reload(wait_until='networkidle')
    assert page.locator('[data-field=fidelity][value=A]').is_checked()
    assert page.locator('[data-field=preference][value=B]').is_checked()
    checks.append('Separate preference/fidelity survive project save and reload')
    page.locator('[data-mode=human]').click()
    page.locator('#markRegion').click()
    area = page.locator('#regionCanvas').bounding_box()
    page.mouse.move(area['x']+30,area['y']+30)
    page.mouse.down();page.mouse.move(area['x']+150,area['y']+100);page.mouse.up()
    assert page.locator('#regionCanvas .region').count() == 1
    page.locator('[data-field=overall]').fill('ENGINEERING TEST ONLY: a region and a comment.')
    page.locator('[data-reveal]').click()
    assert page.locator('article.finding').count() > 0
    page.locator('[data-field=verdict][value=disagree]').first.check()
    page.locator('[data-field=correction]').first.fill('ENGINEERING TEST ONLY: not a research annotation.')
    page.locator('#saveServer').click()
    page.wait_for_function("document.querySelector('#saveState').textContent.startsWith('已保存到项目')")
    checks.append('Region drawing, evidence reveal and per-finding correction save')
    for mode, count in [('human',21),('teacher',10),('pairs',9)]:
        page.locator('[data-mode='+mode+']').click()
        assert page.locator('#caseList button').count() == count
        for i in range(count):
            page.locator('#caseList button').nth(i).click()
            page.evaluate("document.querySelectorAll('figure img').forEach(i=>i.loading='eager')")
            page.wait_for_function("Array.from(document.querySelectorAll('figure img')).every(i=>i.complete && i.naturalWidth>0)")
        checks.append(f'All {count} {mode} records render without missing visible images')
    page.locator('[data-mode=teacher]').click()
    page.locator('#caseList button').nth(1).click()
    page.screenshot(path=str(HERE/'preview-teacher.png'),full_page=False)
    page.locator('[data-mode=summary]').click()
    with page.expect_download() as pending:
        page.locator('#summaryExport').click()
    exported = json.loads(Path(pending.value.path()).read_text())
    assert exported['annotation_kind'] == 'human_entered'
    assert exported['annotations']['run:terra-B00']['regions']
    assert exported['exposures']['terra-B00']['first_seen_at']
    with tempfile.NamedTemporaryFile(suffix='.json',mode='w') as stream:
        json.dump(exported,stream);stream.flush()
        page.locator('#importFile').set_input_files(stream.name)
        page.wait_for_function("document.querySelector('#toast').textContent.includes('已导入')")
    checks.append('JSON export/import retains source, regions and reveal timestamps')
    with page.expect_download() as pending:
        page.locator('#csvExport').click()
    assert 'ENGINEERING TEST ONLY' in Path(pending.value.path()).read_text()
    checks.append('CSV export includes entered comments')
    response = page.request.get('http://127.0.0.1:8767/api/annotations')
    assert response.json()['annotations']
    assert page.request.post('http://127.0.0.1:8767/api/annotations',data={'schema':'other','experiment':'other'}).status == 400
    assert page.request.get('http://127.0.0.1:8767/../serve.py').status == 404
    checks.append('Server rejects other review schema and does not expose source outside public')
    page.locator('[data-mode=pairs]').click()
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    checks.append('Mobile layout fits viewport')
    page.set_viewport_size({'width':1440,'height':1000})
    page.evaluate('localStorage.clear()')
    page.close()
    clean = browser.new_page(viewport={'width':1440,'height':1000})
    clean.route('**/api/annotations', lambda route: route.fulfill(json={'schema':'scene-human-teacher-review-v1','experiment':'human-teacher-01','annotations':{},'exposures':{}}))
    clean.goto('http://127.0.0.1:8767',wait_until='networkidle')
    clean.evaluate('document.fonts.ready')
    clean.screenshot(path=str(HERE/'preview-pairs.png'),full_page=False)
    clean.set_viewport_size({'width':390,'height':844})
    clean.screenshot(path=str(HERE/'preview-mobile.png'),full_page=False)
    browser.close()
assert not errors, errors
result={'kind':'engineering_test_only','model_calls':0,'human_labels_created':False,'fixture_directory':'/tmp/scene-human-review-qa-annotations','checks':checks,'javascript_errors':errors}
(HERE/'web_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
