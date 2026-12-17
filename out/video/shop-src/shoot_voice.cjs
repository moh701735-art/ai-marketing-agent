const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const TAU=[0,2.3,3.55,7.05,9.1,11.65,15.3,17.1,18.9,20.9,23.2,26.3,29.4,33.0];
const O=[0,3,6,9.5,13,16.5,20,23.5,27,30.5,34,37.5,41,46];
function g(t){for(let i=0;i<13;i++){if(t<=TAU[i+1]){const f=(t-TAU[i])/(TAU[i+1]-TAU[i]);return O[i]+f*(O[i+1]-O[i]);}}return 45.99;}
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:576,height:1024},deviceScaleFactor:1.875});
p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto('file://'+path.join(__dirname,'shop.html'));await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(400);
// captions on voice timeline
const caps=await p.evaluate(()=>CAP.map(c=>[c[0],c[1],c[2],c[3]]));
const cs=TAU.map((x,i)=>i===0?0.6:x-0.05);
const NC=caps.map((c,i)=>[cs[i],(i<12?cs[i+1]:33.0)-0.05,c[2],c[3]]);
await p.evaluate(n=>{window.CAPS=n},NC);
const out=path.join(__dirname,'frames_v');fs.mkdirSync(out,{recursive:true});const fps=24,n=Math.round(fps*33);
for(let i=0;i<n;i++){const tau=i/fps;await p.evaluate(([t,tc])=>render(t,tc),[g(tau),tau]);await p.screenshot({path:`${out}/f${String(i).padStart(5,'0')}.jpg`,type:'jpeg',quality:92});}
await b.close();console.log('done',n);})();
