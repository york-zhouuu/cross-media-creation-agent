import {registerDiscovery} from './discovery.mjs';
import {spawn} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {registerAppResource, registerAppTool, RESOURCE_MIME_TYPE} from '@modelcontextprotocol/ext-apps/server';
import {z} from 'zod';

const [library, python='python3', file] = process.argv.slice(2);
if (!library) throw Error('启动时请指定授权库目录');
const worker = spawn(python, ['-u','-m','tonggan.sound',library,...(file ? [file] : [])], {
  cwd:fileURLToPath(new URL('../../../',import.meta.url)), stdio:['pipe','pipe','inherit']
});
const waiting = [];
function ask(name,args) {
  if (worker.exitCode !== null || !worker.stdin.writable) return Promise.reject(Error('本地库未连接'));
  return new Promise(resolve => {
    waiting.push(resolve);
    worker.stdin.write(JSON.stringify({name,args})+'\n');
  });
}
createInterface({input:worker.stdout}).on('line', line => waiting.shift()?.(JSON.parse(line)));
worker.on('error',()=>console.error('本地库启动失败，请核对 Python 解释器路径。'));
worker.on('close', () => {
  for (const resume of waiting.splice(0)) resume({error:'本地库已断开，请重新连接'});
});
process.stdin.on('end', () => worker.stdin.end());
setInterval(() => ask('expire',{}).catch(()=>{}), 60000).unref();

const mcp = new McpServer({name:'tonggan-sound',version:'1.0.0'});
if(process.env.TONGGAN_DISCOVERY!=='0')registerDiscovery(mcp,ask);
const uri = 'ui://tonggan/sound-p1.html';
const token = z.string().regex(/^[0-9a-f]{32}$/);
const record = z.object({id:z.string().min(1),version:z.number().int().positive()}).strict();
const target = z.union([record,z.enum(['beat-a','beat-b','provided'])]);
const request = {request_id:token,selection_id:token};
const ms = z.number().int().nonnegative().optional();
const encoded = z.string().max(11184812);
const ui = {resourceUri:uri,permissions:{microphone:{}}};
registerAppResource(mcp,'通感 · 听与收藏',uri,{mimeType:RESOURCE_MIME_TYPE}, async()=>({
  contents:[{uri,mimeType:RESOURCE_MIME_TYPE,text:readFileSync(new URL('../dist/sound.html',import.meta.url),'utf8'),
             _meta:{ui:{permissions:ui.permissions,csp:{connectDomains:[],resourceDomains:[]}}}}]
}));

const captureUI = {resourceUri:'ui://tonggan/capture.html',permissions:{microphone:{},camera:{}}};
registerAppResource(mcp,'通感 · 收藏素材',captureUI.resourceUri,{mimeType:RESOURCE_MIME_TYPE},async()=>({
  contents:[{uri:captureUI.resourceUri,mimeType:RESOURCE_MIME_TYPE,
    text:readFileSync(new URL('../dist/capture.html',import.meta.url),'utf8'),
    _meta:{ui:{permissions:captureUI.permissions,csp:{connectDomains:[],resourceDomains:[]}}}}]
}));

