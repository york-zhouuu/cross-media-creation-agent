import test from "node:test";
import assert from "node:assert/strict";
import {mkdtempSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
process.env.TONGGAN_PICKER_DIR=mkdtempSync(join(tmpdir(),"tg-mcp-"));
const {save,latest}=await import("../storage.mjs");
const {records}=await import("../catalog.mjs");
test("仓库音频时刻与星星实验一致",()=>{
 assert.deepEqual(records.map(t=>t.events),[[1000,4000,6000,7500,8200,8700],[1000,1500,2200,3700,5700,8700]]);
});
test("半开区间，按片段起点计算",()=>{
 assert.equal(latest(),null);
 const x=save({track_id:"beat-a",start_ms:1000,end_ms:6000});
 assert.deepEqual(x.onsets_ms_in_clip,[0,3000]);assert.equal(x.duration_ms,5000);assert.equal(x.beat_count,2);
 assert.deepEqual(latest(),x);
});
test("无效或越界的选段不能覆盖记录",()=>{
 const prior=latest();
 for(const [track_id,start_ms,end_ms] of [["beat-c",10,100],["beat-b",1,1],["beat-b",5,0],["beat-a",-1,999],["beat-a",0,12001],["beat-a",.5,2]]){
  assert.throws(()=>save({track_id,start_ms,end_ms}));
 }
 assert.deepEqual(latest(),prior);
});
test("静音选段保留为静音，不伪造节奏",()=>{
 const x=save({track_id:"beat-b",start_ms:0,end_ms:500});
 assert.equal(x.beat_count,0);assert.deepEqual(x.onsets_ms_in_clip,[]);
});
