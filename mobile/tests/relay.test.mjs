import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {startRelay} from '../relay.mjs';
import {random,digest,request,importKey,seal,unseal} from '../protocol.mjs';

async function session(t,capacity){
  let clock=Date.now();
  const root=mkdtempSync(join(tmpdir(),'tonggan-relay-'));
  const reader=random(),readerHash=await digest(reader);
  const start=()=>startRelay({directory:root,readerHash,now:()=>clock,capacity});
  let relay=await start();
  t.after(()=>{relay.close();rmSync(root,{recursive:true,force:true})});
  const api=(...args)=>request(relay.origin,...args);
  async function invite(){
    const device=random(16),invite=random(),writer=random();
    await api(reader,'invite',{device,invite:await digest(invite)});
    async function claim(token=writer){
      return api(invite,'claim',{device,writer:await digest(token)});
    }
    return {device,writer,invite,claim};
  }
  return {api,reader,root,invite,advance:n=>{clock+=n;relay.purge()},restart:async()=>{relay.close();relay=await start()}};
}

test('配对码限时单用，手机不能取他人状态、拉取密文或管理设备',async t=>{
  const {api,reader,invite,advance}=await session(t);
  const a=await invite(),b=await invite();
  await a.claim();await a.claim();
  await assert.rejects(a.claim(random()),{status:409});
  advance(601000);
  await assert.rejects(b.claim(),{status:403});
  const c=await invite();await c.claim();
  await assert.rejects(api(a.writer,'status',{device:c.device,id:random(16)}),{status:403});
  await assert.rejects(api(a.writer,'inbox'),{status:403});
  await assert.rejects(api(a.writer,'devices'),{status:403});
  await assert.rejects(api(a.writer,'item/'+a.device+'/'+random(16),{},'GET'),{status:403});
  await api(reader,'revoke',{device:a.device});
  await assert.rejects(api(a.writer,'status',{device:a.device,id:random(16)}),{status:403});
  await assert.rejects(api(a.writer,'item/'+a.device+'/'+random(16),new Uint8Array(32),'PUT'),{status:403});
});

test('待收密文跨重启保留，重复投递幂等，错配拒绝，回执后清除',async t=>{
  const {api,reader,invite,root,restart,advance}=await session(t);
  const a=await invite();await a.claim();
  const {device,writer}=a,id=random(16),key=await importKey(random()),value={title:'private blue window'};
  const packet=await seal(key,device,id,'entry',value),path='item/'+device+'/'+id;
  const saved=await api(writer,path,packet,'PUT');
  await restart();
  assert.deepEqual(saved,await api(writer,path,packet,'PUT'));
  await assert.rejects(api(writer,path,await seal(key,device,id,'entry',value),'PUT'),{status:409});
  const raw=await api(reader,path,{},'GET');
  assert.deepEqual(await unseal(key,device,id,'entry',raw),value);
  await assert.rejects(unseal(key,device,random(16),'entry',raw));
  await assert.rejects(unseal(key,device,id,'receipt',raw));
  const db=()=>readFileSync(join(root,'relay.sqlite3'));
  assert.ok(!db().includes('private blue window')&&!db().includes(writer)&&db().includes(packet));
  assert.equal((await api(reader,'inbox')).items.length,1);
  await assert.rejects(api(reader,'ack',{device,id,hash:random(),proof:random()}));
  await api(reader,'ack',{device,id,hash:saved.hash,proof:random()});
  assert.ok(!db().includes(packet));
  assert.equal((await api(writer,path,packet,'PUT')).state,'received');
  assert.equal((await api(reader,'inbox')).items.length,0);
  advance(31*86400000);
  assert.equal((await api(writer,'status',{device,id})).state,'missing');
});

test('滞留量受限，待交付内容到期后允许从手机重投',async t=>{
  const {api,reader,invite,advance}=await session(t,50);
  const a=await invite();await a.claim();
  const id=random(16),path='item/'+a.device+'/'+id,packet=new Uint8Array(40);
  await api(a.writer,path,packet,'PUT');
  await assert.rejects(api(a.writer,'item/'+a.device+'/'+random(16),packet,'PUT'),{status:507});
  advance(8*86400000);
  assert.equal((await api(reader,'inbox')).items.length,0);
  assert.equal((await api(a.writer,path,packet,'PUT')).state,'waiting');
});
