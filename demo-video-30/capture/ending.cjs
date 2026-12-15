const {init,getPage,close,first,record,stop,overlay,cue,snap,point,move,click,scroll,txt,part,inp,search,sleep,map,use3d,generate,select}=require('./capture.cjs')
let page
async function main(){
await init();page=getPage();await overlay()
const expander=s=>page.locator('summary').filter({hasText:s}).first()
const net=expander('Network plan'),hood=expander('Under the hood')
const btn=s=>page.getByRole('button',{name:s}).first()
if(first(16)){
const replay=btn(/Replay intro/)
await scroll(replay,520);await record(16)
await move(560,473,550);await cue(.8);await click(replay,150,820);await page.evaluate(()=>document.querySelector('[data-testid="stMain"]').scrollTop=0)
await stop(8)
}
if(first(12)){
await record(12)
await cue(.5);await move(528,149)
await cue(4);await click(txt('Contracted network'),1500)
await cue(7);await scroll(net,90);await click(net,900,610)
await scroll(net,40);await snap('network')
await cue(11);await click(btn(/Play$/))
await cue(14);await move(370,465,1280)
await cue(18);await move(845,400,1640)
await cue(23);await snap('kruskal')
await cue(25);await move(1078,418,1450)
await cue(29);await move(518,324,1090)
await cue(31);const halt=btn(/Stop$/);if(await halt.isEnabled())await click(halt)
const slider=page.getByRole('slider').first()
await slider.waitFor();await point(slider);await slider.focus()
await page.keyboard.press('Home');for(let i=0;i<11;i++)await page.keyboard.press('ArrowRight')
await sleep(800);await snap('cycle')
await cue(38);await point(slider);await page.keyboard.press('End')
await cue(41);await move(1010,221,1120)
await stop(45)
}
if(first(13)||first(14)){
await scroll();await search()
if(first(14)){
await scroll(inp('Supplier'),150);await select('Depot','Valencia')
await click(txt('Project site'));await select('Destination','Surigao')
await generate()
}
await scroll(hood,170)
if(first(13)){await record(13);await cue(2)}
await click(hood,1180)
await scroll(hood,30)
if(first(13)){
await cue(6);await move(212,195)
await cue(9);await move(580,201)
await cue(12);await scroll(part('Last search'),200)
await snap('table')
await cue(15);await move(370,515,1150)
await cue(19);await move(700,515,1240)
await cue(23);await move(846,515,920)
await cue(28);await scroll(hood,32)
await cue(31);await move(308,302)
await stop(35)
}
if(first(14)){
const data=txt('Data files')
await record(14);await click(data,900)
await cue(3);await scroll(txt('data/edges.csv'),100)
await cue(7);await scroll(txt('data/config.json'),78)
await cue(11);await scroll(txt('data/trucks.csv'),60)
const plan=btn(/Download plan CSV/),contract=btn(/Download contracted/),rates=btn(/Download rate tables/)
page.on('download',d=>console.log('download',d.suggestedFilename()))
await cue(13);await scroll(plan,449)
await cue(15);await click(plan,280,560);await click(contract,280,580)
await scroll(rates,452)
await click(rates,400,720)
await cue(21);await click(btn(/^Clear route/),810)
await scroll();await stop(26)
}
}
if(first(15)){
await use3d();await generate()
await scroll();await sleep(2300)
await record(15);await cue(.4);await click(map('.replay'),440)
await move(1420,696,1070);await stop(13)
}
}
main().catch(async e=>{console.error(e);if(page)await snap('end-failure');process.exitCode=1}).finally(async()=>{await stop();await close()})
