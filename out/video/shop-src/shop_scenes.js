/* ===== «المحل الرقمي» scenes (dark theme) ===== */
const cup=(x,y,s=1)=>tr(`<path d="M-16 -14 h32 l-4 28 h-24 z" fill="${C.wh}" ${S(3.5)}/><path d="M16 -8 q14 2 10 12 q-3 6 -12 6" fill="none" ${S(3.5)}/><path d="M-6 -24 q-4 -6 0 -10 M6 -24 q-4 -6 0 -10" fill="none" ${S(2.5)}/>`,x,y,s);
const bell=(x,y,s=1,col)=>tr(`<path d="M-14 8 q2 -6 2 -16 q0 -10 12 -10 q12 0 12 10 q0 10 2 16 z" fill="${col||C.gold}" ${S(3)}/><circle cx="0" cy="12" r="4" fill="${C.br}"/>`,x,y,s);
const pin=(x,y,s=1)=>tr(`<path d="M0 0 q-16 -22 -16 -34 a16 16 0 1 1 32 0 q0 12 -16 34 z" fill="${C.red}" ${S(3)}/><circle cx="0" cy="-34" r="6" fill="#fff"/>`,x,y,s);
const avatar=(x,y,r,col)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${col}" ${S(2.5)}/><circle cx="${x}" cy="${y-r*.18}" r="${r*.34}" fill="${C.br}"/><path d="M${x-r*.62} ${y+r*.78} q${r*.62} ${-r*.78} ${r*1.24} 0" fill="${C.br}"/>`;
function pill(x,y,w,txt,fill,sc=1,fs=22,tc){return tr(R(-w/2,-24,w,48,24,fill||C.gold,3.5)+T(0,8,fs,txt,{fill:tc||'#fff'}),x,y,sc)}

