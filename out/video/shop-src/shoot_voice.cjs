const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const T=JSON.parse(fs.readFileSync(path.join(__dirname,'..','timing.json')));
const ST=T.starts,END=T.end;
const TAU=[0].concat(ST.slice(1).map(x=>x-0.1)).concat([END]);
const O=[0,3,6,9.5,13,16.5,20,23.5,27,30.5,34,37.5,41,46];
const DUR=JSON.parse(fs.readFileSync(path.join(__dirname,'..','durs.json')));
function g(t){for(let i=0;i<13;i++){if(t<=TAU[i+1]){const f=(t-TAU[i])/(TAU[i+1]-TAU[i]);return O[i]+f*(O[i+1]-O[i]);}}return 45.99;}
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:576,height:1024},deviceScaleFactor:1.875});
p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+path.join(__dirname,'shop.html'));await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(400);
const caps=await p.evaluate(()=>CAP.map(c=>[c[0],c[1],c[2],c[3]]));
const NC=caps.map((c,i)=>[i===0?0.3:ST[i]-0.1,(i<12?ST[i+1]-0.15:END),c[2],c[3],DUR[i]]);
await p.evaluate(n=>{window.CAPS=n},NC);
const out=path.join(__dirname,'frames_v');fs.rmSync(out,{recursive:true,force:true});fs.mkdirSync(out,{recursive:true});const fps=24,n=Math.round(fps*END);
for(let i=0;i<n;i++){const tau=i/fps;await p.evaluate(([t,tc])=>render(t,tc),[g(tau),tau]);await p.screenshot({path:`${out}/f${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:92});}
await b.close();console.log('done',n);})();
