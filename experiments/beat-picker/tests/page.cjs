const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.BROWSER_PATH||undefined,args:['--mute-audio','--disable-background-networking','--autoplay-policy=no-user-gesture-required']});
 try{
 const p=await b.newPage({viewport:{width:540,height:820}}),errors=[];
 p.on('pageerror',x=>errors.push(x.message));p.on('console',m=>{if(m.type()==="error")console.log("console",m.text().slice(0,120))});
 await p.goto('http://127.0.0.1:17433/');
 async function get(){
  await p.frameLocator('iframe').locator('#confirm:enabled').waitFor({timeout:6000});
  const f=p.frames()[1];
  for(const width of [320,390,555,720,1200]){
   await p.setViewportSize({width,height:820});
   const dim=await f.evaluate(()=>[innerWidth,document.body.scrollWidth]);
   assert(dim[0]>=dim[1],JSON.stringify(dim))
  }
  return f;
 }
 let f=await get();
 const record=async(index,start,end)=>{
 const parsed=await f.evaluate(async({index,start,end})=>{
   const $=id=>document.getElementById(id);
   document.querySelector('[data-track="'+index+'"]').click();
   $('full').click();if(+$('start').value!==0||+$('end').value!==12)throw Error('all');
   $('reset').click();if(+$('start').value!==1||+$('end').value!==9)throw Error('reset');
   $('left').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
   if(+$('start').value!==1.01)throw Error('nudge');
   for(const [id,v]of [['start',start],['end',end]]){
    $(id).value=v;$(id).dispatchEvent(new Event('change'))
   }
   if($('loop').getAttribute('aria-pressed')!=='true')$('loop').click();
   await $('listen').onclick();if($('listen').textContent!=='停止试听')throw Error('playback');
   $('listen').click();$('loop').click();await $('confirm').onclick();
   return [$('feedback').textContent,$('stats').textContent];
 },{index,start,end});
 console.log(parsed);
 const ans=await p.evaluate(()=>[document.getElementById('summary').innerText,document.getElementById('summary').dataset.id]);
 console.log(ans);
 assert(ans[1]&&ans[0].includes(start*1000+' – '+end*1000)&&ans[0].includes(index?'beat-b':'beat-a'));
 };
 await record(0,1,9);
 await record(1,1.25,6.25);
 await p.reload();
 f=await get();
 const state=await f.evaluate(()=>[document.querySelector('[aria-pressed=true]').dataset.track,document.getElementById('start').value,document.getElementById('end').value]);
 assert.deepEqual(state,['1','1.25','6.25']);assert(!errors.length);
 console.log("reopened",state);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)})
