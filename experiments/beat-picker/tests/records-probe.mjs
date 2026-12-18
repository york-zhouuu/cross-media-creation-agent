// Run by tests/test_records.py against that test's isolated database, without a model turn.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {openSession} from '../codex-bridge.mjs';

const [root, python, span] = process.argv.slice(2);
const script = fileURLToPath(new URL('../records-server.mjs', import.meta.url));
const name = 'tonggan_records';
const overrides = [
  '-c', 'mcp_servers.'+name+'.command='+JSON.stringify(process.execPath),
  '-c', 'mcp_servers.'+name+'.args='+JSON.stringify([script, root, python])
];
async function read(queries) {
  const {tid, server, rpc, close} = await openSession(name, overrides);
  try {
    const tool = 'read_inspiration_records';
    assert.ok(server.tools[tool]);
    const views = [];
    for (const query of queries) {
      const result = await rpc('mcpServer/tool/call', {threadId:tid,server:name,tool,arguments:query});
      assert.ok(!result.isError, JSON.stringify(result.content));
      views.push(result.structuredContent.records);
    }
    return {tid, views};
  } finally {
    close();
  }
}
const a = await read([{view:'record', id:span}]);
const b = await read([{view:'expressions',id:span}, {view:'favorites'}]);
assert.notEqual(a.tid,b.tid);
assert.equal(a.views[0][0].id,span);
console.log(JSON.stringify(b.views));