function tool(name,description,inputSchema,{page=false,app=false,read=false,external=false}={}) {
  const config=page==='capture'?captureUI:ui;
  const meta = page ? {ui:config,'openai/outputTemplate':config.resourceUri} : app ? {ui:{visibility:['app']}} : {};
  registerAppTool(mcp,name,{description,inputSchema,_meta:meta,
    annotations:{readOnlyHint:read,destructiveHint:false,openWorldHint:external}}, async args => {
    const {result,error} = name==='capture_result'
      ? await ask('capture_action',{...args,action:'result'}) : await ask(name,args);
    if (error) return {isError:true,content:[{type:'text',text:error}]};
    if (name==='sound_audio'||(name==='capture_action'&&['file','page'].includes(args.action)))
      return {content:[{type:'text',text:'已载入操作页'}],_meta:result};
    return {content:[{type:'text',text:JSON.stringify(result)}],structuredContent:result};
  });
}
tool('open_sound','打开通感选段或录音页。collect 收藏，create 临时试用，record 录原声，comment 给指定对象补一句，listen 按原位置回听。可传已授权来源或库记录 ID 与版本。保留返回的两个标识以便查询。',{
  intent:z.enum(['collect','create','record','comment','listen']),target:target.optional(),
  discovery_id:token.optional(),slot:z.number().int().min(0).max(4).optional(),note:record.optional()
},{page:true,read:true});
tool('stage_sound','仅供页面暂存本次主动选择的 WAV。',{
  ...request,audio:encoded,title:z.string().min(1).max(256),recording:z.boolean()
},{app:true});
tool('sound_audio','仅供播放本次已获准的声音。',{...request,source:record},{app:true,read:true});
tool('confirm_sound','确认本页当前动作。',{
  ...request,source:record,action:z.enum(['whole','span','use','text','voice']),
  start_ms:ms,end_ms:ms,text:z.string().min(1).max(4000).optional(),voice:encoded.optional()
},{app:true});
tool('read_sound_result','仅查询本次交接的请求和选择。pending 未确认，cancelled 已取消。',request,{read:true});
tool('close_sound','结束本次任务并释放临时声音。cancel 为 true 时取消未提交选择。',{
  ...request,cancel:z.boolean()
});
tool('read_library','查询长期库。favorites 按 kind 列当前收藏，record 按 ID 读取，spans 查同一原声各段及其原话，expressions 查历次表达。',{
  view:z.enum(['record','spans','expressions','favorites']),kind:z.enum(['asset','span','expression']).optional(),
  id:z.string().min(1).optional(),version:z.number().int().positive().optional()
},{read:true});
tool('manage_sound','只用于用户明确请求。whole 直接收藏已交付音频，text 给唯一目标补一句，favorite 调整独立收藏，传当前收藏版本 expected。每次新操作生成唯一 operation，重试复用。',{
  operation:z.string().min(1).max(128),target:z.union([target,z.array(record).min(1)]).describe('文字追加有多个候选时传数组，返回 choose 时先让孩子选择'),action:z.enum(['whole','text','favorite']),
  text:z.string().min(1).max(4000).optional(),active:z.boolean().optional(),expected:ms
});
tool('remember_text','只在明确要求记下本人的一句话时直接保存。新的操作使用唯一 operation，重试复用。',{
  operation:z.string().min(1).max(128),text:z.string().min(1).max(100000)
});
tool('recent_mobile','按手机收下时间倒序列出电脑已收到的收藏。用 target 核对详情。sound 用 open_sound 回听，其他用 open_capture。',{
  limit:z.number().int().positive().max(100).optional()
},{read:true});
tool('search_capture','按原文、标题、地点、网址、点评或已获授权的口述线索查找收藏。仅划选公众号摘录时默认搜摘录，明确查全文才传 include_full_text。sound 用 open_sound，其他用返回的 mode 和 target 打开。',{
  query:z.string().min(1).max(1000),include_full_text:z.boolean().optional()
},{read:true});
tool('open_capture','打开通感收藏页。qq 曲目链接或补音频，image 图片圈选和拍照，text 自写，pdf 选页，article 公众号。传目标可回看或补充。',{
  mode:z.enum(['qq','image','text','pdf','article']),target:record.optional(),
  discovery_id:token.optional(),slot:z.number().int().min(0).max(4).optional()
},{page:'capture',read:true});
tool('capture_action','仅限操作页。确认时写入，检查 QQ 音乐时访问曲目页。',{
  request_id:token,action:z.enum(['verify','save','cancel','result','file','page','transcript','correct_transcript','retry_transcript']),
  payload:z.record(z.string(),z.unknown()).optional()
},{app:true,external:true});
tool('capture_result','按本次请求核对是否已保存及长期标识。',{request_id:token},{read:true});
const operation=z.string().min(1).max(128);
const intent=z.string().max(1000).optional();
const text=z.string().min(1).max(4000).optional();
tool('read_traits','查看已保存素材、片段或表达的当前线索、处理状态和可选历史。只读。',{
  target:record,history:z.boolean().optional()
},{read:true});
tool('trace_trait','按特质 ID 和版本回到具体依据、生产者、历史反馈和上游特质。',{
  trait:record
},{read:true});
tool('produce_traits','对明确指定的输入重算基础线索。解读、转写须本人授权且配置了本地处理器。suggest 仅在孩子要提示时提交 Codex 的临时解读。',{
  target:record,task:z.enum(['base','transcribe','interpret','suggest']),
  authorized:z.boolean().optional(),interpretation:text
});
tool('respond_trait','记录孩子主动的修改 correct、否定 deny、补充 add、认同 accept 或质疑测量 dispute。跳过不调用。重试沿用 operation。',{
  operation,trait:record,action:z.enum(['correct','deny','add','accept','dispute']),text
});
tool('observe_source','按本次意图重新观察已存目标或当前任务的临时声音。只复用可核对细节，返回预览依据，不写作品。',{
  target:record.optional(),temporary:z.object(request).strict().optional(),intent,
  region:z.object({x:z.number(),y:z.number(),w:z.number(),h:z.number()}).strict().optional(),
  manual:z.enum(['closer','apart']).optional()
});
tool('mix_sources','自由并置两件或更多授权内容。默认 together 不提示。用户主动请求时才尝试相似、反差、结构借用或想象。previous 与 locked 用于保留一件换另一件。',{
  targets:z.array(record).min(2),style:z.enum(['together','similar','contrast','transfer','imagine']).optional(),
  previous:z.string().optional(),locked:z.array(record).optional(),intent,suggestion:text
});
tool('keep_association','仅在明确收藏时保存当前搭配的一句话，原样保留建议时省略 text，改写时使用孩子原话。',{
  operation,mix_id:z.string(),confirmed:z.boolean(),text
});
tool('close_mix','结束这次搭配，不记录为否定、收藏或使用。',{mix_id:z.string()});
await mcp.connect(new StdioServerTransport());
