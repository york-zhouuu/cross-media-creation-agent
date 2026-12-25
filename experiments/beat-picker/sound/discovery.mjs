import {z} from 'zod';

const id=z.string().min(1).max(128);
const ref=z.strictObject({id,version:z.number().int().positive()});
const word=z.string().trim().min(1).max(256);
const words=z.array(word).max(24);
const media=z.array(z.enum(['image','sound','text','pdf','article','qq','expression'])).min(1).max(7);
const time=z.strictObject({
  field:z.enum(['captured_at','created_at','collected_at','expressed_at']),
  period:z.enum(['last_week','this_week','yesterday','today']).optional(),
  from:word.optional(),to:word.optional(),clock:word.optional()
});
const filters=z.strictObject({
  media:media.optional(),time:time.optional(),place:z.union([word,words]).optional(),
  source:z.union([word,words]).optional(),requires:z.array(z.enum(['view','palette','play','play_note','rhythm','read','link'])).optional(),
  exclude:z.array(ref).max(100).optional(),exclude_terms:words.optional(),
  favorites_only:z.boolean().optional(),expressions_only:z.boolean().optional(),
  include_full_text:z.boolean().optional(),links:z.boolean().optional()
});
const slot=z.number().int().min(0).max(1);
const options={
  query:z.string().max(2000).optional(),terms:words.optional(),must:words.optional(),all_terms:z.boolean().optional(),
  filters:filters.optional(),page_size:z.number().int().min(1).max(5).optional(),direct:ref.optional(),
  anchor:ref.optional(),relation:z.enum(['history','similar','contrast']).optional(),
  axis:word.optional(),anchor_reason:ref.optional(),count:z.union([z.literal(1),z.literal(2)]).optional(),
  cross_media:z.boolean().optional()
};
const mode=z.enum(['search','related','explore']);
const discover=z.strictObject({...options,operation:id,mode,locked:ref.optional()});
const advance=z.strictObject({
  ...options,operation:id,session_id:id,revision:z.number().int().positive(),
  action:z.enum(['next','back','expand','pivot','lock','unlock','swap','restart','select','consume','cancel_hint','close']),
  items:z.array(id).min(1).max(5).optional(),mode:mode.optional(),locked:slot.optional(),
  replace:slot.optional(),media:media.optional(),selection_id:id.optional(),purpose:word.optional(),
  use:z.enum(['open','read','handoff','measure','together','hint','keep']).optional(),
  slot:z.number().int().min(0).max(4).optional(),hint_operation:id.optional(),confirmed:z.boolean().optional(),
  text:z.string().min(1).max(4000).optional(),intent:z.string().max(1000).optional(),
  style:z.enum(['similar','contrast','transfer','imagine']).optional()
});

export function registerDiscovery(mcp,ask){
  // The Python protocol is FIFO. A cancelled call still consumes its own reply.
  const pending=new Map();
  function register(name,description,inputSchema,readOnlyHint){
    mcp.registerTool(name,{description,inputSchema,
      annotations:{readOnlyHint,destructiveHint:false,openWorldHint:false}},async(args,{signal})=>{
      const hint=args.action==='consume'&&args.use==='hint';
      const key=JSON.stringify([args.session_id,args.operation]);
      const session=args.session_id;
      if(session && ['cancel_hint','swap','next','pivot','back','select','restart','close'].includes(args.action)){
        for(const item of pending.values()){
          if(item.session===session && item.revision===args.revision && (args.action!=='cancel_hint'||item.op===args.hint_operation)){
            item.cancel();
          }
        }
      }
      if(hint && pending.has(key)){
        const same=pending.get(key).signature===JSON.stringify(args);
        const status=same?'pending':'stale';
        return {structuredContent:{status},content:[{type:'text',text:status}]};
      }
      let cancel;
      const cancelled=new Promise(resolve=>{cancel=()=>resolve({result:{status:'cancelled'}})});
      const flight=ask(name,args);
      function abort(){
        cancel();
        if(hint)ask(name,{session_id:session,revision:args.revision,action:'cancel_hint',
          operation:crypto.randomUUID(),hint_operation:args.operation}).catch(()=>{});
        if(name==='discover_inspirations')flight.then(({result:r})=>{
          if(r?.session_id)ask('continue_discovery',{session_id:r.session_id,revision:r.revision,
            action:'close',operation:crypto.randomUUID()}).catch(()=>{});
        }).catch(()=>{});
      }
      signal?.addEventListener('abort',abort,{once:true});
      const response=Promise.race([flight,cancelled]).then(({result,error})=>{
        if(error)return {isError:true,content:[{type:'text',text:error}]};
        return {content:[{type:'text',text:JSON.stringify(result)}],structuredContent:result};
      }).finally(()=>{
        signal?.removeEventListener('abort',abort);
        if(hint)pending.delete(key);
      });
      if(hint)pending.set(key,{session,op:args.operation,revision:args.revision,signature:JSON.stringify(args),cancel});
      return response;
    });
  }
  register('discover_inspirations',
    '从个人库搜索、关联或随机探索。每次新操作用唯一 operation。search 传原句 query，复杂条件拆为 terms 和 filters，拍摄用 captured_at。related 传 anchor，默认 history。explore 先一件，主动要搭配 count=2。不主动提示。',
    discover,true);
  register('continue_discovery',
    '沿当前页 session_id 和 revision 继续，每步生成唯一 operation，重试原样。items 传当前 handle 数组。pivot 切模式，swap 换伴，back 返回。select 得 selection_id，consume 传 selection_id 和 use。together 只并置，measure、hint、keep 仅在孩子明确要求时传 confirmed=true。取消用 cancel_hint 和 hint_operation。',
    advance,false);
}
