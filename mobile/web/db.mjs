let opening;
function open(){
  return opening??=new Promise((resolve,reject)=>{
    const req=indexedDB.open('tonggan-capture',1);
    req.onupgradeneeded=()=>{
      for(const store of ['config','drafts','queue'])req.result.createObjectStore(store);
    };
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
}
// Resolve only after the transaction commits. A successful put alone is not durable.
export async function transact(stores,fn,mode='readwrite'){
  const db=await open();
  return new Promise((resolve,reject)=>{
    const tx=db.transaction(stores,mode);
    tx.onabort=()=>reject(Error('手机未能保存，请检查浏览器存储空间。'));
    try{
      const request=fn(name=>tx.objectStore(name));
      tx.oncomplete=()=>resolve(request?.result);
    }catch(error){tx.abort();reject(error)}
  });
}
export const get=(s,id)=>transact([s],store=>store(s).get(id),'readonly');
export const all=s=>transact([s],store=>store(s).getAll(),'readonly');
export const put=(s,id,v)=>transact([s],store=>store(s).put(v,id));
export const remove=(s,id)=>transact([s],store=>store(s).delete(id));
