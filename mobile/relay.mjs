import {createServer} from 'node:http';
import {createHash,timingSafeEqual} from 'node:crypto';
import {DatabaseSync} from 'node:sqlite';
import {mkdirSync,readFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {originOf,valid} from './protocol.mjs';

const DAY=86400000;
const hash=value=>createHash('sha256').update(value).digest('hex');
const equal=(a,b)=>valid(a)&&valid(b)&&timingSafeEqual(Buffer.from(a),Buffer.from(b));
const types={'/':'text/html; charset=utf-8','/app.js':'text/javascript','/app.css':'text/css',
  '/sw.js':'text/javascript','/manifest.webmanifest':'application/manifest+json','/icon.svg':'image/svg+xml'};
function check(condition,status=400,message='请求无效'){
  if(!condition)throw Object.assign(Error(message),{status});
}
async function body(req,limit){
  check(!req.headers['content-length']||Number(req.headers['content-length'])<=limit,413,'提交过大');
  let n=0;const chunks=[];
  for await(const c of req){n+=c.length;check(n<=limit,413,'提交过大');chunks.push(c)}
  if(limit>8192)return Buffer.concat(chunks);
  try{
    const value=JSON.parse(Buffer.concat(chunks).toString());
    check(value&&typeof value==='object'&&!Array.isArray(value));return value;
  }catch{check(false)}
}

export async function startRelay({directory,readerHash,port=0,host='127.0.0.1',origin,
  now=Date.now,capacity=512*1024*1024}){
  if(!valid(readerHash)||!directory)throw Error('请配置专用数据目录和电脑凭据的 SHA-256');
  if(origin)origin=originOf(origin);
  if(host!=='127.0.0.1'&&!origin?.startsWith('https://'))throw Error('外部访问需要 HTTPS 反向代理和公开地址');
  mkdirSync(directory,{recursive:true,mode:0o700});
  const db=new DatabaseSync(join(directory,'relay.sqlite3'));
  db.exec('PRAGMA secure_delete=ON; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;'+
    'CREATE TABLE IF NOT EXISTS devices (device TEXT PRIMARY KEY,invite TEXT,expires INTEGER,writer TEXT,revoked INTEGER DEFAULT 0);'+
    'CREATE TABLE IF NOT EXISTS items (device TEXT,id TEXT,hash TEXT,packet BLOB,proof TEXT,problem TEXT,at INTEGER,PRIMARY KEY(device,id));');
  const run=(q,...args)=>db.prepare(q).run(...args);
  const get=(q,...args)=>db.prepare(q).get(...args);
  const list=(q,...args)=>db.prepare(q).all(...args);
  function purge(){
    run('DELETE FROM items WHERE (proof IS NULL AND at<=?) OR (proof IS NOT NULL AND at<=?)',now()-7*DAY,now()-30*DAY);
    run('DELETE FROM devices WHERE writer IS NULL AND expires<=?',now());
    run('UPDATE devices SET invite=NULL WHERE expires<=? AND invite IS NOT NULL',now());
  }
  purge();
  const tick=setInterval(purge,60000);tick.unref();
  function deviceFor(device,auth){
    check(valid(device,32));
    const row=get('SELECT * FROM devices WHERE device=?',device);
    check(row && !row.revoked && equal(row.writer,auth),403,'配对无效或已解除');
  }
  function state(row){
    if(!row)return {state:'missing'};
    if(row.problem==='invalid'&&row.proof)return {state:'failed',hash:row.hash,rejection:row.proof};
    if(row.proof)return {state:'received',hash:row.hash,proof:row.proof};
    return {state:row.problem?'failed':'waiting',hash:row.hash,problem:row.problem};
  }
  async function api(req,path){
    const token=req.headers.authorization?.match(/^Bearer ([a-f0-9]{64})$/)?.[1];
    check(token,401,'需要授权');
    const auth=hash(token),reader=equal(auth,readerHash);
    const item=path.match(/^item\/([a-f0-9]{32})\/([a-f0-9]{32})$/);
    if(item){
      const [,device,id]=item;
      if(req.method==='GET'){
        check(reader,403,'只有电脑能取回');
        const entry=get('SELECT packet FROM items WHERE device=? AND id=?',device,id);
        check(entry?.packet,404,'记录已处理或过期');
        return Buffer.from(entry.packet);
      }
      check(req.method==='PUT'&&req.headers['content-type']==='application/octet-stream');
      deviceFor(device,auth);
      const packet=await body(req,36*1024*1024);
      deviceFor(device,auth); // Revocation while streaming also takes effect.
      check(packet.length>28);
      const fingerprint=hash(packet);
      const old=get('SELECT hash,proof,problem FROM items WHERE device=? AND id=?',device,id);
      if(old){
        check(old.hash===fingerprint,409,'同一编号已有不同内容');
        return state(old);
      }
      const used=get('SELECT coalesce(sum(length(packet)),0) AS bytes,count(*) AS n FROM items');
      check(used.bytes+packet.length<=capacity && used.n<20000,507,'中转空间已满，请先运行电脑接收');
      run('INSERT INTO items(device,id,hash,packet,at) VALUES(?,?,?,?,?)',device,id,fingerprint,packet,now());
      return state({hash:fingerprint,problem:null});
    }
    check(req.method==='POST'&&req.headers['content-type']==='application/json');
    const p=await body(req,8192);
    const {device,id}=p;
    if(path==='claim'){
      check(valid(device,32)&&valid(p.writer));
      const row=get('SELECT * FROM devices WHERE device=?',device);
      check(row&&!row.revoked&&row.expires>now()&&equal(row.invite,auth),403,'二维码过期或无效');
      check(!row.writer||equal(row.writer,p.writer),409,'二维码已被使用');
      run('UPDATE devices SET writer=? WHERE device=?',p.writer,device);
      return {paired:true};
    }
    if(path==='status'){
      deviceFor(device,auth);check(valid(id,32));
      return state(get('SELECT hash,proof,problem FROM items WHERE device=? AND id=?',device,id));
    }
    check(reader,403,'只有电脑可执行此操作');
    if(path==='devices')return {devices:list('SELECT device,expires,writer IS NOT NULL AS paired,revoked FROM devices')};
    if(path==='inbox'){
      purge();
      return {items:list('SELECT device,id,hash,problem FROM items WHERE packet IS NOT NULL ORDER BY at')};
    }
    check(valid(device,32));
    if(path==='invite'){
      check(valid(p.invite));
      const expires=now()+10*60000;
      check(!get('SELECT device FROM devices WHERE device=?',device),409,'请重新生成邀请');
      run('INSERT INTO devices(device,invite,expires) VALUES(?,?,?)',device,p.invite,expires);
      return {expires};
    }
    if(path==='revoke'){
      check(get('SELECT device FROM devices WHERE device=?',device),404);
      db.exec('BEGIN IMMEDIATE');
      try{
        run('UPDATE devices SET revoked=1,invite=NULL WHERE device=?',device);
        run('DELETE FROM items WHERE device=?',device);
        db.exec('COMMIT');
      }catch(e){db.exec('ROLLBACK');throw e}
      return {revoked:true};
    }
    check(valid(id,32)&&valid(p.hash));
    const row=get('SELECT hash,proof FROM items WHERE device=? AND id=?',device,id);
    check(row&&row.hash===p.hash,409,'记录已变化或过期');
    if(path==='ack'||path==='reject'){
      check(typeof p.proof==='string'&&/^[A-Za-z0-9+/=]{40,2048}$/.test(p.proof));
      if(!row.proof)run('UPDATE items SET packet=NULL,proof=?,problem=?,at=? WHERE device=? AND id=?',
        p.proof,path==='reject'?'invalid':null,now(),device,id);
      return {received:path==='ack'};
    }
    if(path==='problem'){
      check(['damaged','import','missing-key'].includes(p.reason));
      run('UPDATE items SET problem=? WHERE device=? AND id=? AND proof IS NULL',p.reason,device,id);
      return {reported:true};
    }
    check(false,404);
  }
  const server=createServer(async(req,res)=>{
    const send=(code,value,type='application/json')=>{
      res.writeHead(code,{'Content-Type':type,'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
        'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Permissions-Policy':'geolocation=(), camera=(self), microphone=(self)',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"});
      res.end(type==='application/json'?JSON.stringify(value):value);
    };
    try{
      check(req.headers.host===new URL(origin).host && (!req.headers.origin||req.headers.origin===origin),403);
      if(req.url.startsWith('/api/')){
        const value=await api(req,req.url.slice(5));
        return send(200,value,Buffer.isBuffer(value)?'application/octet-stream':'application/json');
      }
      check(req.method==='GET'&&Object.hasOwn(types,req.url),404);
      const name=req.url==='/'?'index.html':req.url.slice(1);
      send(200,readFileSync(new URL('./dist/'+name,import.meta.url)),types[req.url]);
    }catch(e){send(e.status||500,{error:e.status?e.message:'中转暂时不可用'})}
  });
  await new Promise((accept,reject)=>{server.once('error',reject);server.listen(port,host,accept)});
  origin??='http://127.0.0.1:'+server.address().port;
  return {origin,purge,close:()=>{clearInterval(tick);server.close();server.closeAllConnections();db.close()}};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  process.umask(0o077);
  const r=await startRelay({directory:process.env.RELAY_DATA,readerHash:process.env.READER_HASH,
    port:Number(process.env.PORT||17860),origin:process.env.PUBLIC_ORIGIN,host:process.env.BIND||'127.0.0.1'});
  console.log('通感中转已启动',r.origin);
  for(const signal of ['SIGINT','SIGTERM'])process.once(signal,r.close);
}
