import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {digest,random,request,seal,unseal,importKey} from '../protocol.mjs';
import {initialize,keyOf,pair,settings,receiver} from '../pairing.mjs';
import {startRelay} from '../relay.mjs';
import {importOne,syncOnce} from '../receiver.mjs';
import {connectSound} from '../../experiments/beat-picker/sound/client.mjs';
import {PNG} from 'pngjs';
import jsQR from 'jsqr';
import {invitation} from '../web/pair.mjs';

export async function setup(t){
  const root=mkdtempSync(join(tmpdir(),'tg-sync-')),library=join(root,'computer');
  const config=initialize(library,'http://localhost');
  const relay=await startRelay({directory:join(root,'relay'),readerHash:await digest(config.reader)});
  t.after(()=>{relay.close();rmSync(root,{recursive:true,force:true})});
  config.origin=relay.origin;
  const {png,device}=await pair(config);
  const img=PNG.sync.read(readFileSync(png));
  const {invite}=invitation(new URL(jsQR(img.data,img.width,img.height).data).hash);
  const writer=random();
  const phone=(...args)=>request(relay.origin,writer,...args);
  await request(relay.origin,invite,'claim',{device,writer:await digest(writer)});
  const key=await importKey(keyOf(config,device));
  const send=async(entry,id=random(16))=>{
    const packet=await seal(key,device,id,'entry',entry);
    await phone('item/'+device+'/'+id,packet,'PUT');
    return id;
  };
  return {config,device,key,send,phone,library};
}
const entry=(mode,payload)=>({schema:1,mode,payload,collectedAt:'2026-12-16T08:09:11.010Z'});

test('写库后丢失回执、再次主动提交和真实 Codex 新会话取回',async t=>{
  const {config,key,send,device,phone,library}=await setup(t);
  const idea=entry('text',{text:'蓝窗像海浪',note:'在展厅'});
  const id=await send(idea);
  let first;
  await syncOnce(config,(...args)=>{first=importOne(...args);throw Error('模拟电脑在确认前关闭')});
  assert.equal((await phone('status',{device,id})).state,'failed');
  const recovered=await syncOnce({...settings(library),origin:config.origin});
  assert.deepEqual(recovered[0].record,first);
  const receipt=await phone('status',{device,id});
  const proof=await unseal(key,device,id,'receipt',Buffer.from(receipt.proof,'base64'));
  assert.equal(proof.hash,receipt.hash);
  assert.deepEqual(proof.record,first);
  await send(idea);
  const [{record:other}]=await syncOnce(config);
  assert.notEqual(other.id,first.id);
  const client=await connectSound(library);
  try{
    const {records}=await client.run('recent_mobile',{});
    assert.equal(records.length,2);
    assert.equal(records[0].collected_at,idea.collectedAt);
    assert.notEqual(records[0].received_at,idea.collectedAt);
    const page=await client.run('open_capture',{mode:'text',target:first});
    assert.equal(page.original.text,idea.payload.text);
    assert.equal(page.notes[0].text,idea.payload.note);
  }finally{client.close()}
});

test('坏包、未完成文件不会阻塞后续音轨，回执前核对片段和原件',async t=>{
  const {config,device,send,phone,library}=await setup(t);
  await phone('item/'+device+'/'+random(16),new Uint8Array(64),'PUT');
  await send(entry('image',{mime:'image/png',data:'xxxx'}));
  const data=readFileSync(new URL('../../examples/star-rhythm/beat-a.wav',import.meta.url)).toString('base64');
  await send(entry('sound',{title:'窗外的节奏',source:'file',data,position:{start_ms:3420,end_ms:9000},note:'雨声'}));
  const results=await syncOnce(config);
  assert.deepEqual(results.map(r=>r.reason||r.state),['damaged','import','received']);
  assert.equal((await receiver(config)('inbox')).items.length,2);
  const client=await connectSound(library);
  try{
    const {records}=await client.run('recent_mobile',{limit:3});
    assert.equal(records.length,1);
    const p=await client.run('open_sound',{intent:'listen',target:records[0].target});
    assert.deepEqual([p.start_ms,p.end_ms],[3420,9000]);
    const {matches}=await client.run('search_capture',{query:'雨声'});
    assert.deepEqual(matches[0].target,records[0].target);
  }finally{client.close()}
});
