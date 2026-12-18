import {build} from "esbuild";
import {readFileSync,writeFileSync,mkdirSync,existsSync} from "node:fs";
import {catalog} from "./catalog.mjs";
mkdirSync("dist",{recursive:true});
const res=await build({entryPoints:["view.mjs"],bundle:true,format:"iife",target:"es2022",write:false,minify:true,define:{__SOURCE_DATA__:JSON.stringify(catalog)}});
const script=res.outputFiles[0].text.replace(/<\/script/gi,"<\\/script");
writeFileSync("dist/widget.html",readFileSync("widget.html","utf8").replace("__VIEW__",()=>script));
if(existsSync("host.mjs"))await build({entryPoints:["host.mjs"],bundle:true,format:"esm",target:"es2022",outfile:"dist/host.js",minify:true});


const sound=await build({entryPoints:['sound/view.mjs'],bundle:true,format:'iife',target:'es2022',write:false,minify:true});
const soundJS=sound.outputFiles[0].text.replace(/<\/script/gi,'<\\/script');
writeFileSync('dist/sound.html',readFileSync('sound/page.html','utf8').replace('__APP__',()=>soundJS));
await build({entryPoints:['sound/host.mjs'],bundle:true,format:'esm',target:'es2022',outfile:'dist/sound-host.js',minify:true});


const capture=await build({entryPoints:['capture/view.mjs'],bundle:true,format:'iife',target:'es2022',write:false,minify:true});
const scriptCapture=capture.outputFiles[0].text.replace(/<\/script/gi,'<\\/script');
writeFileSync('dist/capture.html',readFileSync('capture/page.html','utf8').replace('__APP__',()=>scriptCapture));
