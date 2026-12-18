import {existsSync,mkdirSync,readFileSync,realpathSync,writeFileSync,unlinkSync,chmodSync} from 'node:fs';
import {join} from 'node:path';
import QRCode from 'qrcode';
import {digest,originOf,random,request,valid} from './protocol.mjs';

const file=(library,name)=>join(library,'.mobile',name);
export function initialize(root,origin){
  mkdirSync(root,{mode:0o700,recursive:true});
  const library=realpathSync(root);
  const settings={origin:originOf(origin),reader:random(),library};
  mkdirSync(file(root,''),{mode:0o700,recursive:true});
  chmodSync(file(root,''),0o700);
  writeFileSync(file(root,'receiver.json'),JSON.stringify(settings),{flag:'wx',mode:0o600});
  return settings;
}
export function settings(root){
  const config=JSON.parse(readFileSync(file(root,'receiver.json'),'utf8'));
  if(config.library!==realpathSync(root)||!valid(config.reader))throw Error('接收配置与本机库不匹配');
  originOf(config.origin);
  return config;
}
export function receiver(config){
  return (endpoint,payload,method)=>request(config.origin,config.reader,endpoint,payload,method);
}
function keyPath(root,device){
  if(!valid(device,32))throw Error('设备编号无效');
  return file(root,device+'.key');
}
export function keyOf(config,device){
  return readFileSync(keyPath(config.library,device),'utf8');
}
export async function pair(config){
  const device=random(16),invite=random(),key=random(),path=keyPath(config.library,device);
  writeFileSync(path,key,{flag:'wx',mode:0o600});
  let expires;
  try{
    ({expires}=await receiver(config)('invite',{device,invite:await digest(invite)}));
  }catch(e){
    unlinkSync(path);throw e;
  }
  // Never publish this PNG to the relay or pass the fragment to a remote QR generator.
  const url=config.origin+'/#pair='+[device,invite,key].join('.');
  const png=file(config.library,'pair-'+device+'.png');
  const data=await QRCode.toBuffer(url,{width:600,margin:4,errorCorrectionLevel:'M'});
  writeFileSync(png,data,{mode:0o600,flag:'wx'});
  return {device,png,expires};
}
export async function devices(config){
  const {devices}=await receiver(config)('devices');
  const live=new Set(devices.filter(d=>!d.revoked&&!d.paired&&d.expires>Date.now()).map(d=>d.device));
  for(const name of (await import('node:fs')).readdirSync(file(config.library,''))){
    const match=name.match(/^pair-([a-f0-9]{32})\.png$/);
    if(match&&!live.has(match[1]))unlinkSync(file(config.library,name));
  }
  return devices;
}
export async function revoke(config,device){
  const path=keyPath(config.library,device);
  await receiver(config)('revoke',{device});
  if(existsSync(path))unlinkSync(path);
  await devices(config);
}
