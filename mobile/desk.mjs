import {initialize,settings,devices,pair,revoke} from './pairing.mjs';
import {digest} from './protocol.mjs';
import {syncOnce} from './receiver.mjs';
import {spawn,spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
let analyzing=false;
function drainTraits(library){
  if(analyzing || process.env.TONGGAN_TRAITS==='0')return;
  analyzing=true;
  const worker=spawn(process.env.PYTHON_BIN||'python3',['-m','tonggan.traits',library],{
    cwd:fileURLToPath(new URL('../',import.meta.url)),stdio:'ignore'
  });
  worker.on('error',()=>console.error('本地分析未启动，保留待处理任务'));
  worker.on('close',()=>{analyzing=false});
}
import {setTimeout as sleep} from 'node:timers/promises';

process.umask(0o077);
const root=process.env.TONGGAN_LIBRARY;
const [cmd,arg]=process.argv.slice(2);
async function main(){
  if(!root)throw Error('请指定 TONGGAN_LIBRARY，和 Codex 使用同一目录');
  console.log('电脑灵感库',root);
  if(cmd==='init'){
    const config=initialize(root,arg);
    console.log('中转服务只需配置以下校验值，请勿复制电脑配置目录');
    console.log('READER_HASH='+await digest(config.reader));return;
  }
  const config=settings(root);
  if(cmd==='pair'){
    const {png,device,expires}=await pair(config);
    console.log('请在电脑上打开这张图片，用手机扫码。仅限本人使用。');
    console.log(png);
    console.log('设备',device,'有效期至',new Date(expires).toLocaleString('zh-CN'));
    return;
  }
  if(cmd==='devices'){
    for(const row of await devices(config))console.log(row.device,row.revoked?'已解除':row.paired?'已配对':'等待扫码');
    return;
  }
  if(cmd==='revoke'){
    if(!process.argv.includes('--discard-pending'))throw Error('撤销会清除该设备在中转的待收记录。先接收或明确加上 --discard-pending');
    await revoke(config,arg);console.log('已撤销该设备，电脑库不变');return;
  }
  if(cmd!=='sync'&&cmd!=='watch')throw Error('可用操作 init、pair、devices、revoke、sync、watch');
  const runtime=spawnSync(process.env.PYTHON_BIN||'python3',['-c',
    'import sys, tonggan.mobile; print(sys.version.split()[0])'],{
    cwd:fileURLToPath(new URL('../',import.meta.url)),encoding:'utf8',timeout:10000
  });
  if(runtime.status!==0)throw Error('无法启动接收程序，请将 PYTHON_BIN 指向 Python 3.11 或更高版本。');
  console.log('接收程序使用 Python',runtime.stdout.trim());
  do{
    try{
      const results=await syncOnce(config);
      const failed=results.filter(r=>r.state==='failed');
      if(cmd==='sync'||results.length)console.log('已接收',results.length-failed.length,'待处理',failed.length);
      if(failed.length)console.error('失败环节',[...new Set(failed.map(f=>f.reason))].join(', '));
      if(cmd==='sync'){drainTraits(config.library);if(failed.length)process.exitCode=1;return}
    }catch(e){
      if(cmd==='sync')throw e;
      console.error('暂时无法接收，稍后自动重试');
    }
    // Hand off only after syncOnce has returned. A failed analysis never changes a phone receipt.
    drainTraits(config.library);
    await sleep(15000);
  }while(true);
}
main().catch(error=>{
  if(error.code==='EEXIST')console.error('已有接收配置，已保留原配置');
  else if(error.code==='ENOENT')console.error('未找到接收配置，请核对库目录和初始化状态');
  else console.error(error.message);
  process.exitCode=1;
});
