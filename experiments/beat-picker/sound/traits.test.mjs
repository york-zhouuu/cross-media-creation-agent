import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {setTimeout as wait} from 'node:timers/promises';
import {connectSound} from './client.mjs';

const ref=({id,version})=>({id,version});

test('P2 · 真实 Codex 工具会话从入库、提炼、反馈和换搭配到重新组合',{timeout:65000},async t=>{
  const root=await mkdtemp(join(tmpdir(),'tg-traits-'));
  let client=await connectSound(root);
  t.after(async()=>{client.close();await rm(root,{recursive:true,force:true})});
  const run=(name,args)=>client.run(name,args);
  const archive=fileURLToPath(new URL('../../../docs/examples/obsidian-links.zip',import.meta.url));
  const png=execFileSync('unzip',['-p',archive,'*/*.png']).toString('base64');
  const {request_id}=await run('open_capture',{mode:'image'});
  const {record}=await run('capture_action',{request_id,action:'save',payload:{
    data:png,mime:'image/png',title:'车窗',note:'车一开，窗上的光往后跑',
    regions:[{x:0,y:0,w:.5,h:.5}]}});
  const photo=ref(record);
  const note=record.notes[0];
  const search=query=>run('search_capture',{query}).then(r=>r.matches);
  // Await background indexing without requesting synchronous production.
  let matches=[];
  for(let i=0;i<50&&!matches.length;i++){
    matches=await search('移动感');
    if(!matches.length)await wait(120);
  }
  assert.deepEqual(matches[0]?.target,photo);
  const clue=ref(matches[0].traits[0]);
  const evidence=await run('trace_trait',{trait:clue});
  assert.deepEqual(ref(evidence.subjects[0]),note);
  assert.equal(evidence.evidence[0].quote,'往后跑');
  const guess=await run('produce_traits',{target:photo,task:'suggest',
    interpretation:'孤独',authorized:true});
  const correction={trait:ref(guess),operation:'correct',action:'correct',text:'它在安静地等人'};
  const reply=await run('respond_trait',correction);
  assert.deepEqual(await run('respond_trait',correction),reply);
  assert.equal((await search('孤独')).length,0);
  assert.deepEqual((await search('等人'))[0].target,photo);
  const song=async key=>{
    const {request_id,selection_id,source}=await run('open_sound',{intent:'collect',target:key});
    const r=await run('confirm_sound',{request_id,selection_id,source,action:'span',start_ms:1000,end_ms:9000});
    return r.selection.record;
  };
  const a=await song('beat-a'),b=await song('beat-b');
  await run('produce_traits',{target:a,task:'base'});
  await run('produce_traits',{target:b,task:'base'});
  const view=await run('observe_source',{target:a,intent:'赶时间'});
  assert.deepEqual(view.preview.spacing.centers,[0,.38961,.649351,.844156,.935065,1]);
  const together=await run('mix_sources',{targets:[photo,a]});
  assert.equal(together.hint,null);
  const one=await run('mix_sources',{targets:[photo,a],previous:together.mix_id,style:'transfer'});
  assert.match(one.hint,/先疏后密/);
  const two=await run('mix_sources',{targets:[photo,b],locked:[photo],previous:one.mix_id,style:'transfer'});
  assert.match(two.hint,/先密后疏/);
  assert.deepEqual(one.contributions[0].traits,two.contributions[0].traits);
  const idea=await run('mix_sources',{targets:[photo,b],style:'imagine',suggestion:'路灯也在赶车'});
  assert.deepEqual(await search('路灯也在赶车'),[]);
  const confirm={operation:'save-idea',mix_id:idea.mix_id,confirmed:true,text:'最后一盏灯没赶上车'};
  const saved=await run('keep_association',confirm);
  assert.deepEqual(await run('keep_association',confirm),saved);
  const first=client.tid;
  client.close();
  client=await connectSound(root);
  assert.notEqual(client.tid,first);
  await assert.rejects(run('keep_association',confirm));
  const [found]=await search('没赶上车');
  assert.deepEqual(found.target,saved.record);
  const {records}=await run('read_library',{view:'favorites',kind:'expression'});
  assert.equal(records.length,1);
  assert.equal(records[0].author,'child');
  assert.equal(records[0].association.proposed_by,'codex');
  assert.deepEqual(records[0].sources.map(ref),[photo,b]);
  const quote=await run('remember_text',{operation:'say',text:'雨点像在给夜路打拍子'});
  const again=await run('mix_sources',{targets:[found.target,ref(quote)],style:'imagine'});
  assert.match(again.hint,/没赶上车/);
  await run('close_mix',{mix_id:again.mix_id});
  const history=await run('read_traits',{target:photo,history:true});
  assert.equal(history.feedback[0].label,'孤独');
  console.log('移动感 →',evidence.evidence[0].quote,'；',one.hint,two.hint,again.hint);
});
