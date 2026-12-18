import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {connectSound} from './client.mjs';

const key=({request_id,selection_id})=>({request_id,selection_id});
const choice=(p,start_ms,end_ms)=>({...key(p),source:p.source,action:'use',start_ms,end_ms});
test('Codex 交错确认、归属、取消、结束与重试',async()=>{
  const root=await mkdtemp(join(tmpdir(),'tg-requests-'));
  const a=await connectSound(root);
  let b;
  try{
    b=await connectSound(root);
    assert.notEqual(a.tid,b.tid);
    const list=async kind=>(await a.run('read_library',{view:'favorites',kind})).records;
    const x=await a.run('open_sound',{intent:'create',target:'beat-a'});
    const y=await b.run('open_sound',{intent:'create',target:'beat-b'});
    await assert.rejects(a.run('read_sound_result',key(y)));
    await assert.rejects(b.run('read_sound_result',{...key(y),selection_id:x.selection_id}));
    await assert.rejects(a.run('confirm_sound',{...choice(x,3420,9000),source:y.source}));
    const r=await a.run('confirm_sound',choice(x,3420,9000));
    assert.deepEqual(await a.run('confirm_sound',choice(x,3420,9000)),r);
    await assert.rejects(a.run('confirm_sound',choice(x,3421,9000)));
    assert.equal((await b.run('read_sound_result',key(y))).state,'pending');
    await b.run('confirm_sound',choice(y,1250,6250));
    for (const [client,p,start,end] of [[b,y,1250,6250],[a,x,3420,9000]]){
      const result=await client.run('read_sound_result',key(p));
      assert.deepEqual(result.selection,{action:'use',source:p.source,temporary:true,
        start_ms:start,end_ms:end,duration_ms:end-start});
      console.log(p.title,start,end,result.selection.duration_ms);
      await client.run('close_sound',{...key(p),cancel:false});
      await assert.rejects(client.run('read_sound_result',key(p)));
    }
    const z=await b.run('open_sound',{intent:'collect',target:'beat-b'});
    assert.equal((await b.run('read_sound_result',key(z))).state,'pending');
    await b.run('close_sound',{...key(z),cancel:true});
    assert.equal((await b.run('read_sound_result',key(z))).state,'cancelled');
    await assert.rejects(b.run('confirm_sound',{...choice(z,1,10),action:'span'}));
    assert.deepEqual(await list('span'),[]);
    assert.deepEqual(await list('asset'),[]);
    const q={operation:'first',action:'whole',target:'beat-a'};
    const original=await a.run('manage_sound',q);
    assert.deepEqual(await b.run('manage_sound',q),original);
    assert.equal((await list('asset')).length,1);
    assert.equal((await list('asset'))[0].playable,true);
    await assert.rejects(a.run('manage_sound',{...q,target:'../example.wav'}));
  }finally{
    a.close(); b?.close();
    await rm(root,{recursive:true,force:true});
  }
});
