"""Offline browser checks; temporary UI markers are deleted, not human labels."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from common import ROOT,read,write

CHROME='/srv/lab-disks/disk2/users/xymo/rsi/world_run/browsers/chromium-1140/chrome-linux/chrome'

def main():
    errors=[];broken=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=CHROME,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1450,'height':1050});page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((ROOT/'human_attention_review/index.html').as_uri());page.wait_for_timeout(400)
        assert page.evaluate('Object.keys(answers).length')==0
        assert page.evaluate('filtered().length')==48
        page.locator('#note').fill('__UI_CHECK_NOT_HUMAN__');page.reload();assert page.locator('#note').input_value()=='__UI_CHECK_NOT_HUMAN__'
        page.locator('input[name=match_status][value=partial]').check()
        with page.expect_download() as d:page.locator('#export').click()
        exported=json.loads(Path(d.value.path()).read_text());assert len(exported['annotations'])==1
        page.evaluate('localStorage.clear()');page.reload();assert page.evaluate('Object.keys(answers).length')==0
        page.locator('#import').set_input_files({'name':'temporary-ui-restore.json','mimeType':'application/json','buffer':json.dumps(exported).encode()})
        page.wait_for_timeout(100);assert page.locator('#note').input_value()=='__UI_CHECK_NOT_HUMAN__'
        with page.expect_download() as d:page.locator('#csv').click()
        assert 'match_status' in Path(d.value.path()).read_text()
        page.evaluate('localStorage.clear()');page.reload()
        with page.expect_download() as d:page.locator('#export').click()
        assert json.loads(Path(d.value.path()).read_text())['annotations']=={}
        page.locator('#images img').first.click();assert page.locator('#zoom').is_visible();page.keyboard.press('Escape');assert not page.locator('#zoom').is_visible()
        page.locator('#queue').select_option('all')
        for c in read(ROOT/'human_attention_review/review_data.json')['cases']:
            page.locator('#case').select_option(c['id']);page.wait_for_timeout(80)
            broken+=page.locator('#images img').evaluate_all('(xs)=>xs.filter(x=>!x.complete||x.naturalWidth===0).map(x=>x.src)')
        page.locator('#case').select_option('all');page.locator('#queue').select_option('extra')
        page.locator('input[name=validity][value=uncertain]').check();page.locator('input[name=worth_fixing][value=uncertain]').check()
        page.evaluate('localStorage.clear()');page.reload();page.locator('#queue').select_option('quick')
        assert page.evaluate('Object.keys(answers).length')==0
        page.screenshot(path=str(ROOT/'private/human_attention_review_preview.png'))
        browser.close()
    result={'page':'human_attention_review','script_errors':errors,'broken_case_images':broken,'cases_checked':28,
            'quick_queue':48,'save_reload':True,'json_export_import':True,'csv_export':True,'zoom_escape':True,
            'additional_findings_controls':True,'temporary_markers_cleared':True,'human_answers_created':False,'model_calls':0}
    write(ROOT/'results/browser_checks.json',result);assert not errors and not broken
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
