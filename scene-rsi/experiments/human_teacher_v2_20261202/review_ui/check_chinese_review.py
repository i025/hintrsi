"""Engineering fixtures only; never writes to the live annotation service."""
import json
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
checks, errors = [], []
with sync_playwright() as engine:
    browser = engine.chromium.launch(executable_path='/tmp/scene-human-review-browser/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell', headless=True, args=['--no-sandbox', '--disable-dev-shm-usage'])
    page = browser.new_page(viewport={'width':1440,'height':1000})
    page.on('pageerror',lambda error:errors.append(str(error)))
    empty = {'schema':'scene-human-teacher-review-v1','experiment':'human-teacher-01','annotations':{},'exposures':{}}
    page.route('**/api/annotations',lambda route:route.fulfill(json=empty) if route.request.method=='GET' else route.continue_())
    page.goto('http://127.0.0.1:8767',wait_until='networkidle')
    old = dict(empty,annotations={'pair:terra-R01':{'reason':'ENGINEERING OLD ANNOTATION','updated_at':'2026-01-01T00:00:00Z'}})
    # Use a real pair key, preserving the earlier annotation schema.
    pair_id = page.evaluate('D.pairs[0].id')
    old['annotations']['pair:'+pair_id] = old['annotations'].pop('pair:terra-R01')
    with tempfile.NamedTemporaryFile(suffix='.json',mode='w') as stream:
        json.dump(old,stream);stream.flush()
        page.locator('#importFile').set_input_files(stream.name)
        page.wait_for_function("document.querySelector('#toast').textContent.includes('已导入')")
    assert page.locator('[data-field=reason]').input_value()=='ENGINEERING OLD ANNOTATION'
    page.locator('[data-reveal]').click()
    assert page.locator('.model-info').count()>4
    assert page.locator('textarea[data-field=opinion]').count()>0
    checks.append('Pair reveal exposes bilingual model output and independent opinion controls')
    page.locator('[data-mode=human]').click()
    page.locator('[data-reveal]').click()
    key='model:terra-B00:rgb_original:materials_and_texture'
    page.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    page.locator('textarea[data-key="'+key+'"][data-field=opinion]').fill('ENGINEERING TEST ONLY: 我的看法，不是研究标签。')
    page.locator('textarea[data-key="'+key+'"][data-field=correction]').fill('ENGINEERING TEST ONLY: 我的修正。')
    page.locator('input[data-key="'+key+'"][data-field=verdict][value=partial]').check()
    page.locator('input[data-key="'+key+'"][data-field=reviewed]').check()
    page.locator('#saveServer').click()
    page.wait_for_function("document.querySelector('#saveState').textContent.startsWith('已保存到项目')")
    saved=page.request.get('http://127.0.0.1:8767/api/annotations').json()
    assert saved['annotations'][key]['opinion'].startswith('ENGINEERING TEST ONLY')
    assert saved['annotations'][key]['source']['kind']=='model_information_review'
    assert saved['annotations']['pair:'+pair_id]['reason']=='ENGINEERING OLD ANNOTATION'
    page.reload(wait_until='networkidle')
    page.locator('[data-mode=human]').click()
    page.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    assert page.locator('textarea[data-key="'+key+'"][data-field=opinion]').input_value().startswith('ENGINEERING TEST ONLY')
    checks.append('New model-specific opinion, correction and verdict persist beside old annotations')
    page.locator('[data-mode=teacher]').click()
    page.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    hint_key='model:terra-initial-shared:initial_hint'
    page.locator('textarea[data-key="'+hint_key+'"][data-field=opinion]').fill('ENGINEERING TEST ONLY: 初始教师意见。')
    checks.append('Initial teacher Hint and review feedback have their own opinion fields')
    page.locator('[data-mode=summary]').click()
    with page.expect_download() as pending:page.locator('#csvExport').click()
    csv=Path(pending.value.path()).read_text()
    assert '我的看法' in csv and '我的修正' in csv and 'translation_version_seen' in csv
    with page.expect_download() as pending:page.locator('#summaryExport').click()
    exported=json.loads(Path(pending.value.path()).read_text())
    assert exported['annotations'][key]['source']['original']
    assert exported['annotations'][hint_key]['opinion']
    checks.append('JSON and CSV retain opinions, corrections, original source and translation version')
    page.locator('[data-mode=pairs]').click()
    page.locator('[data-reveal]').click()
    page.set_viewport_size({'width':390,'height':844})
    page.locator('.model-info').first.locator('summary').first.click()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    checks.append('Expanded bilingual model information fits mobile viewport')
    status=page.evaluate('ZH.metadata.status')
    if status=='complete':
        page.locator('[data-mode=teacher]').click()
        text=page.evaluate('D.teachers[0].documents.find(d=>d.title==="初始完整 Hint").text')
        assert page.evaluate('(text)=>Boolean(ZH.texts[text])',text)
        docs=page.evaluate('Object.keys(ZH.documents).length')
        assert docs>0
        assert page.evaluate('Object.keys(ZH.texts).length')>5000
        checks.append('Complete translation dictionary includes initial Hint and document overviews')
    page.close()
    clean=browser.new_page(viewport={'width':1440,'height':1000})
    clean.route('**/api/annotations',lambda route:route.fulfill(json=empty))
    clean.goto('http://127.0.0.1:8767',wait_until='networkidle')
    clean.locator('[data-mode=human]').click()
    clean.locator('[data-reveal]').click()
    clean.evaluate('document.fonts.ready')
    clean.locator('article.finding').first.scroll_into_view_if_needed()
    clean.screenshot(path=str(HERE/'preview-chinese.png'))
    assert clean.locator('textarea[data-field=opinion]').first.input_value()==''
    checks.append('Clean page has no prefilled human opinions')
    browser.close()
assert not errors,errors
result={'kind':'engineering_test_only','fixture_directory':'/tmp/scene-review-zh-test-annotations','real_annotations_modified':False,'translation_status':status,'checks':checks,'javascript_errors':errors}
(HERE/'chinese_web_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
