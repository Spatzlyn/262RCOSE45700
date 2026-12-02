import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const {chromium} = createRequire(import.meta.url)('playwright');
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'ko-KR'});
const errors=[],checks=[];
page.on('pageerror',e=>errors.push(e.message));
const view=async(index,phrase)=>{
  await page.locator('#steps button').nth(index).click();
  await page.waitForFunction(t=>document.querySelector('#app')?.textContent.includes(t),phrase);
};
try{
  const url=pathToFileURL(process.cwd()+'/frontend/f3-f5/app.html').href+'?api='+encodeURIComponent(process.env.TEST_API_URL||'http://127.0.0.1:8878');
  await page.goto(url);
  await page.waitForFunction(()=>document.querySelector('#app h1')?.textContent==='실행 목록');
  await page.locator('select[aria-label="Run"]').selectOption('v11_a_rev6_pilot6');
  await page.waitForFunction(()=>document.querySelector('#app')?.textContent.includes('prompt_v11_a_rev6'));
  checks.push('F1 actual v1.1 Rev6 Run');
  await view(1,'보조 항목 정답률');
  assert.match(await page.locator('#app').textContent(),/형식 통과/);
  checks.push('F2 report actual run with auxiliary metrics');
  await page.locator('#steps button').nth(2).click();
  const target=page.locator('button.item').filter({hasText:'pilot_002'});
  await target.waitFor({state:'visible'});
  await target.click();
  await page.waitForFunction(()=>document.querySelector('.stage')?.dataset.imageState==='loaded');
  assert.ok(await page.locator('.stage svg polygon').count()>0);
  checks.push('F3 to F5 Pilot002 actual image and reviewed driving-area polygon');
  await view(5,'공식 결과 아님');
  await page.waitForFunction(()=>document.querySelectorAll('.dbtn').length===28);
  assert.match(await page.locator('#app').textContent(),/첫 응답이 아니라 여러 시도/);
  assert.match(await page.locator('#app').textContent(),/채점 제외/);
  assert.match(await page.locator('#app').textContent(),/N\/A/);
  await page.locator('.dbtn[title="t2_160630_223_24150_f021"]').click();
  await page.waitForFunction(()=>document.querySelector('.verdict')?.textContent.includes('t2_160630_223_24150_f021'));
  checks.push('T2 28 times, explicit non-official flag, N/A, decision navigation');
  assert.deepEqual(errors,[]);
}finally{
  await writeFile(process.env.VERIFICATION_JSON||'final_1202_browser_verification.json',JSON.stringify({checks,errors},null,2));
  await browser.close();
}
console.log(checks.join('\n'));
