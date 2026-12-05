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
  const fps=24,dur=56,out=path.join(__dirname,'frames');fs.mkdirSync(out,{recursive:true});
  const start=+(process.argv[3]||0),end=+(process.argv[4]||fps*dur);
  for(let i=start;i<end;i++){await p.evaluate(t=>render(t),i/fps);await p.screenshot({path:`${out}/f${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:93});}
 }
 await b.close();
})();
