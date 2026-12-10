const {chromium}=require('playwright');
const fs=require('fs'),path=require('path');
(async()=>{
 const mode=process.argv[2]||'test';
 const b=await chromium.launch();
 const scale=mode==='full'?1.875:1;
 const p=await b.newPage({viewport:{width:576,height:1024},deviceScaleFactor:scale});
 p.on('pageerror',e=>console.log('ERR',e.message));
 await p.goto('file://'+path.join(__dirname,'index.html'));
 await p.evaluate(()=>document.fonts.ready);
 await p.waitForTimeout(400);
 if(mode==='test'){
  const ts=process.argv.slice(3).map(Number);
  for(const t of ts){await p.evaluate(t=>render(t),t);await p.screenshot({path:`t_${String(t).replace('.','_')}.png`});}
 }else{
  const VO=!!process.env.VO_DIR;const TL=JSON.parse(fs.readFileSync(path.join(VO?process.env.VO_DIR:__dirname,VO?'timeline2.json':'timeline.json')));if(VO)await p.evaluate(c=>{window.CAPS=c},JSON.parse(fs.readFileSync(path.join(process.env.VO_DIR,'caps2.json'),'utf8')));const fps=24,dur=TL.total,out=path.join(process.env.VO_DIR||__dirname,'frames');fs.mkdirSync(out,{recursive:true});
  const start=+(process.argv[3]||0),end=+(process.argv[4]||Math.ceil(fps*dur));const oldT=T=>{for(const m of TL.map){if(T>=m[0]&&T<m[0]+m[1])return m[2]+(T-m[0])*m[3]/m[1]}return T<TL.map[0][0]?0:TL.map[TL.map.length-1][2]+TL.map[TL.map.length-1][3]-0.01};
  for(let i=start;i<end;i++){await p.evaluate(([t,c])=>render(t,c),[oldT(i/fps),i/fps]);await p.screenshot({path:`${out}/f${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:93});}
 }
 await b.close();
})();
