import {build} from 'esbuild';
import {copyFileSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
mkdirSync('dist',{recursive:true});
await build({entryPoints:['web/app.mjs'],bundle:true,format:'esm',minify:true,target:'es2022',outfile:'dist/app.js'});
const hash=createHash('sha256').update(readFileSync('dist/app.js'));
for(const file of ['index.html','app.css','manifest.webmanifest','icon.svg']){
  copyFileSync('web/'+file,'dist/'+file);
  hash.update(readFileSync('web/'+file));
}
const sw=readFileSync('web/sw.js','utf8');
writeFileSync('dist/sw.js',sw.replace('__BUILD__',hash.update(sw).digest('hex').slice(0,16)));
