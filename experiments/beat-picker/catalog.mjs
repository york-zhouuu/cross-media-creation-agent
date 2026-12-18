import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
const dir=new URL("../../examples/star-rhythm/",import.meta.url);
const raw=JSON.parse(readFileSync(new URL("library.json",dir),"utf8"));
export const catalog=raw.items.filter(x=>["beat-a","beat-b"].includes(x.id)).map(item=>{
  const wav=readFileSync(new URL(item.id+".wav",dir));
  if (wav.toString("ascii",0,4)!=="RIFF"||wav.toString("ascii",36,40)!=="data"||
      wav.readUInt16LE(20)!==1||wav.readUInt16LE(22)!==1||wav.readUInt16LE(34)!==16)throw Error("需要项目中的单声道 PCM WAV 样例");
  const hz=wav.readUInt32LE(24);
  const events=[],peaks=[],step=Math.round(hz/100);
  for(let i=0;i<(wav.length-44)/2;i+=step){
    let peak=0;
    for(let j=i;j<Math.min(i+step,(wav.length-44)/2);j++)peak=Math.max(peak,Math.abs(wav.readInt16LE(44+2*j)));
    peaks.push(peak/32768);
    const ms=Math.round(i*1000/hz);
    if(peak>2200&&ms-(events.at(-1)??-1000)>120)events.push(ms);
  }
  return {...item,events,peaks,sha256:createHash("sha256").update(wav).digest("hex"),duration_ms:Math.floor((wav.length-44)*500/hz),data:wav.toString("base64")};
});
if(catalog.length!==2)throw Error("缺少鼓点样例");
export const records=catalog.map(({data,peaks,...row})=>row);
export const uri="ui://tonggan/rhythm-picker-v1.html";
