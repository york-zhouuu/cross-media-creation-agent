import {get,remove} from './db.mjs';
import {join,invitation,disconnect} from './pair.mjs';
import {stash,listItems,loadDraft,loadCorrection,sync,labels} from './outbox.mjs';
import {editor} from './editor.mjs';

const $=id=>document.getElementById(id);
const states={local:'已暂存手机',draft:'仅草稿',waiting:'等待电脑取回',received:'电脑已收',failed:'待处理'};
let pair,screen,destroy,uploading,renderId=0;
function message(text,error=false){$('notice').textContent=text;$('notice').dataset.error=String(error)}
function guard(fn){return async(...args)=>{try{await fn(...args)}catch(e){message(e.message||'操作未完成，请重试。',true)}}}
function show(name){
  screen=name;
  for(const id of ['link','home','compose'])$(id).hidden=name!==id;
  $('settings').hidden=name!=='home';
  $('options').hidden=true;
  window.scrollTo(0,0);
}
function add(parent,tag,text,cls=''){
  const el=document.createElement(tag);
  el.textContent=text;el.className=cls;parent.append(el);return el;
}
async function render(){
  if(!pair||screen!=='home')return;
  const turn=++renderId;
  const rows=await listItems(pair);
  if(turn!==renderId||screen!=='home')return;
  $('settings').textContent=navigator.onLine?'已配对':'已离线';
  const count=rows.filter(r=>!['received','draft'].includes(r.state)).length;
  $('connection').textContent=navigator.onLine?(count?'还有 '+count+' 条等待电脑确认。':''):'已离线。重新联网并打开此页时会继续上传。';
  $('items').replaceChildren();
  if(!rows.length)add($('items'),'p','还没有记录，先留下一件喜欢的东西吧。','hint');
  for(const row of rows){
    const el=add($('items'),'div','','entry');
    el.dataset.state=row.state;
    add(el,'b',row.title||labels[row.mode]);
    add(el,'span',uploading===row.id?'上传中':states[row.state],'state');
    const at=new Date(row.when).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'});
    add(el,'small',labels[row.mode]+' · '+at+(row.issue?' · '+row.issue:''));
    if(row.state==='received')continue;
    const line=add(el,'div','','row');
    if(row.state==='draft'){
      add(line,'button','继续补充').onclick=guard(async()=>compose(row.mode,await loadDraft(pair,row.id),row.id));
    }else if(row.rejection){
      add(line,'button','修正页码').onclick=guard(async()=>compose('pdf',await loadCorrection(pair,row.id),undefined,row.id));
    }else if(row.issue||row.state==='failed'||row.state==='local'){
      add(line,'button','重试').onclick=guard(refresh);
    }
    add(line,'button',row.state==='draft'?'删除草稿':'移除手机副本','plain').onclick=guard(async()=>{
      if(uploading===row.id)return;
      if(!confirm(row.state==='draft'?'删除这份未发送的草稿？':'移除后手机无法重试，已发送的内容仍可能被电脑接收。确定移除？'))return;
      await remove(row.state==='draft'?'drafts':'queue',row.id);await render();
    });
  }
}
async function refresh(){
  if(!pair||screen!=='home')return;
  await render();
  await sync(pair,id=>{uploading=id;guard(render)()});
}
async function compose(mode,existing,id,replaceId){
  message('');show('compose');
  destroy=await editor(mode,existing,async(entry,draft)=>{
    await stash(pair,entry,draft,id,replaceId);
    message(draft?'草稿只留在手机上。':'手机已保存，请留意下方接收进度。');
  },()=>{
    destroy=null;show('home');guard(refresh)();
  });
}
for(const button of document.querySelectorAll('[data-action]')){
  button.onclick=guard(async()=>{
    const action=button.dataset.action;
    const choices={links:[['qq','QQ 音乐'],['article','公众号文章']],
      files:[['image','照片或截图'],['wav','WAV 音频、MP3 或 M4A'],['pdf','PDF 文件']]};
    if(!choices[action])return compose(action);
    const panel=$('options');
    panel.replaceChildren();panel.hidden=false;
    for(const [mode,title] of choices[action])add(panel,'button',title).onclick=guard(()=>compose(mode));
    panel.scrollIntoView({block:'nearest'});
  });
}
$('refresh').onclick=guard(refresh);
$('settings').onclick=()=>{
  $('device').textContent='设备编号 '+pair.device.slice(0,8);
  $('details').showModal();
};
$('ok').onclick=()=>$('details').close();
$('unlink').onclick=guard(async()=>{
  $('details').close();
  if(!confirm('清除本机配对和最近状态？要撤销设备授权，请在电脑端解除。'))return;
  await disconnect();location.reload();
});
window.addEventListener('online',guard(refresh));
window.addEventListener('offline',guard(render));
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')guard(refresh)()});
window.addEventListener('pagehide',()=>destroy?.());
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
setInterval(()=>{if(!document.hidden&&screen==='home'&&document.querySelector('.entry:not([data-state=received]):not([data-state=draft])'))guard(refresh)()},15000);

guard(async()=>{
  const fragment=location.hash;
  if(fragment)history.replaceState(null,'','/');
  if(!window.isSecureContext||!crypto.subtle)throw Error('请用 HTTPS 打开采集页。');
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>message('暂时无法离线打开，请保持联网。',true));
  pair=await get('config','paired');
  if(pair){
    show('home');
    if(fragment&&invitation(fragment).device!==pair.device)message('本机已经配对，保留原有连接。',true);
    await refresh();return;
  }
  show('link');
  const ticket=fragment?invitation(fragment):await get('config','claim');
  if(!ticket)return;
  $('pairTitle').textContent='和这台电脑配对？';
  $('pairHint').textContent='确认电脑上的设备编号以 '+ticket.device.slice(0,8)+' 开头。以后在这里收下的内容，将由这台电脑接收。';
  $('pair').hidden=false;
  $('pair').onclick=guard(async()=>{
    $('pair').disabled=true;
    try{
      pair=await join(ticket);
      navigator.storage?.persist?.().catch(()=>{});
      show('home');message('已配对，下次直接打开这里就能收集。');
      await refresh();
    }finally{$('pair').disabled=false}
  });
})();