function s1(s){
 let g=halo(288,570,225)+ground();
 g+=shop(330,790,1.6);
 g+=person(110,790,{s:1.3,mood:'happy',armL:[-30,-150],armR:[34,-70],bob:Math.sin(s*7)*1.5});
 [['مطعم',150,420,.6],['كوفي',300,360,1.1],['محل',440,430,1.6]].forEach(a=>{const p=back(seg(s,a[3],a[3]+.5));g+=op(pill(a[1],a[2],130,a[0],C.gold,p),clamp(p*1.5))});
 return g;
}
function s2(s){
 let g=halo(288,570,225)+ground();
 const px=118,py=300,pw=260,ph=470,iw=pw-16;
 let inner=R(0,0,iw,50,0,C.gold,0)+T(iw/2,33,21,'منيو كوفي الحي',{fill:'#fff'});
 [['قهوة تركية','2,000'],['كابتشينو','3,500'],['كيك شوكولاتة','4,000'],['عصير برتقال','2,500']].forEach((it,i)=>{
  const a=eo(seg(s,.4+i*.55,.9+i*.55));const y=64+i*74;
  inner+=op(R(14,y,iw-28,62,14,C.wh,3)+T(iw-30,y+27,20,it[0],{a:'end'})+T(iw-30,y+51,16,it[1]+' د.ع',{a:'end',fill:C.goldD})+R(26,y+14,34,34,10,C.tan,2.5)+cup(43,y+31,.7),a)});
 g+=tr(phone(px,py,pw,ph,inner),0,0,1);
 g+=person(60,790,{s:1.15,mood:'happy',armL:[-30,-120],armR:[34,-70],bob:Math.sin(s*7)*1.2});
 const k=back(seg(s,3.4,4.1));
 const card=R(-86,-110,172,196,18,C.wh,3.5)+qr(-56,-86,112)+T(0,70,22,'باركود محلك',{fill:C.goldD});
 g+=op(tr(card,470,420,k),clamp(k));
 return g;
}
function s3(s){
 if(s<3.6){
  let g=halo(288,575,225)+ground();
  const board=R(95,560,100,160,10,C.wh,3.5)+qr(112,576,66)+T(145,692,18,'امسح',{fill:C.goldD})+`<rect x="138" y="720" width="14" height="70" fill="${C.br}"/>`;
  const cx=lerp(540,390,eo(seg(s,0,1.2)));
  const cu=person(cx,790,{s:1.3,flip:true,mood:'smile',armL:[-44,-140],phoneL:true,armR:[34,-70],walk:s<1.2?s*8:0});
  let beam='';if(s>1.3){const p=(s*1.6)%1;beam=`<path d="M${cx-62} 640 L196 580 L196 700 Z" fill="${C.gold}" opacity=".35"/><line x1="112" y1="${580+p*110}" x2="178" y2="${580+p*110}" stroke="${C.red}" stroke-width="3.5"/>`}
  const lab=s>.8?pill(150,500,170,'صوّر الباركود',C.gold):'';
  return g+board+cu+beam+lab;
 }
 const k=s-3.6;let g=halo(288,570,215)+ground();
 const px=158,py=300,pw=260,ph=470,iw=pw-16;
 let inner=R(0,0,iw,50,0,C.gold,0)+T(iw/2,33,21,'منيو كوفي الحي',{fill:'#fff'});
 [['قهوة تركية','2,000'],['كابتشينو','3,500'],['كيك شوكولاتة','4,000'],['عصير برتقال','2,500']].forEach((it,i)=>{
  const a=eo(seg(k,.2+i*.3,.6+i*.3));const y=64+i*74;
  inner+=op(R(14,y,iw-28,62,14,C.wh,3)+T(iw-30,y+27,20,it[0],{a:'end'})+T(iw-30,y+51,16,it[1]+' د.ع',{a:'end',fill:C.goldD})+R(26,y+14,34,34,10,C.tan,2.5)+cup(43,y+31,.7),a)});
 g+=op(tr(phone(px,py,pw,ph,inner),0,0,1),eo(seg(k,0,.4)));
 const f=seg(k,1.6,2.2);
 g+=op(tr(R(-120,-28,240,56,28,C.gold,3.5)+T(0,10,26,'بدون تطبيق',{fill:'#fff'}),430,330,back(f)),clamp(f));
 return g;
}
function s4(s){
 let g=halo(288,570,225)+ground();
 const px=158,py=250,pw=260,ph=520,iw=pw-16;
 const n=Math.min(23,Math.floor(seg(s,.6,5.5)*23));
 let inner=R(0,0,iw,50,0,C.gold,0)+T(iw/2,33,21,'لوحة المحل',{fill:'#fff'});
 inner+=R(14,66,iw-28,120,16,C.wh,3)+T(iw/2,108,22,'زوّار اليوم',{fill:C.goldD})+T(iw/2,166,60,String(n));
 const t1=seg(s,2.2,2.8),t2=seg(s,4.0,4.6);
 const toast=(y,k,txt,sub)=>op(tr(R(-112,-34,224,68,18,C.gold,3)+bell(-84,0,.9,'#fff')+T(20,-4,19,txt,{fill:'#fff'})+T(20,20,15,sub,{fill:'#DCE7FF'}),iw/2,y,back(k)),clamp(k));
 inner+=toast(250,t1,'عميل جديد!','دخل صفحتك الآن');
 inner+=toast(332,t2,'عميل جديد!','فتح المنيو');
 g+=phone(px,py,pw,ph,inner);
 g+=person(70,790,{s:1.15,mood:s>2.3?'happy':'smile',armL:[-30,-120],armR:[34,-70],bob:Math.sin(s*7)*1.2});
 g+=person(508,790,{s:1.15,flip:true,mood:'smile',phoneL:true,armL:[-44,-130],armR:[34,-70],bob:Math.sin(s*7+1)*1.2});
 return g;
}
function s5(s){
 let g=halo(288,560,225)+ground();
 const cols=['#2F6BFF','#4F86FF','#6EA0FF','#3B5BCC'];
 const bx=60,by=250,bw=456,bh=300;
 let card=R(bx,by,bw,bh,24,C.wh,3.5)+T(bx+bw/2,by+46,26,'عملائي المحفوظين',{fill:C.goldD});
 for(let i=0;i<18;i++){const a=eo(seg(s,.3+i*.18,.7+i*.18));const x=bx+54+(i%6)*69,y=by+110+Math.floor(i/6)*68;card+=op(avatar(x,y,26,cols[i%4]),a)}
 g+=card;
 const n=Math.round(1240*seg(s,.5,5));
 g+=tr(R(-150,-50,300,100,28,C.gold,3.5)+T(0,-6,26,'عميل محفوظ',{fill:'#DCE7FF'})+T(0,40,46,String(n).replace(/\B(?=(\d{3})+(?!\d))/g,','),{fill:'#fff'}),288,640,1);
 g+=person(70,790,{s:1.1,mood:'happy',armL:[-30,-150],armR:[34,-70],bob:Math.sin(s*7)*1.2});
 return g;
}
function s6(s){
 let g=halo(288,570,225)+ground();
 if(s<3.4){
  const t=seg(s,.2,1.2);
  const msg=R(-200,-70,400,140,22,C.wh,3.5)+T(0,-28,22,'رسالة جديدة',{fill:C.goldD})+T(0,14,30,'مرنا نشرب قهوة اليوم!')+R(-60,32,120,32,16,C.gold,3)+T(0,56,18,'إرسال',{fill:'#fff'});
  g+=op(tr(msg,288,420,back(t)),clamp(t*2));
  [[110,640],[288,660],[466,640]].forEach((p,i)=>{
   const f=seg(s,1.3+i*.35,2.4+i*.35);
   g+=person(p[0],790,{s:.95,mood:'happy',phoneL:true,armL:[-44,-130],armR:[34,-70],bob:Math.sin(s*7+i)*1.2});
   if(f>0)g+=op(tr(R(-44,-30,88,60,10,C.gold,3)+cup(0,0,.9),lerp(288,p[0],f),lerp(420,p[1]-120,eo(f)),1),clamp(f*2));
  });
  return g;
 }
 const k=s-3.4;
 const px=158,py=190,pw=260,ph=560;
 let inner=R(0,0,pw-16,ph-16,0,'#0A1226',0)+T((pw-16)/2,120,64,'9:41',{fill:'#fff'});
 const n=back(seg(k,.3,1.0));
 inner+=op(tr(R(-120,-48,240,96,20,C.wh,3)+cup(-88,0,.9)+T(22,-8,19,'كوفي الحي',{fill:C.goldD})+T(22,24,16,'مرنا نشرب قهوة اليوم!'),(pw-16)/2,250,n),clamp(n));
 g+=phone(px,py,pw,ph,inner);
 const q=back(seg(k,1.5,2.2));
 g+=op(tr(pin(0,0,1.3),460,620,q)+pill(430,300,230,'قريب من المحل',C.gold,q,22),clamp(q));
 return g;
}
function s7(s){
 let g=halo(288,570,235)+ground();
 g+=shop(288,790,1.6);
 g+=person(100,790,{s:1.2,mood:'happy',armL:[-30,-150],armR:[34,-70],bob:Math.sin(s*7)*2});
 g+=person(480,790,{s:1.2,flip:true,cap:C.gold,mood:'happy',armL:[-30,-150],armR:[34,-70],bob:Math.sin(s*7+1)*2});
 const p=back(seg(s,.3,1));
 g+=op(tr(R(-190,-46,380,92,28,C.gold,3.5)+T(0,14,40,'محلّك الرقمي',{fill:'#fff'}),288,380,.7+.3*p),clamp(p));
 [['منيو',150,470,.9],['عملاء',288,470,1.2],['رسائل',426,470,1.5]].forEach(a=>{const q=back(seg(s,a[3],a[3]+.5));g+=op(pill(a[1],a[2],110,a[0],C.wh,q,20,C.br),clamp(q*1.5))});
 return g;
}
const SC=[{a:0,b:6,f:s1},{a:6,b:13,f:s2},{a:13,b:20,f:s3},{a:20,b:27,f:s4},{a:27,b:34,f:s5},{a:34,b:41,f:s6},{a:41,b:46,f:s7}];
const CAP=[
[0,3,"عندك مطعم أو كوفي أو محل؟",[1,3,5]],
[3,6,"هسه تكدر تسوّي منيو رقمي…",[3,4]],
[6,9.5,"منيو كامل بالصور والأسعار…",[1]],
[9.5,13,"وياه باركود جاهز للطباعة!",[1]],
[13,16.5,"الزبون يصوّر الباركود…",[2]],
[16.5,20,"ويطلع له المنيو والأسعار بثواني!",[2,3]],
[20,23.5,"وانت تجيك إشعار:",[2]],
[23.5,27,"«عميل دخل صفحتك»!",[0,1,2]],
[27,30.5,"وكل عميل ينحفظ عندك…",[2]],
[30.5,34,"وتعرف شكد عدد عملائك!",[3]],
[34,37.5,"وتدز لهم رسالة أو بطاقة عرض…",[2,4]],
[37.5,41,"ويوصله تنبيه: مرنا نشرب قهوة!",[2,3,4]],
[41,46,"محلّك الرقمي… بمكان واحد!",[0,1]]
];
