import {randomUUID} from "node:crypto";
import {mkdirSync,readFileSync,renameSync,writeFileSync} from "node:fs";
import {join} from "node:path";
import {homedir} from "node:os";
import {records} from "./catalog.mjs";
import {z} from "zod";
export const input={track_id:z.enum(["beat-a","beat-b"]), start_ms:z.number().int().min(0),end_ms:z.number().int().positive()};
export const request=z.object(input).strict();
export const dir=process.env.TONGGAN_PICKER_DIR||join(homedir(),".tonggan","beat-picker");
export function latest(){
 try{return JSON.parse(readFileSync(join(dir,"selection.json"),"utf8"))}
 catch(e){if(e.code==="ENOENT")return null;throw e}
}
export function save(payload){
 const {track_id,start_ms,end_ms}=request.parse(payload);
 const t=records.find(r=>r.id===track_id);
 if(start_ms>=end_ms||end_ms>t.duration_ms)throw Error("起点必须早于终点且不能超出原声");
 const onsets=t.events.filter(v=>v>=start_ms&&v<end_ms);
 const selection={selection_id:randomUUID(),source_id:track_id,version:t.version,title:t.title,sha256:t.sha256,
   start_ms,end_ms,duration_ms:end_ms-start_ms,beat_count:onsets.length,
   onsets_ms_in_clip:onsets.map(v=>v-start_ms),saved_at:new Date().toISOString(),stage:"selected"};
 mkdirSync(dir,{recursive:true,mode:0o700});
 const tmp=join(dir,selection.selection_id+".tmp");
 writeFileSync(tmp,JSON.stringify(selection,null,2)+"\n",{flag:"wx",mode:0o600});
 renameSync(tmp,join(dir,"selection.json"));return selection;
}
