import {digest,importKey,random,valid,request} from '../protocol.mjs';
import {get,put,transact,all} from './db.mjs';

export function invitation(fragment){
  const [device,invite,key,...extra]=fragment.slice(6).split('.');
  if(!fragment.startsWith('#pair=')||!valid(device,32)||!valid(invite)||!valid(key)||extra.length)
    throw Error('配对码格式不对，请扫电脑上的新二维码。');
  return {device,invite,key};
}

export async function join(ticket){
  const known=await get('config','paired');
  if(known?.device===ticket.device)return known;
  if(known)throw Error('手机已有配对，请先在原库确认待收内容并断开。');
  let pending=await get('config','claim');
  if(pending?.device!==ticket.device){
    pending={device:ticket.device,invite:ticket.invite,writer:random(),key:await importKey(ticket.key)};
    await put('config','claim',pending);
  }
  await request(location.origin,pending.invite,'claim',{device:pending.device,writer:await digest(pending.writer)});
  const paired={device:pending.device,key:pending.key,writer:pending.writer};
  await transact(['config'],store=>{
    store('config').put(paired,'paired');
    store('config').delete('claim');
  });
  return paired;
}
export async function disconnect(){
  if((await all('drafts')).length||(await all('queue')).some(row=>row.state!=='received')){
    throw Error('仍有草稿或待收记录。请先交付或明确移除它们。');
  }
  await transact(['config','queue'],store=>{
    store('config').clear();
    store('queue').clear();
  });
}
