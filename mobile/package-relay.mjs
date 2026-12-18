import {copyFileSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';

const files=['relay.mjs','protocol.mjs',...['index.html','app.css','app.js','icon.svg','manifest.webmanifest','sw.js'].map(f=>'dist/'+f),
  ...['Dockerfile','compose.yaml','.dockerignore','README.md','Caddyfile.example'].map(f=>'deploy/'+f)];
const out='build/tonggan-relay';
mkdirSync(out+'/dist',{recursive:true});
const hashes=[];
const names=files.map(file=>{
  const name=file.replace(/^deploy\//,'');
  copyFileSync(file,out+'/'+name);
  hashes.push(createHash('sha256').update(readFileSync(file)).digest('hex')+'  '+name);
  return 'tonggan-relay/'+name;
});
writeFileSync(out+'/SHA256SUMS',hashes.join('\n')+'\n');
execFileSync('tar',['-czf','build/tonggan-relay.tar.gz','-C','build',...names,'tonggan-relay/SHA256SUMS'],
  {env:{...process.env,COPYFILE_DISABLE:'1'}});
console.log('已生成 mobile/build/tonggan-relay.tar.gz');
