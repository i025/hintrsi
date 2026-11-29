"""Exercise offline annotation UI without generating human experiment labels."""
import json
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
CHROME='/srv/lab-disks/disk2/users/xymo/rsi/world_run/browsers/chromium-1140/chrome-linux/chrome'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--pages',default='human_review_batch_03,private_case_review');args=parser.parse_args()
    results=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=CHROME,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
        for name in args.pages.split(','):
            page=browser.new_page(viewport={'width':1500,'height':1000});errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto((ROOT/name/'index.html').as_uri());page.wait_for_timeout(800)
            count=page.locator('#case option').count();broken=page.locator('#content img').evaluate_all('(xs)=>xs.filter(x=>!x.complete||x.naturalWidth===0).map(x=>x.src)')
            if name.startswith('human_review_batch_03'):
                assert page.evaluate('Object.keys(state.annotations).length')==0
                page.locator('[data-field="reason"]').fill('__UI_TEST_ONLY__')
                page.reload();page.wait_for_timeout(200)
                assert page.locator('[data-field="reason"]').input_value()=='__UI_TEST_ONLY__'
                page.evaluate('localStorage.clear()');page.reload();page.wait_for_timeout(200)
                assert page.evaluate('Object.keys(state.annotations).length')==0
                page.locator('#view').select_option('unified');page.wait_for_timeout(200)
                broken+=page.locator('#content img').evaluate_all('(xs)=>xs.filter(x=>!x.complete||x.naturalWidth===0).map(x=>x.src)')
                with page.expect_download() as download:page.locator('#json').click()
                obj=json.loads(Path(download.value.path()).read_text());assert obj['annotations']=={} and obj['annotation_kind']=='human'
                page.locator('#import').set_input_files({'name':'empty-progress-restore.json','mimeType':'application/json','buffer':json.dumps(obj).encode()})
                page.wait_for_timeout(100);assert page.evaluate('Object.keys(state.annotations).length')==0
                with page.expect_download() as csv_download:page.locator('#csv').click()
                csv_text=Path(csv_download.value.path()).read_text();assert 'preference' in csv_text and '__UI_TEST_ONLY__' not in csv_text
                for i in range(count):
                    page.locator('#case').select_option(str(i));page.wait_for_timeout(80)
                    broken+=page.locator('#content img').evaluate_all('(xs)=>xs.filter(x=>!x.complete||x.naturalWidth===0).map(x=>x.src)')
                page.locator('#case').select_option('0');page.wait_for_timeout(100)
                # No test preference or artificial feedback is saved as a research annotation.
            if page.locator('#content img').count():
                page.locator('#content img').first.click();assert page.locator('#zoom').evaluate('(x)=>x.open');page.locator('#close').click()
            page.screenshot(path=str(ROOT/'analysis'/(name+'_preview.png')),full_page=False)
            results.append({'page':name,'case_count':count,'script_errors':errors,'broken_initial_images':broken,
                            'human_answers_generated':False,'test_marker_cleared':True})
            assert not errors and not broken;page.close()
        browser.close()
    (ROOT/'analysis/review_page_checks.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,ensure_ascii=False))

if __name__=='__main__':main()
