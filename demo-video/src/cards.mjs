import {readFileSync,writeFileSync,existsSync,readdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
const read=p=>readFileSync('../'+p,'utf8').trim();
const rows=p=>read('data/'+p+'.csv').split('\n').slice(1).map(l=>l.split(','));
const nodes=rows('nodes'), links=rows('edges').map(([a,b])=>[a,b].map(k=>nodes.findIndex(n=>n[0]===k)));
const pt=([a,b])=>[(b-121.75)*145,(10-a)*145];
const coast=JSON.parse(read('data/mindanao_outline.json')).rings.map(r=>'M'+r.map(pt).map(([x,y])=>x.toFixed(1)+','+y.toFixed(1)).join('L')+'Z').join('');
let cards=[['graph',129,131,'Adjacency list','Each corridor appears in both hubs’ lists.'],['dijkstra',101,105,'Dijkstra’s algorithm','A cheaper path updates the heap.'],['kruskal',131,135,'Union-find','Join two groups only if they’re separate.'],['hash_table',329,334,'Separate chaining','Follow the links until the name matches.']].map(([file,a,b,title,info])=>{
const lines=read('src/'+file+'.py').split('\n').slice(a-1,b).map((l,i)=>[a+i,l.trimEnd()]).filter(([,l])=>!l.trim().startsWith('#'));
const indent=Math.min(...lines.map(([,l])=>l.search(/\S/)));
return {file,a,title,info,lines:lines.map(([n,l])=>[n,l.slice(indent)])}
});
writeFileSync('src/assets.json',JSON.stringify({coast,points:nodes.map(n=>pt(n.slice(4,6))),links,cards}));
const chrome=process.env.CHROME||process.env.HOME+'/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell';
const args=existsSync(chrome)?['--browser-executable='+chrome]:[];
for(const id of ['Graph','Heap','Union','Chain','Credits']){
 if(process.argv.length>2&&!process.argv.slice(2).includes(id))continue;
 execFileSync('node_modules/.bin/remotion',['render','src/index.jsx',id,'out/'+id+'.mp4','--concurrency=3','--crf=15','--log=error',...args],{stdio:'inherit'});
}
