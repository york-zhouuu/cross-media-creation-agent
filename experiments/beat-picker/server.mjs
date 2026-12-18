import {McpServer} from "@modelcontextprotocol/sdk/server/mcp.js";
import {StdioServerTransport} from "@modelcontextprotocol/sdk/server/stdio.js";
import {registerAppTool,registerAppResource,RESOURCE_MIME_TYPE} from "@modelcontextprotocol/ext-apps/server";
import {readFileSync} from "node:fs";
import {records,uri} from "./catalog.mjs";
import {latest,input,save} from "./storage.mjs";
import {z} from "zod";

const html=readFileSync(new URL("./dist/widget.html",import.meta.url),"utf8");
const mcp=new McpServer({name:"tonggan-beat-picker",version:"1.0.0"});
const readonly={readOnlyHint:true,openWorldHint:false,destructiveHint:false};
function result(text,structuredContent){return {content:[{type:"text",text}],structuredContent}}
registerAppResource(mcp,"通感 · 音乐选段",uri,{mimeType:RESOURCE_MIME_TYPE},
 async()=>({contents:[{uri,mimeType:RESOURCE_MIME_TYPE,text:html,
 _meta:{ui:{prefersBorder:true,csp:{connectDomains:[],resourceDomains:[]}}}}]}));
registerAppTool(mcp,"open_beat_picker",{
 title:"打开通感音乐选段",description:"当用户要求打开通感鼓点选段、试听甲乙或剪取一段鼓点时调用。展示交互界面，打开本身不会保存。用户确认后再用 read_beat_selection 读取。",
 annotations:readonly,inputSchema:{track_id:z.enum(["beat-a","beat-b"]).optional()},
 _meta:{ui:{resourceUri:uri},"openai/outputTemplate":uri,"openai/ui":{preferredModelDisplayMode:"inline"}}
},async({track_id})=>result("请选择鼓点并确认选段。尚未产生新记录。",{tracks:records,track_id:track_id??null,selection:latest()}));
registerAppTool(mcp,"save_beat_selection",{
 title:"确认这段声音",description:"仅由选段页在用户确认后保存。以毫秒为单位，含起点、不含终点。",
 annotations:{openWorldHint:false,destructiveHint:false,readOnlyHint:false},inputSchema:input,
 _meta:{ui:{visibility:["app"]}}
},async args=>{
 try{const selection=save(args);return result(JSON.stringify(selection),{selection})}
 catch(e){return {isError:true,content:[{type:"text",text:e.message}]}}
});
mcp.registerTool("read_beat_selection",{title:"读取通感已确认选段",description:"读取本机通感最近一次明确确认的鼓点、版本、起止毫秒和选段内声响。未确认时 selection 为 null。",annotations:readonly,inputSchema:{}},
 async()=>{const selection=latest();return result(selection?JSON.stringify(selection):"还没有确认过选段。",{selection})});
await mcp.connect(new StdioServerTransport());
