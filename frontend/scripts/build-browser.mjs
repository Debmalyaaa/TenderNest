import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";

const out = "../docs/dashboard";
fs.mkdirSync(out, {recursive:true});
const nav = path.resolve("scripts/browser-nav.jsx");
await build({
  entryPoints:["scripts/browser-dashboard.jsx"], bundle:true, minify:true,
  jsx:"automatic", outfile:out+"/dashboard.js", legalComments:"linked",
  alias:{"next/link":nav,"next/navigation":nav,"@":path.resolve("src")},
  define:{"process.env.NODE_ENV":'"production"'}
});
const chunks=".next/static/chunks/";
const css=fs.readdirSync(chunks).filter(f=>f.endsWith(".css"))
  .map(f=>fs.readFileSync(chunks+f,"utf8")).find(s=>s.includes("--paper-hue"));
if (!css || !css.includes("@font-face")) throw Error("Run npm run build first");
const local=css.replace(/url\(\.\.\/media\/([^)]+\.woff2)\)/g,(_,file)=>{
  fs.copyFileSync(".next/static/media/"+file,out+"/"+file);
  return "url("+file+")";
}).replace(/\.[\w-]+_variable(?=\{--font-(?:overused|fragment))/g,":root");
fs.writeFileSync(out+"/dashboard.css",local);
