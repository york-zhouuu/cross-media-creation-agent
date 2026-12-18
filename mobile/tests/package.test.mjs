import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync,existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync,spawn} from 'node:child_process';
import {once} from 'node:events';
import {createServer,request as secureRequest} from 'node:https';
import {request as forward} from 'node:http';
import {createServer as socket} from 'node:net';
import {digest,random} from '../protocol.mjs';

test('解压后在独立进程启动，通过本机 HTTPS 代理检查授权与页面',async t=>{
  const root=mkdtempSync(join(tmpdir(),'tg-deploy-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  execFileSync(process.execPath,['package-relay.mjs']);
  execFileSync('tar',['-xzf','build/tonggan-relay.tar.gz','-C',root]);
  const cwd=join(root,'tonggan-relay');
  assert.ok(!existsSync(join(cwd,'node_modules')));
  for(const line of readFileSync(join(cwd,'SHA256SUMS'),'utf8').trim().split('\n')){
    const [expected,path]=line.split('  ');
    assert.equal(await digest(readFileSync(join(cwd,path))),expected);
  }
  execFileSync('openssl',['req','-x509','-newkey','rsa:2048','-nodes','-days','1','-keyout','local.key',
    '-out','local.pem','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1'],{cwd:root,stdio:'ignore'});
  const cert=readFileSync(join(root,'local.pem'));
  const reserved=socket();
  reserved.listen(0,'127.0.0.1');await once(reserved,'listening');
  const port=reserved.address().port;
  reserved.close();await once(reserved,'close');
  const proxy=createServer({cert,key:readFileSync(join(root,'local.key'))},(req,res)=>{
    const outgoing=forward({hostname:'127.0.0.1',port,method:req.method,path:req.url,headers:req.headers},r=>{
      res.writeHead(r.statusCode,r.headers);r.pipe(res);
    });
    outgoing.on('error',()=>res.writeHead(502).end());
    req.pipe(outgoing);
  });
  proxy.listen(0,'127.0.0.1');
  await once(proxy,'listening');
  const origin='https://127.0.0.1:'+proxy.address().port;
  const reader=random(),readerHash=await digest(reader);
  const node=spawn(process.execPath,['relay.mjs'],{cwd,env:{PORT:String(port),PUBLIC_ORIGIN:origin,
    RELAY_DATA:join(root,'relay-data'),READER_HASH:readerHash},stdio:['ignore','pipe','inherit']});
  t.after(()=>{node.kill();proxy.close();proxy.closeAllConnections()});
  await once(node.stdout,'data',{signal:AbortSignal.timeout(5000)});
  function get(path,token,requestOrigin=origin){
    return new Promise((resolve,reject)=>{
      const api=token!==undefined;
      const req=secureRequest(origin+path,{ca:cert,method:api?'POST':'GET',headers:api?
        {authorization:'Bearer '+token,origin:requestOrigin,'content-type':'application/json'}:{}},r=>{
          let text='';r.setEncoding('utf8');r.on('data',s=>text+=s);r.on('end',()=>resolve([r.statusCode,text]));
        });
      req.on('error',reject);req.end(api?'{}':undefined);
    });
  }
  const [code,html]=await get('/');
  assert.equal(code,200);assert.ok(html.includes('想留下什么'));
  assert.equal((await get('/sw.js'))[0],200);
  assert.equal((await get('/api/inbox',reader))[0],200);
  assert.equal((await get('/api/inbox',random()))[0],403);
  assert.equal((await get('/api/inbox',reader,'https://example.invalid'))[0],403);
  assert.equal((await get('/relay.sqlite3'))[0],404);
});
