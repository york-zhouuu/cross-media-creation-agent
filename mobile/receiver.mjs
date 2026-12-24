import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {digest,importKey,seal,unseal,valid} from './protocol.mjs';
import {receiver,keyOf,devices} from './pairing.mjs';

export function importOne(library,device,submission,entry){
  const child=spawnSync(process.env.PYTHON_BIN||'python3',['-m','tonggan.mobile',library],{
    cwd:fileURLToPath(new URL('../',import.meta.url)),input:JSON.stringify({device,submission,entry}),
    stdio:['pipe','pipe','pipe'],encoding:'utf8',timeout:90000,maxBuffer:65536
  });
  if(child.status===42){
    const {pages}=JSON.parse(child.stdout);
    if(Number.isSafeInteger(pages)&&pages>0)return {invalidPage:true,pages};
  }
  if(child.status!==0)throw Error('电脑入库失败，请检查 Python、文件格式、Poppler 和磁盘空间');
  const record=JSON.parse(child.stdout);
  if(!record.id||!Number.isInteger(record.version))throw Error('无法核实回读结果');
  return record;
}

export async function syncOnce(config,importer=importOne){
  const api=receiver(config);
  await devices(config);
  const {items}=await api('inbox');
  const results=[];
  for(const {device,id,hash} of items){
    if(!valid(device,32)||!valid(id,32)||!valid(hash))throw Error('中转返回了无效标识');
    let reason='missing-key';
    try{
      const key=await importKey(keyOf(config,device));
      reason='transport';
      const packet=await api('item/'+device+'/'+id,{},'GET');
      reason='damaged';
      if(await digest(packet)!==hash)throw Error('密文校验失败');
      const entry=await unseal(key,device,id,'entry',packet);
      reason='import';
      const record=await importer(config.library,device,id,entry);
      if(record.invalidPage){
        // Terminal input error. Seal the reason and page count just like a successful receipt.
        const proof=await seal(key,device,id,'rejection',{hash,problem:'page',pages:record.pages});
        await api('reject',{device,id,hash,proof:Buffer.from(proof).toString('base64')});
        results.push({state:'failed',reason:'invalid'});
        continue;
      }
      // Never let the relay infer the record ID. Phone verifies the receipt before discarding its copy.
      const proof=await seal(key,device,id,'receipt',{hash,record});
      reason='transport';
      await api('ack',{device,id,hash,proof:Buffer.from(proof).toString('base64')});
      results.push({state:'received',record});
    }catch{
      if(reason!=='transport')await api('problem',{device,id,hash,reason}).catch(()=>{});
      results.push({state:'failed',reason});
    }
  }
  return results;
}
