"""Temporary browser input only; never creates research labels."""
import json
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
checks={};errors=[]
with sync_playwright() as p, tempfile.TemporaryDirectory(prefix='match-review-test-') as temporary:
    browser=p.chromium.launch(executable_path='/srv/lab-disks/disk2/users/xymo/rsi/world_run/browsers/chromium-1140/chrome-linux/chrome',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(accept_downloads=True)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((ROOT/'reports/disagreement_review.html').as_uri())
    assert page.evaluate('Object.keys(judgments).length')==0
    page.locator('#case').select_option('P006')
    page.wait_for_function('document.querySelector(".view img").complete')
    assert page.locator('.view img').first.evaluate('(im)=>im.naturalWidth>0')
    assert page.locator('[data-verdict]').count()>0
    assert all(value=='' for value in page.locator('[data-verdict]').evaluate_all('(els)=>els.map(e=>e.value)'))
    checks['model_proposals_do_not_prefill_human_verdicts']=True
    page.locator('[data-observation]').first.click()
    assert page.locator('.box').count()>0
    checks['actual_model_region_overlay']=True
    page.locator('[data-verdict]').first.select_option('partial')
    page.locator('[data-note]').first.fill('SYNTHETIC TEST ONLY')
    page.reload();page.locator('#case').select_option('P006')
    assert page.locator('[data-verdict]').first.input_value()=='partial'
    checks['autosave']=True
    with page.expect_download() as pending:page.locator('#export').click()
    target=Path(temporary)/'synthetic.json';pending.value.save_as(target)
    data=json.loads(target.read_text());assert data['task']=='semantic_defect_match_review'
    page.evaluate('localStorage.clear()');page.reload()
    page.locator('#import').set_input_files(target)
    page.wait_for_function('Object.keys(judgments).length>0')
    page.locator('#case').select_option('P006')
    assert page.locator('[data-verdict]').first.input_value()=='partial'
    checks['json_export_import']=True
    page.evaluate('localStorage.clear()');page.reload()
    assert not errors
    browser.close()
(ROOT/'reports/disagreement_browser_validation.json').write_text(json.dumps({'kind':'synthetic engineering check, not human review','checks':checks,'javascript_errors':errors},ensure_ascii=False,indent=2))
print(checks)
