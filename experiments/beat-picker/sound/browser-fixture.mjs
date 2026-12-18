import {createRequire} from 'node:module';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {preview} from './preview.mjs';

const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH||'playwright');

export async function fixture(t,options={},micFile){
  const root=await mkdtemp(join(tmpdir(),'tg-sounds-'));
  t.after(()=>rm(root,{recursive:true,force:true}));
  const host=await preview({root,...options});
  t.after(()=>host.close());
  const args=['--mute-audio','--disable-background-networking','--use-fake-device-for-media-stream'];
  if(micFile)args.push('--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+micFile);
  const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||undefined,headless:true,args});
  t.after(()=>browser.close());
  const context=await browser.newContext({viewport:{width:600,height:880}});
  const page=await context.newPage();
  page.setDefaultTimeout(10000);
  const errors=[];
  page.on('pageerror',e=>{errors.push(e.message); console.error(e.message.slice(0,180))});
  page.on('console',s=>{if(s.type()==='error')console.error('console',s.text().slice(0,200))});
  t.after(()=>assert.deepEqual(errors,[]));
  const f=page.frameLocator('iframe');
  const el=id=>f.locator('#'+id);
  const hit=id=>el(id).click();
  const shown=id=>el(id).waitFor({state:'visible'});
  const values=async(a,b)=>{await el('start').fill(String(a));await el('end').fill(String(b))};
  const selected=async()=>[Number(await el('start').inputValue()),Number(await el('end').inputValue())];
  async function visit(){
    if(page.url()===host.url)await page.reload();
    else await page.goto(host.url);
    await f.locator('#status:not(:text("正在打开声音"))').waitFor();
    const error=await el('status').getAttribute('data-error');
    if(error==='true')throw Error(await el('status').innerText());
  }
  const favorite=async kind=>(await host.client.run('read_library',{view:'favorites',kind})).records;
  return {host,root,page,f,el,hit,shown,values,selected,visit,favorite};
}


export async function selection(page){
  return JSON.parse(await page.locator('#summary').getAttribute('data-selection'));
}
