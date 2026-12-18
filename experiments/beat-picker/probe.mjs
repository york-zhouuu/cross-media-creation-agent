import {connect} from './codex-bridge.mjs';
const client=await connect({enabled:process.argv.includes('--exp')});
try{
 console.log(JSON.stringify({tools:Object.keys(client.server.tools),meta:client.desc._meta}));
 console.log('Read:',JSON.stringify((await client.call('read_beat_selection')).structuredContent));
 if(!process.argv.includes('--read')){
  const r=await client.call('open_beat_picker');
  console.log('App tool:',r.isError?r.content:r.structuredContent?.tracks.map(t=>t.id));
  const doc=await client.widget();console.log('MCP App HTML:',doc.length,doc.slice(0,32));
 }
}finally{client.close()}
