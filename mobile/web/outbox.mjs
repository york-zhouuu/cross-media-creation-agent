import {random,request,seal,unseal,digest} from '../protocol.mjs';
import {all,put,get,transact} from './db.mjs';

export const labels={image:'画面',sound:'声音',text:'文字',article:'公众号',qq:'QQ 音乐',pdf:'PDF'};
const describe=({mode,payload:p})=>
  (p.title||p.text||p.note||p.marks?.[0]?.excerpt||labels[mode]).trim().slice(0,55);

export async function stash(pair,entry,draft=false,id=random(16),replaceId){
  const kind=draft?'draft':'entry';
  const packet=await seal(pair.key,pair.device,id,kind,entry);
  const summary=await seal(pair.key,pair.device,id,'summary',{mode:entry.mode,title:describe(entry)});
  const item={id,device:pair.device,summary,when:Date.now(),state:draft?'draft':'local',
    packet:new Blob([packet]),hash:await digest(packet)};
  if(draft)await put('drafts',id,item);
  else if(replaceId)await transact(['queue'],store=>{
    const q=store('queue'),old=q.get(replaceId);
    old.onsuccess=()=>{
      const prior=old.result;
      if(prior?.device!==pair.device||!prior.rejection||prior.state!=='failed'){
        q.transaction.abort();return;
      }
      // Keep the original encrypted submission until the replacement gets a verified receipt.
      item.original=prior.original||{id:prior.id,packet:prior.packet};
      q.add(item,id);
      q.delete(replaceId);
    };
  });
  else await transact(['drafts','queue'],store=>{
    store('queue').add(item,id);
    store('drafts').delete(id);
  });
  return item;
}
export async function listItems(pair){
  const items=[...await all('drafts'),...await all('queue')].filter(r=>r.device===pair.device);
  items.sort((a,b)=>b.when-a.when);
  return Promise.all(items.map(async row=>{
    const summary=await unseal(pair.key,pair.device,row.id,'summary',row.summary);
    return {...row,...summary};
  }));
}
export async function loadDraft(pair,id){
  const row=await get('drafts',id);
  if(!row||row.device!==pair.device)throw Error('草稿已提交或无法取回');
  return unseal(pair.key,pair.device,id,'draft',await row.packet.arrayBuffer());
}
async function rejection(pair,row){
  const bytes=Uint8Array.from(atob(row.rejection),c=>c.charCodeAt(0));
  const proof=await unseal(pair.key,pair.device,row.id,'rejection',bytes);
  if(proof.hash!==row.hash||proof.problem!=='page'||!Number.isSafeInteger(proof.pages)||proof.pages<1)
    throw Error('未核实电脑的修改提示');
  return proof;
}
export async function loadCorrection(pair,id){
  const row=await get('queue',id);
  if(row?.device!==pair.device||!row.rejection||row.state!=='failed')throw Error('这条记录已经处理');
  const {pages}=await rejection(pair,row);
  const entry=await unseal(pair.key,pair.device,id,'entry',await row.packet.arrayBuffer());
  if(entry.mode!=='pdf')throw Error('请核对原始文件');
  return {...entry,pages};
}
async function update(item){
  await transact(['queue'],store=>{
    const q=store('queue'),r=q.get(item.id);
    r.onsuccess=()=>{
      if(r.result?.hash===item.hash&&r.result.state!=='received')q.put(item,item.id);
    };
  });
}
async function processQueue(pair,render){
  const api=(...args)=>request(location.origin,pair.writer,...args);
  const queue=(await all('queue')).filter(r=>r.device===pair.device);
  for(const row of queue.sort((a,b)=>a.when-b.when)){
    if(row.state==='received'||row.rejection)continue;
    if(!navigator.onLine)break;
    const {device,id}=row;
    try{
      let state=await api('status',{device,id});
      if(state.state==='missing'){
        render(id);
        state=await api('item/'+device+'/'+id,row.packet,'PUT');
      }
      if(state.hash!==row.hash)throw Error('标识或内容不符，已保留手机副本。');
      row.issue=null;
      if(state.state==='received'){
        const proof=await unseal(pair.key,device,id,'receipt',Uint8Array.from(atob(state.proof),c=>c.charCodeAt(0)));
        if(proof.hash!==row.hash||!proof.record?.id)throw Error('未核实电脑回执');
        row.state='received';
        delete row.packet;
        delete row.original;
      }else if(state.rejection){
        const pending={...row,rejection:state.rejection};
        await rejection(pair,pending);
        row.state='failed';
        row.rejection=state.rejection;
        row.issue='页码超出范围，请修改后重发';
      }else if(state.state==='waiting'){
        row.state='waiting';
      }else{
        row.state='failed';
        row.issue={damaged:'内容校验失败，手机副本仍在',import:'电脑暂未能保存，请检查格式或磁盘空间',
          'missing-key':'电脑缺少此设备的密钥'}[state.problem]||'请检查电脑接收程序';
      }
    }catch(e){
      row.issue=e.status===403?'设备授权已解除，请核对配对状态':
        e.status===507?'中转空间不足，请先打开电脑接收':
        e.status===409?'本次内容冲突，手机副本仍在':'暂时无法核实进度，稍后再试';
    }
    await update(row);
    render();
  }
  const received=(await all('queue')).filter(r=>r.state==='received').sort((a,b)=>b.when-a.when);
  if(received.length>20)await transact(['queue'],store=>{
    for(const row of received.slice(20))store('queue').delete(row.id);
  });
}
let running,again=false;
export function sync(pair,render){
  if(running){again=true;return running}
  running=(async()=>{
    do{
      again=false;
      const task=()=>processQueue(pair,render);
      if(navigator.locks)await navigator.locks.request('tg-mobile-upload',task);
      else await task();
    }while(again);
  })().finally(()=>{running=undefined;render()});
  return running;
}
