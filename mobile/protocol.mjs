// Shared by the phone and computer. The relay never receives the pairing key.
const utf8 = new TextEncoder();
const hex = bytes => Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
export const random = (n=32) => hex(crypto.getRandomValues(new Uint8Array(n)));
export const valid = (s,n=64) => typeof s==='string' && s.length===n && /^[0-9a-f]+$/.test(s);
export const digest = async data => hex(new Uint8Array(await crypto.subtle.digest('SHA-256',
  typeof data==='string'?utf8.encode(data):data)));

export async function importKey(raw){
  if(!valid(raw))throw Error('配对密钥无效');
  const bytes=Uint8Array.from(raw.match(/../g),s=>parseInt(s,16));
  return crypto.subtle.importKey('raw',bytes,'AES-GCM',false,['encrypt','decrypt']);
}
function params(iv,device,id,kind) {
  if(!valid(device,32)||!valid(id,32))throw Error('设备或记录标识无效');
  return {name:'AES-GCM',iv,additionalData:utf8.encode(['tonggan',1,device,id,kind].join('/'))};
}
export async function seal(key,device,id,kind,value) {
  const iv=crypto.getRandomValues(new Uint8Array(12));
  const cipher=await crypto.subtle.encrypt(params(iv,device,id,kind),key,utf8.encode(JSON.stringify(value)));
  const bytes=new Uint8Array(12+cipher.byteLength);
  bytes.set(iv);bytes.set(new Uint8Array(cipher),12);
  return bytes;
}
export async function unseal(key,device,id,kind,packet) {
  const bytes=new Uint8Array(packet);
  const raw=await crypto.subtle.decrypt(params(bytes.subarray(0,12),device,id,kind),key,bytes.subarray(12));
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
}
export function originOf(value){
  const u=new URL(value);
  if(u.href!==u.origin+'/'||u.username||u.password||
     (u.protocol!=='https:'&&!(u.protocol==='http:'&&['127.0.0.1','localhost','[::1]'].includes(u.hostname)))){
    throw Error('中转地址请使用 HTTPS 域名，本机可用回环地址');
  }
  return u.origin;
}
export async function request(origin,token,endpoint,body={},method='POST'){
  const raw=method==='PUT';
  const headers={Authorization:'Bearer '+token};
  if(method!=='GET')headers['Content-Type']=raw?'application/octet-stream':'application/json';
  const r=await fetch(originOf(origin)+'/api/'+endpoint,{
    method,headers,redirect:'error',credentials:'omit',cache:'no-store',
    signal:AbortSignal.timeout(60000),
    body:method==='GET'?undefined:raw?body:JSON.stringify(body)
  });
  if(!r.ok){
    const error=Error((await r.json().catch(()=>null))?.error||'中转暂时不可用');
    error.status=r.status;throw error;
  }
  return method==='GET'?new Uint8Array(await r.arrayBuffer()):r.json();
}
