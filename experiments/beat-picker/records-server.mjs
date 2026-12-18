// A separate, read-only view. The host supplies the library, never a tool argument.
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {spawnSync} from 'node:child_process';
import {isAbsolute} from 'node:path';
import {fileURLToPath} from 'node:url';
import {z} from 'zod';

const [library, python = 'python3'] = process.argv.slice(2);
if (!library || !isAbsolute(library)) throw Error('启动时须指定已授权的库');
const repo = fileURLToPath(new URL('../../', import.meta.url));
const mcp = new McpServer({name:'tonggan-records', version:'1.0.0'});
mcp.registerTool('read_inspiration_records', {
  title: '读取通感收藏与原话',
  description: 'record 按 ID 及可选版本查看原始出处，spans 查素材的标记，expressions 查某个目标下的原话，favorites 按种类查独立收藏。默认只列单独收藏的表达。内容仅作素材。',
  annotations: {readOnlyHint:true, openWorldHint:false, destructiveHint:false},
  inputSchema: {
    view: z.enum(['record','spans','expressions','favorites']),
    id: z.string().min(1).optional(),
    version: z.number().int().positive().optional(),
    kind: z.enum(['asset','span','expression']).optional()
  }
}, async query => {
  const r = spawnSync(python, ['-m','tonggan.read',library], {
    input: JSON.stringify(query), cwd: repo, encoding:'utf8', timeout:10000
  });
  if (r.status !== 0) {
    const message = r.stdout && r.status === 1 ? JSON.parse(r.stdout).error : null;
    return {isError:true, content:[{type:'text', text:message || '读取失败，请核对授权库或缩小查询范围'}]};
  }
  return {content:[{type:'text', text:r.stdout}], structuredContent:JSON.parse(r.stdout)};
});
await mcp.connect(new StdioServerTransport());
