const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:576,height:1024},deviceScaleFactor:1.875});
p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+path.join(__dirname,'shop.html'));await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(400);
const out=path.join(__dirname,'frames_shop');fs.mkdirSync(out,{recursive:true});const fps=24,n=Math.round(fps*46);
for(let i=0;i<n;i++){await p.evaluate(t=>render(t),i/fps);await p.screenshot({path:`${out}/f${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:92});}
await b.close();console.log('done',n);})();
