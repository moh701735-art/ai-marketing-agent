# -*- coding: utf-8 -*-
"""صفحات HTML عربية (RTL) بسيطة. كل نص متغيّر يمر عبر esc()."""
import html, re, urllib.parse
from . import objectives, errdiag, ui, dash_ui

esc = lambda v: html.escape(str(v if v is not None else ""), quote=True)
CSS = """
:root{--pink:#ff3d8b;--pink2:#ff7ab6;--blue:#1747c9;--navy:#050b2e;--ink:#eef2ff;--mut:#a9b6e8}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;color:var(--ink);font-family:system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;line-height:1.6;
background:linear-gradient(125deg,#050b2e,#0b1f6b 35%,#1747c9 65%,#4a2bd0 85%,#8a2be2);background-size:260% 260%;background-attachment:fixed;animation:drift 32s ease-in-out infinite}
.bg{position:fixed;inset:0;overflow:hidden;pointer-events:none;z-index:0}
.bg span{position:absolute;border-radius:50%;filter:blur(80px);opacity:.45;animation:float 26s ease-in-out infinite}
.bg span:nth-child(1){width:380px;height:380px;background:var(--pink);top:-90px;right:-80px}
.bg span:nth-child(2){width:460px;height:460px;background:#2b6bff;bottom:-140px;left:-120px;animation-duration:32s;animation-delay:-8s}
.bg span:nth-child(3){width:280px;height:280px;background:#c026d3;top:42%;left:38%;opacity:.28;animation-duration:38s;animation-delay:-15s}
.w{position:relative;z-index:1;max-width:980px;margin:0 auto;padding:18px 16px 40px}
.c{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);border-radius:18px;padding:20px;margin:16px 0;backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);box-shadow:0 18px 50px -20px #000a;animation:rise .9s cubic-bezier(.2,.7,.2,1) both}
h1{font-size:1.45rem;margin:.2rem 0 .8rem}h2{font-size:1.1rem;margin:0 0 .6rem}
label{display:block;margin:.8rem 0 .3rem;font-weight:600}
input[type=text],input[type=password],input[type=email],input[type=tel],input[type=search],input:not([type]){width:100%;padding:12px 14px;border:1px solid rgba(255,255,255,.28);border-radius:12px;font-size:1rem;color:#fff;background:rgba(5,11,46,.45);outline:0;transition:border-color .5s,box-shadow .5s}
input:focus{border-color:var(--pink);box-shadow:0 0 0 4px #ff3d8b33}
button,a.b{display:inline-block;background:linear-gradient(90deg,var(--pink),#c026d3 70%,#7c3aed);background-size:180% 100%;color:#fff;border:0;border-radius:12px;padding:12px 22px;font-size:1rem;margin-top:14px;cursor:pointer;text-decoration:none;font-weight:600;box-shadow:0 10px 28px -10px #ff3d8bcc;transition:transform .6s cubic-bezier(.2,.7,.2,1),box-shadow .6s,background-position 1s}
button:hover,a.b:hover{transform:translateY(-2px);background-position:100% 0;box-shadow:0 16px 34px -10px #ff3d8bf0}
button.g{background:rgba(255,255,255,.12);box-shadow:none;border:1px solid rgba(255,255,255,.24)}
button.full{display:block;width:100%;min-height:50px}.or{display:flex;align-items:center;gap:10px;color:var(--mut);font-size:.9rem;margin:16px 0 2px}.or:before,.or:after{content:"";flex:1;height:1px;background:rgba(255,255,255,.18)}
a.b.alt{display:flex;width:100%;min-height:50px;margin-top:12px;background:transparent;border:1.5px solid #16A879;box-shadow:none;color:#fff}a.b.alt:hover{background:rgba(22,168,121,.14);box-shadow:none}.lgnote{text-align:center;margin:.6rem 0 0}
a{color:var(--pink2)}
table{width:100%;border-collapse:collapse;font-size:.92rem}th,td{padding:9px 8px;border-bottom:1px solid rgba(255,255,255,.12);text-align:right}
.e{background:#ff3d8b26;border:1px solid #ff3d8b66;color:#ffd3e6;padding:11px 13px;border-radius:12px}
.o{background:#22c55e22;border:1px solid #22c55e66;color:#c6f6d5;padding:11px 13px;border-radius:12px}
.m{color:var(--mut);font-size:.88rem}
.t{display:inline-block;padding:3px 12px;border-radius:99px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.2);font-size:.82rem}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.top .who{display:flex;align-items:center;gap:12px}.who>svg{width:46px;height:46px;flex:none}
.av{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;font-weight:700;font-size:1.2rem;background:linear-gradient(135deg,var(--pink),#7c3aed);box-shadow:0 8px 22px -8px var(--pink)}
.hero{padding:6px 2px 2px;animation:rise 1s cubic-bezier(.2,.7,.2,1) both}
.hero h1{font-size:1.7rem;margin:.1rem 0}
.hero h1 span{background:linear-gradient(90deg,var(--pink2),#fff 55%,#9fc0ff);-webkit-background-clip:text;background-clip:text;color:transparent}
.r{position:absolute;opacity:0;pointer-events:none}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(124px,1fr));gap:12px;margin:18px 0}
.tile{position:relative;display:flex;flex-direction:column;align-items:center;gap:8px;padding:20px 10px 16px;margin:0;border-radius:20px;cursor:pointer;text-align:center;font-weight:600;
background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
transition:transform .7s cubic-bezier(.2,.7,.2,1),box-shadow .7s,background .7s,border-color .7s;animation:rise .9s cubic-bezier(.2,.7,.2,1) both;animation-delay:calc(var(--i)*110ms)}
.tile:hover{transform:translateY(-6px);box-shadow:0 22px 40px -18px #ff3d8b99;border-color:#ff7ab688}
.tile svg{width:50px;height:50px;filter:drop-shadow(0 6px 14px #0007);transition:transform .8s cubic-bezier(.2,.7,.2,1)}
.tile:hover svg{transform:scale(1.1) rotate(-4deg)}
.tile b{font-size:1.9rem;line-height:1;font-weight:700}
.tile small{color:var(--mut);font-weight:500}
#t-all:checked~.tiles [for=t-all],#t-ig:checked~.tiles [for=t-ig],#t-meta:checked~.tiles [for=t-meta],#t-tt:checked~.tiles [for=t-tt],#t-sn:checked~.tiles [for=t-sn],#t-camp:checked~.tiles [for=t-camp]{
background:linear-gradient(160deg,#ff3d8b40,#1747c966);border-color:#ff7ab6;box-shadow:0 0 0 1px #ff7ab6aa,0 20px 44px -16px #ff3d8bcc;animation:rise .9s cubic-bezier(.2,.7,.2,1) both,glow 6s ease-in-out infinite;animation-delay:calc(var(--i)*110ms),0s}
#t-all:focus-visible~.tiles [for=t-all],#t-ig:focus-visible~.tiles [for=t-ig],#t-meta:focus-visible~.tiles [for=t-meta],#t-tt:focus-visible~.tiles [for=t-tt],#t-sn:focus-visible~.tiles [for=t-sn],#t-camp:focus-visible~.tiles [for=t-camp]{outline:3px solid #fff}
.panel{display:none}
#t-all:checked~.panels .p-all,#t-ig:checked~.panels .p-ig,#t-meta:checked~.panels .p-meta,#t-tt:checked~.panels .p-tt,#t-sn:checked~.panels .p-sn,#t-camp:checked~.panels .p-camp{display:block;animation:swap .9s cubic-bezier(.2,.7,.2,1) both}
.pickhint{display:block;text-align:center;color:var(--mut);padding:10px 0}
input.r:checked~.panels .pickhint{display:none}
.soon{display:flex;gap:10px;align-items:center;margin:12px 0 4px;padding:12px 14px;border-radius:14px;background:#ffffff12;border:1px dashed #ffffff44;color:var(--mut)}
.row{display:flex;align-items:center;gap:14px;padding:13px 14px;margin:9px 0;border-radius:16px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);
transition:transform .6s cubic-bezier(.2,.7,.2,1),background .6s,border-color .6s;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;animation-delay:calc(var(--i)*55ms)}
.row:hover{transform:translateX(-5px);background:rgba(255,255,255,.12);border-color:#ff7ab655}
.row svg{width:34px;height:34px;flex:none}
.nm{flex:1;min-width:0}.nm b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.nm small{color:var(--mut);direction:ltr;display:block;unicode-bidi:plaintext;text-align:right}
.chip{padding:3px 11px;border-radius:99px;font-size:.78rem;font-weight:600;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);white-space:nowrap}
.chip.ok{background:#22c55e26;border-color:#22c55e77;color:#bbf7d0}.chip.off{background:#ff3d8b26;border-color:#ff3d8b77;color:#ffc2dc}
a.row{color:inherit;text-decoration:none}.go{color:var(--pink2);font-weight:700;font-size:.85rem;white-space:nowrap}
.fld{margin:.2rem 0}.cap{font-size:.84rem;color:var(--mut);margin:.1rem 0 .3rem}
select,textarea{width:100%;padding:12px 14px;border:1px solid rgba(255,255,255,.28);border-radius:12px;font-size:1rem;color:#fff;background:rgba(5,11,46,.45);outline:0;font-family:inherit}
select option{color:#111}textarea:focus,select:focus{border-color:var(--pink);box-shadow:0 0 0 4px #ff3d8b33}
.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.seg{display:flex;gap:8px;flex-wrap:wrap;margin:.2rem 0}.seg input{position:absolute;opacity:0;pointer-events:none}
.seg label{margin:0;padding:10px 16px;border-radius:12px;border:1px solid rgba(255,255,255,.25);background:rgba(255,255,255,.07);cursor:pointer;font-weight:600;transition:all .5s}
.seg input:checked+label{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
.seg input:focus-visible+label{outline:3px solid #fff}
.only{display:none}
.cl{display:none}#cs-on:checked~.cl-on,#cs-off:checked~.cl-off{display:block}
#cs-on:checked~.seg label[for=cs-on],#cs-off:checked~.seg label[for=cs-off]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#cs-on:focus-visible~.seg label[for=cs-on],#cs-off:focus-visible~.seg label[for=cs-off]{outline:3px solid #fff}
#o-traffic:checked~.f-nw,#o-awareness:checked~.f-nw,#o-engagement:checked~.f-nw{display:block}
#o-whatsapp:checked~.f-wa,#o-whatsapp:checked~.f-sm,#o-traffic:checked~.f-url,#o-sales:checked~.f-pg,#o-leads:checked~.f-pg,#o-web:checked~.f-url,#o-web:checked~.f-web{display:block}
form:not(:has(#k-IQ:checked)) .f-prov{display:none!important}
.vsb{display:none}#vs-code:checked~.f-vcode,#vs-link:checked~.f-vlink{display:block}
#vs-code:checked~.vss label[for=vs-code],#vs-link:checked~.vss label[for=vs-link]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-whatsapp:checked~.seg label[for=o-whatsapp],#o-traffic:checked~.seg label[for=o-traffic],#o-leads:checked~.seg label[for=o-leads],#o-sales:checked~.seg label[for=o-sales],#o-views:checked~.seg label[for=o-views]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-video:checked~.seg label[for=o-video]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-video:focus-visible~.seg label[for=o-video]{outline:3px solid #fff}
#b-no:checked~.bz,#b-yes:checked~.pz{display:none}
#b-no:checked~.seg label[for=b-no],#b-yes:checked~.seg label[for=b-yes]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#b-no:focus-visible~.seg label[for=b-no],#b-yes:focus-visible~.seg label[for=b-yes]{outline:3px solid #fff}
.stp h2{display:flex;align-items:center;gap:10px}.stp .n{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:50%;background:linear-gradient(90deg,#ff3d8b,#7c3aed);color:#fff;font-weight:800;flex:none}
.cprow{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:.4rem 0}.cprow button{margin:0;padding:6px 12px;font-size:.85rem}
.prog{list-style:none;padding:0;margin:.4rem 0}.prog li{padding:6px 0}.prog li.ok{color:#9ff5c0}.prog li.bad{color:#ffb4b4}
.scr{max-height:230px;overflow:auto;padding:6px;border:1px solid rgba(255,255,255,.18);border-radius:12px;margin:6px 0}
#o-whatsapp:focus-visible~.seg label[for=o-whatsapp],#o-traffic:focus-visible~.seg label[for=o-traffic],#o-leads:focus-visible~.seg label[for=o-leads],#o-sales:focus-visible~.seg label[for=o-sales],#o-views:focus-visible~.seg label[for=o-views]{outline:3px solid #fff}
.card dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:6px 16px}.card dt{color:var(--mut)}.card dd{margin:0;font-weight:600;overflow-wrap:anywhere}
.warn{background:#ff3d8b1f;border:1px solid #ff3d8b66;color:#ffd3e6;padding:12px 14px;border-radius:12px;margin:12px 0}
.btns{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.diag{margin:12px 0;border-inline-start:4px solid var(--err,#e0457b)}.diag h2{margin:0 0 8px;font-size:1.1rem}.diag p{margin:6px 0}details{margin:10px 0}summary{cursor:pointer;opacity:.8}
.fab{position:fixed;left:18px;bottom:22px;z-index:50;width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(135deg,var(--pink),#7c3aed);box-shadow:0 16px 36px -8px var(--pink);text-decoration:none;color:#fff;animation:pulse 5s ease-in-out infinite;transition:transform .6s cubic-bezier(.2,.7,.2,1)}
.about{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:10px}.about div{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:12px}.about b{display:block;margin-bottom:4px}.about span{font-size:.85rem;color:var(--mut)}
.st{color:#ffc933;letter-spacing:2px;white-space:nowrap}.avg{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin:6px 0 12px}.avg b{font-size:2.2rem}
.rvs{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.rv{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:12px;overflow-wrap:anywhere}.rv p{margin:6px 0}
@supports (padding:max(0px)){body{padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}}
.pwa-bar{position:fixed;inset-inline:12px;bottom:calc(12px + env(safe-area-inset-bottom,0px));z-index:60;display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:14px;background:rgba(17,27,69,.96);border:1px solid rgba(255,255,255,.2);box-shadow:0 12px 32px rgba(0,0,0,.45);font-size:.92rem}
.pwa-bar span{flex:1}.pwa-bar button{margin:0;padding:8px 16px}.pwa-bar .pwa-x{background:transparent;box-shadow:none;border:0;padding:6px 8px;opacity:.7}
.vl{display:flex;flex-direction:column;gap:6px;margin:6px 0}.vl button.vi{margin:0;text-align:start;font-weight:500;padding:10px 14px}.vl button.vi.on{outline:2px solid var(--pink)}
.srch{display:flex;gap:8px}.srch input{flex:1}.srch button{margin:0;padding:10px 18px}.chips{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.chips label.ck{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:99px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);cursor:pointer;font-size:.88rem;margin:0}.chips label.ck input{margin:0}.chips .chip{cursor:pointer;user-select:none}.chips.sel .chip{background:#ff3d8b33;border-color:var(--pink2)}.chips:not(.sel) .chip:hover{background:#22c55e33;border-color:#22c55e99}
.fab .dot{position:absolute;top:-4px;right:-4px;min-width:22px;height:22px;padding:0 5px;border-radius:11px;background:#ff2d2d;color:#fff;font-size:.74rem;display:grid;place-items:center;border:2px solid #0b0b1a;animation:pulse 2s ease-in-out infinite}
.bub.a.al{border-color:#ff7ab6;background:rgba(255,61,139,.26)}.bub.a.rp{border-color:#7c3aedaa;background:rgba(124,58,237,.22)}
.fab:hover{transform:scale(1.08) rotate(-4deg)}.fab svg{width:34px;height:34px}.fab small{position:absolute;bottom:-19px;font-size:.7rem;white-space:nowrap;font-weight:700;text-shadow:0 1px 6px #000}
.chat{display:none;position:fixed;left:18px;bottom:96px;z-index:60;width:min(400px,calc(100vw - 36px));height:min(580px,calc(100vh - 130px));flex-direction:column;padding:0;overflow:hidden}
.chat:target{display:flex;animation:swap .7s cubic-bezier(.2,.7,.2,1) both}
.chat .hd{display:flex;align-items:center;justify-content:space-between;padding:12px 16px;border-bottom:1px solid rgba(255,255,255,.14);background:linear-gradient(90deg,#ff3d8b33,#7c3aed33)}
.chat .hd a{color:#fff;text-decoration:none;font-size:1.3rem;line-height:1}
.msgs{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column-reverse;gap:10px}
.bub{max-width:88%;padding:10px 13px;border-radius:16px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.93rem;animation:rise .6s cubic-bezier(.2,.7,.2,1) both}
.bub.u{align-self:flex-start;background:linear-gradient(135deg,#ff3d8b99,#7c3aed99);border:1px solid #ff7ab655}
.bub.a{align-self:flex-end;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16)}
.bub dl{margin:8px 0;display:grid;grid-template-columns:auto 1fr;gap:3px 10px;font-size:.84rem}.bub dt{color:var(--mut)}.bub dd{margin:0;font-weight:600}
.bub button{margin-top:8px;padding:9px 16px}
.bub.rcb{max-width:94%;padding:0;background:none;border:0}.rc{border-radius:16px;overflow:hidden;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.18);border-inline-start:6px solid #7c8bd6;min-width:240px}
.rc.v-strong{border-inline-start-color:#2fd37d}.rc.v-ok{border-inline-start-color:#f4c542}.rc.v-weak{border-inline-start-color:#ff4d6d}.rc.v-learning{border-inline-start-color:#5aa9ff}
.rc .rhl{margin:0;padding:10px 12px 2px;font-size:.92rem;line-height:1.6}.rc .rh{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;padding:10px 12px 4px}.rc .rh b{font-size:1rem;flex:1 1 100%}.rc .pl,.rc .vd{font-size:.74rem;padding:2px 9px;border-radius:99px;background:rgba(255,255,255,.14)}
.rc.v-strong .vd{background:#1f8f5a}.rc.v-ok .vd{background:#8a6d12}.rc.v-weak .vd{background:#b3203d}.rc.v-learning .vd{background:#2a5fa8}
.rc .rg{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px;margin:0;padding:6px 12px 10px}.rc .rg div{background:rgba(0,0,0,.18);border-radius:10px;padding:6px 8px}.rc .rg dt{font-size:.7rem;color:var(--mut)}.rc .rg dd{margin:2px 0 0;font-weight:700;font-size:.82rem;overflow-wrap:anywhere}
.rc .ra{padding:8px 12px;background:rgba(0,0,0,.22);font-size:.85rem}
.dots{display:inline-flex;gap:4px}.dots i{width:7px;height:7px;border-radius:50%;background:var(--pink2);animation:blink 1.2s infinite}.dots i:nth-child(2){animation-delay:.2s}.dots i:nth-child(3){animation-delay:.4s}
.chat form.send{display:flex;gap:8px;padding:10px;border-top:1px solid rgba(255,255,255,.14);align-items:flex-end}
.chat form.send textarea{flex:1;min-height:44px;max-height:120px;resize:none}.chat form.send button{margin:0;padding:11px 16px}
@keyframes pulse{0%,100%{box-shadow:0 16px 36px -8px var(--pink)}50%{box-shadow:0 16px 46px -4px #4f7dff}}
@keyframes blink{0%,80%,100%{opacity:.25}40%{opacity:1}}
.empty{padding:26px;text-align:center;color:var(--mut)}
.foot{color:var(--mut);font-size:.82rem;text-align:center;margin-top:26px}
@keyframes drift{0%,100%{background-position:0% 40%}50%{background-position:100% 60%}}
@keyframes float{0%,100%{transform:translate(0,0) scale(1)}33%{transform:translate(-50px,40px) scale(1.12)}66%{transform:translate(40px,-30px) scale(.94)}}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
.support{position:fixed;top:10px;left:10px;z-index:70;display:flex;align-items:center;gap:8px;padding:6px 12px 6px 8px;border-radius:999px;background:#0b1a3acc;border:1px solid #25D36688;color:#fff;text-decoration:none;font-weight:600;font-size:.9rem;backdrop-filter:blur(8px);box-shadow:0 8px 24px -10px #25D366aa;transition:transform .5s cubic-bezier(.2,.7,.2,1)}
.support:hover{transform:translateY(-2px) scale(1.04)}.support svg{width:30px;height:30px}
.w{padding-top:56px}
.burger{position:fixed;top:10px;right:10px;z-index:70;width:46px;height:46px;border-radius:14px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;background:#0b1a3acc;border:1px solid rgba(255,255,255,.28);backdrop-filter:blur(8px);text-decoration:none;box-shadow:0 8px 24px -10px #000a;transition:transform .5s cubic-bezier(.2,.7,.2,1)}
.nb{display:inline-block;min-width:18px;padding:1px 6px;margin-inline-start:4px;border-radius:99px;background:#e11d48;color:#fff;font:700 11px/16px system-ui,sans-serif;text-align:center}.burger .nb{position:absolute;top:-6px;left:-6px;margin:0;box-shadow:0 0 0 2px #0b1220}.burger:hover{transform:scale(1.06)}.burger i{display:block;width:20px;height:2px;border-radius:2px;background:#fff}.burger i:nth-child(2){width:14px;align-self:flex-end;margin-right:13px}
.menu{display:none;position:fixed;inset:0;z-index:90}.menu:target{display:block}
.menu .back{position:absolute;inset:0;background:#02061ccc;backdrop-filter:blur(4px)}
.menu .sheet{position:absolute;top:0;right:0;bottom:0;width:min(400px,100vw);overflow:auto;padding:16px 16px 40px;background:linear-gradient(160deg,#0b1f6bf2,#241a6bf5);border-left:1px solid rgba(255,255,255,.2);animation:swap .5s cubic-bezier(.2,.7,.2,1) both}
.menu .hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}.menu .hd a{color:#fff;font-size:1.6rem;text-decoration:none;line-height:1}
.menu h3{margin:18px 0 8px;font-size:1rem;color:var(--pink2)}.menu .kv{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;font-size:.92rem}.menu .kv dt{color:var(--mut)}.menu .kv dd{margin:0;overflow-wrap:anywhere}
.menu .mrow{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:9px 11px;margin:6px 0;border-radius:12px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12)}.menu .pl{display:flex;align-items:center;gap:10px}.menu .pl svg{width:26px;height:26px;flex:none}.menu .mrow small{display:block;color:var(--mut);direction:ltr;text-align:right}.menu .bv{font-weight:700;white-space:normal;max-width:62%;text-align:left;font-size:.9rem}
.menu .topup{display:flex;flex-direction:column;align-items:center;gap:4px;margin:10px 0;padding:12px;border-radius:14px;border:1px dashed rgba(255,255,255,.35);background:rgba(255,255,255,.06);color:inherit;text-decoration:none;text-align:center}.menu .topup:hover{background:rgba(255,255,255,.12)}
.soon-tag{display:inline-block;font-size:.78rem;color:#ffe9a8;background:#ffc93322;border:1px solid #ffc93366;border-radius:99px;padding:2px 10px}.dis{opacity:.5;cursor:not-allowed}.menu .topup .soon-tag{font-size:.78rem;color:#ffe9a8;background:#ffc93322;border:1px solid #ffc93366;border-radius:99px;padding:2px 10px}
.menu a.wa{display:flex;align-items:center;justify-content:center;gap:10px;margin:8px 0;padding:13px;border-radius:14px;background:#25D366;color:#042;font-weight:700;text-decoration:none}.menu a.wa svg{width:26px;height:26px}.menu a.tel{display:block;text-align:center;margin:4px 0;font-weight:700;direction:ltr}
.b.fb{background:linear-gradient(90deg,#1877F2,#0b5bd3);color:#fff}.b.snap{background:#FFFC00;color:#111;box-shadow:0 10px 26px -10px #FFFC00aa}
.hp{position:absolute;opacity:0;pointer-events:none;width:1px;height:1px;overflow:hidden}
.trial{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin:14px 0}
.trial b{color:#ffd86b}
@keyframes swap{from{opacity:0;transform:translateY(12px) scale(.985)}to{opacity:1;transform:none}}
@keyframes glow{0%,100%{box-shadow:0 0 0 1px #ff7ab6aa,0 20px 44px -16px #ff3d8bcc}50%{box-shadow:0 0 0 1px #ff7ab6,0 24px 56px -12px #4f7dff}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
@media(max-width:560px){.two{grid-template-columns:1fr}.hero h1{font-size:1.4rem}.row{flex-wrap:wrap}.nm{flex:1 1 calc(100% - 60px)}.row .chip:first-of-type{margin-right:48px}.tile b{font-size:1.6rem}}

.ast{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin:14px 0}.ast div{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);border-radius:14px;padding:12px 8px;text-align:center}.ast b{display:block;font-size:1.6rem}.ast span{font-size:.8rem;color:var(--mut)}
.fold{margin:10px 0}.fold>summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:10px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);border-radius:14px;padding:15px 18px;font-weight:700;font-size:1.05rem}.fold>summary::-webkit-details-marker{display:none}.fold>summary::after{content:"▾";color:var(--pink2)}.fold[open]>summary::after{content:"▴"}.fold>summary em{font-style:normal;background:var(--pink);border-radius:20px;padding:1px 11px;font-size:.85rem;margin-inline-start:auto}.fold>.fb{padding-top:4px}.fold .fold>summary{background:rgba(255,255,255,.05);font-size:.95rem}
.ocs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.ocs .oc{display:flex;flex-direction:column;align-items:flex-start;gap:3px;padding:14px;border-radius:16px;min-height:96px}
.oc .oi{font-size:1.6rem;line-height:1}.oc b{font-size:1rem}.oc small{font-weight:400;color:var(--mut);font-size:.8rem}
.oc.off{opacity:.5;cursor:not-allowed;border-style:dashed;background:rgba(255,255,255,.03)}.oc .why{font-size:.74rem;color:#ffc2dc}
.m[class*=only-]{display:none}
#o-whatsapp:checked~.only-whatsapp{display:block}
#o-traffic:checked~.only-traffic{display:block}
#o-leads:checked~.only-leads{display:block}
#o-sales:checked~.only-sales{display:block}
#o-views:checked~.only-views{display:block}
#o-awareness:checked~.only-awareness{display:block}
#o-engagement:checked~.only-engagement{display:block}
#o-video:checked~.only-video{display:block}
.oc .wn{font-size:.72rem;background:#ffc93333;border:1px solid #ffc93388;color:#ffe9a8;border-radius:99px;padding:1px 8px;font-weight:600}
#o-whatsapp:checked~.seg label[for=o-whatsapp]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-whatsapp:focus-visible~.seg label[for=o-whatsapp]{outline:3px solid #fff}
#o-traffic:checked~.seg label[for=o-traffic]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-traffic:focus-visible~.seg label[for=o-traffic]{outline:3px solid #fff}
#o-leads:checked~.seg label[for=o-leads]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-leads:focus-visible~.seg label[for=o-leads]{outline:3px solid #fff}
#o-sales:checked~.seg label[for=o-sales]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-sales:focus-visible~.seg label[for=o-sales]{outline:3px solid #fff}
#o-views:checked~.seg label[for=o-views]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-views:focus-visible~.seg label[for=o-views]{outline:3px solid #fff}
#o-web:checked~.seg label[for=o-web]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-web:focus-visible~.seg label[for=o-web]{outline:3px solid #fff}
#o-awareness:checked~.seg label[for=o-awareness]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-awareness:focus-visible~.seg label[for=o-awareness]{outline:3px solid #fff}
#o-engagement:checked~.seg label[for=o-engagement]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-engagement:focus-visible~.seg label[for=o-engagement]{outline:3px solid #fff}
#o-video:checked~.seg label[for=o-video]{background:linear-gradient(90deg,#ff3d8b66,#7c3aed66);border-color:var(--pink2);box-shadow:0 8px 22px -10px var(--pink)}
#o-video:focus-visible~.seg label[for=o-video]{outline:3px solid #fff}
"""


SUPPORT_WA = "9647738222489"      # دعم واتساب (07738222489)
SUPPORT_ICON = ("<svg viewBox=\"0 0 32 32\" role=\"img\" aria-label=\"WhatsApp\"><circle cx=\"16\" cy=\"16\" r=\"16\" fill=\"#25D366\"/><path fill=\"#fff\" d=\"M16.04 6.4a9.57 9.57 0 0 0-8.2 14.5L6.4 25.6l4.83-1.4a9.57 9.57 0 1 0 4.8-17.8zm0 17.5c-1.5 0-2.97-.4-4.25-1.17l-.3-.18-2.87.83.85-2.8-.2-.3a7.96 7.96 0 1 1 6.77 3.62zm4.37-5.95c-.24-.12-1.4-.7-1.62-.78-.22-.08-.38-.12-.54.12s-.62.78-.76.94c-.14.16-.28.18-.52.06-.24-.12-1-.37-1.9-1.17-.7-.63-1.18-1.4-1.32-1.64-.14-.24-.02-.37.1-.49.1-.1.24-.28.36-.42.12-.14.16-.24.24-.4.08-.16.04-.3-.02-.42-.06-.12-.54-1.3-.74-1.78-.2-.46-.4-.4-.54-.4h-.46c-.16 0-.42.06-.64.3-.22.24-.84.82-.84 2s.86 2.32.98 2.48c.12.16 1.7 2.6 4.12 3.64.58.25 1.03.4 1.38.5.58.18 1.1.16 1.52.1.46-.07 1.4-.57 1.6-1.12.2-.55.2-1.02.14-1.12-.06-.1-.22-.16-.46-.28z\"/></svg>")
SUPPORT = ("<a class=\"support\" href=\"https://wa.me/%s?text=%%D8%%A3%%D8%%AD%%D8%%AA%%D8%%A7%%D8%%AC%%20%%D8%%AF%%D8%%B9%%D9%%85\" target=\"_blank\" rel=\"noopener noreferrer\" aria-label=\"الدعم عبر واتساب\">%s<span>الدعم</span></a>" % (SUPPORT_WA, SUPPORT_ICON))


OBJ_ENABLED = frozenset()          # أهداف مخفية فُعّلت من الإدارة (web.env OBJ_ENABLED)؛ يضبطها app.make_handler
_SNAP_RID = {"trf": "traffic", "vid": "video"}      # صفحة سناب: id الراديو بأسماء قديمة (قواعد CSS الموجودة)


def obj_cards(platform, sel):
    """بطاقات اختيار الهدف من الكتالوج الموحد: المتاح يُختار، غير المتاح يظهر معطّلاً مع السبب، المخفي ما يظهر. يرجّع (radios, seg)."""
    cards = objectives.available(platform, OBJ_ENABLED, include_unsupported=False)      # للعميل: المتاح فقط (أسباب غير المتاح بصفحة المالك/ردود الموظف الذكي)
    rid = lambda k: _SNAP_RID.get(k, k) if platform == "snapchat" else k
    ok = [c for c in cards if c["status"] in (objectives.READY, objectives.LIMITED)]
    if ok and sel not in [c["key"] for c in ok]: sel = ok[0]["key"]
    radios = "".join("<input class=\"r\" type=\"radio\" name=\"objective\" id=\"o-%s\" value=\"%s\"%s>" % (rid(c["key"]), esc(c["key"]), " checked" if c["key"] == sel else "") for c in ok)
    items = []
    for c in cards:
        body = "<span class=\"oi\">%s</span><b>%s</b><small>%s</small>" % (esc(c["icon"]), esc(c["ar"]), esc(c["desc"]))
        if c["status"] in (objectives.READY, objectives.LIMITED):
            items.append("<label class=\"oc\" for=\"o-%s\">%s</label>" % (rid(c["key"]), body))
        else:
            items.append("<div class=\"oc off\" aria-disabled=\"true\" title=\"%s\">%s<small class=\"why\">غير متاح: %s</small></div>" % (esc(c["reason"]), body, esc(c["reason"])))
    return radios, "<div class=\"seg ocs\">" + "".join(items) + "</div>"      # بدون تحذيرات للعميل (المالك: تخوّف العملاء)؛ حالة «limited» تبقى بالكتالوج وصفحة /admin


def launch_off_note():
    """سبب عدم ظهور نموذج الرفع (يضبطه app.py: CTX.launch_why = preparing|off). ما في «تواصل مع الإدارة»: الحساب يتجهّز تلقائياً بعد الربط."""
    if getattr(CTX, "launch_why", "") == "preparing":
        return "<div class=\"warn\">⏳ جاري تجهيز حسابك للرفع تلقائياً (يأخذ دقائق بعد ربط حسابك الإعلاني). حدّث الصفحة بعد شوي. إذا ما اربطت حساب إعلاني بعد، ارجع للوحة واربطه.</div><p class=\"m\"><a href=\"\">تحديث الصفحة</a> · <a href=\"/\">‹ رجوع للوحة</a></p>"
    return "<p class=\"m\">الرفع من الموقع متوقف لحسابك حالياً.</p>"


def sub_rows(w):
    """v166: صفوف «حسابي» للاشتراك: مشترك ← «الباقة: <اسمها> · ينتهي YYYY-MM-DD»؛ غير مشترك/منتهي ← «الاشتراك: …». sub مجهول (فشل القراءة) = الباقة فقط لو معروفة، بلا تخمين."""
    import datetime
    sub = w.get("sub") if isinstance(w.get("sub"), dict) else None; p = w.get("plan") if isinstance(w.get("plan"), dict) else {}
    nm = PLAN_AR.get(p.get("tier"))
    if sub is None: return [("الباقة", nm)] if nm else []
    def _d(v):
        try:
            d = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
        except Exception: return None
    ends = _d(sub.get("sub_ends_at")); now = datetime.datetime.now(datetime.timezone.utc)
    if not sub.get("free") and ends is not None:
        day = ends.strftime("%Y-%m-%d")
        if ends > now: return [("الباقة", "%s · ينتهي %s" % (nm or "كاملة", day))]
        return [("الاشتراك", "انتهى اشتراكك بتاريخ %s" % day)]
    if sub.get("free") or sub.get("trial_ends_at"): return [("الاشتراك", "أنت غير مشترك حالياً في الموقع")]
    return [("الباقة", "%s · مشترك" % (nm or "كاملة"))]


def plan_of():
    """باقة المستخدم الحالي من سياق الطلب ({} = بدون باقة/غير معروفة ← بدون قفل بالواجهة؛ الحدود الحقيقية بالقاعدة)."""
    w = getattr(CTX, "who", None); p = (w or {}).get("plan") if isinstance(w, dict) else None
    return p if isinstance(p, dict) else {}


PLAN_AR = {"p1": "🟡 Starter", "p2": "🔵 Power", "p3": "🟣 Titan"}      # أسماء الباقات (الأرقام الداخلية p1/p2/p3 و--tier 1|2|3 تبقى)
PLANS = (("p1", PLAN_AR["p1"], 15, (("تيك توك", True), ("فيسبوك", True), ("إنستغرام", False), ("سناب شات", True), ("الموظف الذكي", False), ("تقارير وتنبيهات واتساب", False), ("صفحات هبوط", False))),
         ("p2", PLAN_AR["p2"], 20, (("تيك توك", True), ("فيسبوك", True), ("إنستغرام", True), ("سناب شات", False), ("الموظف الذكي", True), ("تقارير وتنبيهات واتساب", True), ("3 صفحات هبوط", True))),
         ("p3", PLAN_AR["p3"], 25, (("تيك توك", True), ("فيسبوك", True), ("إنستغرام", True), ("سناب شات", True), ("الموظف الذكي", True), ("تقارير وتنبيهات واتساب", True), ("15 صفحة هبوط", True))))      # الأسعار شهرية ثابتة (دولار). المزايا مطابقة لهجرة 107


def plan_wa_url(n, price, email):
    """رابط واتساب الاشتراك: رقم الدعم + نص جاهز فيه الباقة والإيميل (مرمّز بالكامل)."""
    t = "السلام عليكم، أريد الاشتراك بباقة %s (%d$ شهرياً). إيميل حسابي: %s" % (PLANS[n - 1][1].split(" ", 1)[-1], price, str(email or "")[:120])
    return "https://wa.me/%s?text=%s" % (SUPPORT_WA, urllib.parse.quote(t, safe=""))


def plans_page(tier="", email=""):
    """«الباقات»: 3 بطاقات (سعر شهري ثابت + المزايا) وزر «اشترك هنا» يفتح الواتساب مباشرة برسالة جاهزة. الباقة الحالية مميّزة."""
    cards = []
    for i, (key, name, price, feats) in enumerate(PLANS, 1):
        cur = (tier == key)
        lis = "".join("<li class=\"%s\">%s %s</li>" % ("pk" if ok else "pn", "✅" if ok else "❌", esc(t)) for t, ok in feats)
        btn = ("<span class=\"chip ok\">باقتك الحالية</span> <a class=\"b g\" href=\"%s\" target=\"_blank\" rel=\"noopener noreferrer\">تجديد الاشتراك</a>" if cur else "<a class=\"b\" href=\"%s\" target=\"_blank\" rel=\"noopener noreferrer\">اشترك هنا</a>") % esc(plan_wa_url(i, price, email))
        cards.append("<div class=\"c plan%s\"><h2>%s</h2><p class=\"pp\"><b>%d$</b> / شهر</p><ul class=\"pl\" style=\"list-style:none;padding:0;margin:.4rem 0\">%s</ul><p>%s</p></div>" % (" cur" if cur else "", esc(name), price, lis, btn))
    return page("الباقات", "<div class=\"c\"><h1>💎 الباقات</h1><p class=\"m\">اختر الباقة المناسبة لشغلك. اضغط «اشترك هنا» ونراسلك على الواتساب مباشرة ونفعّل اشتراكك. حارس الصرف (الإيقاف التلقائي) موجود بكل الباقات.</p></div>%s<p><a href=\"/\">‹ رجوع</a></p>" % "".join(cards))
CTX = __import__("threading").local()     # سياق الطلب الحالي (يضبطه app.py لكل طلب): who/csrf/bal. فاضي = ما في قائمة (صفحات الدخول/التسجيل)
CONTACT_PHONE = "07738222489"


def fmt_money(v, cur):
    try: v = float(v)
    except (TypeError, ValueError): return ""
    cur = str(cur or "").upper()[:3]
    return ("{:,.0f} {}" if cur == "IQD" else "{:,.2f} {}").format(v, cur).strip()


TOPUP_PLATS = (("tiktok", "تيك توك", "tiktok"), ("meta", "فيسبوك", "meta"), ("snapchat", "سناب شات", "snapchat"))


def topup_page(plat=None):
    """تعبئة الرصيد: الخطوة 1 اختيار المنصة (تيك توك/فيسبوك/سناب شات)، الخطوة 2 «إضافة بطاقة» + «تعبئة». واجهة فقط ومعطّلة بالكامل (قيد التحديث) لحد ما تنربط بوابة الدفع:
    بدون أي حقل بطاقة ولا إرسال ولا رابط دفع، فما يوصل ولا ينحفظ أي بيانات. كل شي مكتوب عليه «قيد التحديث»."""
    soon = "<span class=\"soon-tag\">قيد التحديث · سيتم إضافته قريباً</span>"
    if plat is None:
        cards = "".join("<a class=\"row\" href=\"/topup/%s\">%s<div class=\"nm\"><b>%s</b><small>تعبئة رصيد الحساب الإعلاني</small></div>%s<span class=\"go\">اختر ‹</span></a>" % (k, LOGO[lg], esc(nm), soon) for k, nm, lg in TOPUP_PLATS)
        return page("تعبئة رصيد", "<div class=\"c\"><h1>💳 تعبئة رصيد</h1><p class=\"m\">اختر المنصة اللي تريد تعبّي رصيد حسابها الإعلاني. %s</p>%s<p><a href=\"/\">‹ رجوع</a></p></div>" % (soon, cards))
    nm, lg = next(((n, g) for k, n, g in TOPUP_PLATS if k == plat), (None, None))
    if nm is None: return None
    amounts = "".join("<button type=\"button\" class=\"g dis\" disabled>%d$</button> " % n for n in (10, 25, 50, 100))
    body = ("<div class=\"c\"><div class=\"who\">%s<h1>تعبئة رصيد %s</h1></div><p class=\"m\">%s هذي الصفحة تتفعّل أول ما نربط بوابة الدفع، وما تحفظ ولا تستلم أي بيانات هسه.</p></div>"
            "<div class=\"c dis\"><h2>١. إضافة بطاقة</h2><p class=\"m\">راح تضيف بطاقتك من صفحة الدفع الآمنة للبوابة (ما نحفظ بيانات البطاقة عندنا).</p><button type=\"button\" class=\"g\" disabled>➕ إضافة بطاقة</button> %s</div>"
            "<div class=\"c dis\"><h2>٢. تعبئة الرصيد</h2><p class=\"m\">اختر المبلغ وبعدها اضغط تعبئة.</p><div class=\"btns\">%s</div><button type=\"button\" disabled>💳 تعبئة</button> %s</div>"
            "<p><a href=\"/topup\">‹ رجوع للمنصات</a> · <a href=\"/\">اللوحة</a></p>") % (LOGO[lg], esc(nm), soon, soon, amounts, soon)
    return page("تعبئة رصيد " + nm, body)


def mail_page(csrf, st, note="", ok=""):
    """«التقارير على الإيميل» (v121): مجانية لكل الباقات. تفعيل/إيقاف + ساعة الإرسال (بغداد) على إيميل الحساب نفسه (مقنّع). لا نقول «وصل» إلا حسب آخر إرسال ناجح مسجّل."""
    msg = ("<p class=\"e\">%s</p>" % esc(note) if note else "") + ("<p class=\"o\">%s</p>" % esc(ok) if ok else "")
    head = "<h1>📧 التقارير على الإيميل</h1><p class=\"m\">ملخص يومي من الموظف الذكي (كم حملة ناجحة وكم ضعيفة والصرف) + تنبيه لما توقف حملتك أو يرتفع سعر النتيجة، على إيميل حسابك. مجاناً.</p>"
    if not isinstance(st, dict) or not st.get("email"):
        return page("التقارير على الإيميل", "<div class=\"c\">%s%s<p class=\"e\">تعذّر قراءة حالتك. حاول بعد قليل.</p><p><a href=\"/\">‹ رجوع</a></p></div>" % (head, msg))
    on = bool(st.get("enabled")); c = esc(csrf)
    hours = "".join("<option value=\"%d\"%s>%02d:00</option>" % (h, " selected" if int(st.get("hour") or 9) == h else "", h) for h in range(6, 23))
    last = ("<p class=\"m\">آخر تقرير انرسل: %s</p>" % esc(st.get("last_sent_on"))) if st.get("last_sent_on") else ""
    body = ("<p>راح نرسل على إيميل حسابك <span dir=\"ltr\">%s</span>. الحالة: <b>%s</b></p><form method=\"post\" action=\"/email-reports/save\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">"
            "<div class=\"seg\"><input type=\"radio\" name=\"enabled\" id=\"m-on\" value=\"1\"%s><label for=\"m-on\">فعّل التقارير</label><input type=\"radio\" name=\"enabled\" id=\"m-off\" value=\"0\"%s><label for=\"m-off\">أوقفها</label></div>"
            "<label>وقت التقرير اليومي (بتوقيت بغداد)</label><select name=\"hour\">%s</select><p class=\"m\">رسالة وحدة باليوم، وفقط إذا عندك حملات جارية. تنبيهات الإيقاف تنرسل فوراً. إذا ما وصلتك، شيّك مجلد السبام.</p><button>حفظ</button></form>%s") % (esc(st.get("email")), "مفعّل ✅" if on else "موقوف", c, " checked" if on else "", "" if on else " checked", hours, last)
    return page("التقارير على الإيميل", "<div class=\"c\">%s%s%s<p><a href=\"/\">‹ رجوع</a></p></div>" % (head, msg, body))


MENU_ITEMS = (("/", "اللوحة", "dashboard", "pink"), ("/campaigns", "حملاتي", "chart", "blue"), ("/launch", "ابدأ حملة", "rocket", "pink"), ("/launch/dual", "حملة مزدوجة", "panels", "violet"), ("/email-reports", "التقارير على الإيميل", "bell", "blue"),
              ("/agents", "معلن على الحسابات الإعلانية", "bot", "violet"),
              ("/plans", "الباقات", "gem", "violet"), ("/pages", "صفحات الهبوط", "panels", "blue"), ("/orders", "الطلبات", "package", "violet"))


def _menu_nav(nb=""):
    """روابط القائمة (نفس الأسماء والوجهات) بأيقونات SVG موحّدة ولون لكل مجموعة، وتمييز القسم الحالي (aria-current)."""
    cur = str(getattr(CTX, "path", "") or "")
    out = []
    for href, label, ic, k in MENU_ITEMS:
        act = (cur == "/") if href == "/" else (cur == href or cur.startswith(href + "/"))
        out.append("<a class=\"ni k-%s\" href=\"%s\"%s><span class=\"ni-i\">%s</span><span>%s</span>%s</a>" % (k, href, " aria-current=\"page\"" if act else "", ui.icon(ic), label, nb if href == "/orders" else ""))
    return "<nav class=\"mnav\" aria-label=\"التنقل\">%s</nav>" % "".join(out)


def menu_html():
    """زر الثلاث خطوط (أعلى اليمين) + لوحة جانبية: تفاصيل الحساب، الأرصدة، من نحن، التواصل المباشر. CSS فقط (:target) فتشتغل بلا JS."""
    w = getattr(CTX, "who", None)
    if not w: return ""
    csrf = getattr(CTX, "csrf", "") or ""; bal = getattr(CTX, "bal", None)
    if w.get("rs"):      # v147: واجهة «الوكيل» (بغداد/دبي…) المصغّرة
        from . import rs_pages
        return rs_pages.menu_html(w, csrf)
    if w.get("dg"):      # v122: واجهة «الوكيل»: قائمة مصغّرة بلا أي شي من حساب المالك
        from . import dg_pages
        return dg_pages.menu_html(w, csrf)
    st = w.get("status")
    kv = [("الاسم", w.get("name") or "-"), ("البريد", w.get("email") or "-"), ("الحالة", STAT.get(st, st) if st else "-")]
    tb = trial_banner(w.get("trial_ends_at")) or quota_banner(w); tl = re.search(r"<b>(.*?)</b>", tb)
    if tl: kv.append(("التجربة المجانية", re.sub(r"<[^>]+>", "", tl.group(1))))
    kv.extend(sub_rows(w))
    try: n_ord = max(0, int(w.get("new_orders") or 0))
    except (TypeError, ValueError): n_ord = 0
    nb = ("<span class=\"nb\" aria-label=\"%d طلب جديد\">%d</span>" % (n_ord, n_ord)) if n_ord else ""
    acct = "<h3>تنقّل</h3>%s<h3>حسابي</h3><dl class=\"kv\">%s</dl>" % (_menu_nav(nb), "".join("<dt>%s</dt><dd%s>%s</dd>" % (esc(k), " dir=\"ltr\"" if k == "البريد" else "", esc(v)) for k, v in kv))
    if bal is None:
        balh = "<h3>الأرصدة</h3><p class=\"m\">الأرصدة تظهر باللوحة الرئيسية. <a href=\"/#menu\">افتحها</a></p>"
    else:
        res = bal.get("res"); rid = bal.get("read_id") or ""
        rows = "".join("<div class=\"mrow\"><div class=\"pl\">%s<b>%s</b></div><span class=\"bv\" data-p=\"%s\">%s</span></div>" % (LOGO[lg], esc(nm), k, esc((res or {}).get(k) or "غير متاح") if res is not None else "جاري القراءة…")
                       for k, nm, lg in (("meta", "فيسبوك", "meta"), ("tiktok", "تيك توك", "tiktok"), ("snap", "سناب شات", "snapchat")))
        balh = "<h3>الأرصدة</h3><div class=\"mrows\"%s>%s</div><p class=\"m\">تُقرأ حياً. تيك توك: رصيد الوكالة (Business Center) أو مجموع الحسابات. فيسبوك: «المستحق» = الصرف اللي ينتظر الدفع (مو رصيد مسبق). سناب: الرصيد غير مقروء بعد.</p>" % ((" data-read=\"%s\"" % esc(rid)) if rid else "", rows)
    balh += ("<a class=\"topup\" href=\"/topup\"><b>💳 تعبئة رصيد</b><span class=\"soon-tag\">قيد التحديث · سيتم إضافته قريباً</span></a>")      # v53d: يفتح صفحة التعبئة (واجهة معطّلة حالياً؛ الدفع داخل الموقع لسا ما انربط)
    about = ("<h3>من نحن</h3><p class=\"m\">منصة تساعد أصحاب الأعمال يربطون حساباتهم الإعلانية (تيك توك، فيسبوك/إنستغرام، سناب شات) ويرفعون ويتابعون حملاتهم من مكان واحد بمساعدة موظف ذكي، بخطوات واضحة وحدود أمان للصرف. "
             "<a href=\"/privacy\">الخصوصية</a> · <a href=\"/terms\">الشروط</a></p>")
    contact = ("<h3>تواصل معنا مباشرة</h3><a class=\"wa\" href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">%s<span>واتساب: %s</span></a><a class=\"tel\" href=\"tel:%s\">%s</a>" % (SUPPORT_WA, SUPPORT_ICON, CONTACT_PHONE, CONTACT_PHONE, CONTACT_PHONE))
    out = ("<form method=\"post\" action=\"/logout\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">تسجيل الخروج</button></form>" % esc(csrf)) if csrf else ""
    js = "<script src=\"/static/menu.js\" defer></script>" if (bal and bal.get("read_id")) else ""
    return ("<a class=\"burger\" href=\"#menu\" aria-label=\"القائمة\"><i></i><i></i><i></i>%s</a><div class=\"menu\" id=\"menu\"><a class=\"back\" href=\"#\" aria-label=\"إغلاق\"></a><div class=\"sheet\"><div class=\"hd\"><b>القائمة</b><a href=\"#\" aria-label=\"إغلاق\">×</a></div>%s%s%s%s%s</div></div>%s%s" % (nb, acct, balh, about, contact, out, js, dash_ui.bottom_nav(getattr(CTX, "path", ""))))



FREE_LAUNCHES = 3      # v65: عدد الحملات المجانية (يطابق هجرة 112)
PUBLIC_DESC = "رفع ومتابعة وإيقاف حملاتك الإعلانية على تيك توك وفيسبوك وإنستغرام وسناب شات من مكان واحد، بمساعد ذكي وحارس صرف يوقف الحملة تلقائياً. ارفع أول 3 حملات وأول صفحة هبوط مجاناً."


def page(title, body, nav="", public=False):
    """public=True: صفحات عامة (دخول/تسجيل/قانونية): قابلة للفهرسة مع وصف وOpen Graph. بقية الصفحات (لوحة العميل) noindex."""
    meta = ("<meta name=\"robots\" content=\"index,follow\"><meta name=\"description\" content=\"%s\"><meta property=\"og:type\" content=\"website\"><meta property=\"og:locale\" content=\"ar_AR\"><meta property=\"og:title\" content=\"%s\"><meta property=\"og:description\" content=\"%s\">"
            % (esc(PUBLIC_DESC), esc(title), esc(PUBLIC_DESC))) if public else "<meta name=\"robots\" content=\"noindex,nofollow\">"
    return ("<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">"
            "<meta name=\"theme-color\" content=\"#111B45\"><link rel=\"manifest\" href=\"/manifest.webmanifest\"><link rel=\"apple-touch-icon\" href=\"/icons/apple-touch-icon.png\"><meta name=\"apple-mobile-web-app-capable\" content=\"yes\"><meta name=\"mobile-web-app-capable\" content=\"yes\">"
            "<meta name=\"apple-mobile-web-app-title\" content=\"الإعلانات\"><meta name=\"apple-mobile-web-app-status-bar-style\" content=\"black-translucent\">"
            "%s<title>%s</title><style>%s</style></head><body><div class=\"bg\"><span></span><span></span><span></span></div>%s<div class=\"w\">%s%s%s</div>%s<script src=\"/static/pwa.js\" defer></script><script src=\"/static/push.js\" defer></script></body></html>"
            % (meta, esc(title), CSS + ui.UI_CSS + dash_ui.DASH_CSS, SUPPORT, nav, body, company_footer() if public else "", menu_html()))


# v92: الجهة القانونية المشغِّلة للموقع (تظهر بتذييل كل صفحة عامة وبصفحة /about): فيسبوك يطابق «التحقق من النشاط التجاري» مع ما يظهر بالموقع. الاسم حرفياً كما بشهادة تأسيس الشركة (وزارة التجارة، دائرة تسجيل الشركات).
COMPANY_AR = "شركة تواصل للدعاية والاعلان محدودة المسؤولية"
COMPANY_REG = "996286"


def company_footer():
    return ("<p class=\"m\" style=\"text-align:center;margin-top:18px\">© %s · شركة مسجّلة في العراق (رقم التسجيل %s) · أربيل · <a href=\"/about\">من نحن</a> · <a href=\"/privacy\">الخصوصية</a> · <a href=\"/terms\">الشروط</a></p>" % (esc(COMPANY_AR), esc(COMPANY_REG)))


def how_block():
    """«كيف يشتغل؟»: قيمة بثلاث خطوات + وعود صادقة (تظهر بصفحتي الدخول والتسجيل)."""
    return ("<div class=\"c\"><h2>كيف يشتغل؟</h2><ol class=\"m\" style=\"padding-inline-start:1.2rem;line-height:1.9\"><li><b>اربط حسابك</b> الإعلاني (تيك توك، فيسبوك/إنستغرام، سناب) بدقايق، بدون ما تراسل أحد.</li>"
            "<li><b>ارفع حملتك</b> من نموذج بسيط أو اكتب للموظف الذكي، وتراجع البطاقة قبل أي صرف.</li><li><b>تابع وأوقف</b> من «حملاتي»؛ وحارس الصرف يوقف الحملة تلقائياً إذا صرفت بدون نتائج أو سعر الرسالة ارتفع، ويبلّغك بالموقع.</li></ol>"
            "<p class=\"m\">سقوف أمان على كل رفعة، وكل حملة تبدأ بمراجعتك. أول 3 حملات وأول صفحة هبوط مجاناً.</p></div>")


def msg(kind, text):
    return "<div class=\"%s\">%s</div>" % ("e" if kind == "e" else "o", esc(text)) if text else ""


BIG = "display:block;text-align:center;font-size:1.2rem;padding:18px 22px;margin-top:12px"


FB_LOGIN_ON = False      # v100: يضبطه app.make_handler لما يكون «الدخول بفيسبوك» مفعّل (META_LOGIN_REDIRECT)


def fb_login_btn(big=False):
    """زر «المتابعة بفيسبوك» (دخول/تسجيل بضغطتين، بدون كلمة سر). يظهر فقط إذا مفعّل."""
    if not FB_LOGIN_ON: return ""
    return ("<div class=\"c\" style=\"text-align:center\"><a class=\"b fb\" style=\"%s\" href=\"/auth/facebook\"><span class=\"fbi\">%s</span> المتابعة بفيسبوك</a>"
            "<p class=\"m\">دخول أو تسجيل جديد بضغطتين، بدون كلمة سر. ما نشوف كلمة سرك، وناخذ فقط اسمك وإيميلك.</p></div>") % (BIG if big else "display:block;text-align:center;font-size:1.1rem;padding:14px 20px", LOGO["meta"].replace("<svg ", "<svg width=\"26\" height=\"26\" style=\"vertical-align:middle;margin-left:8px\" ", 1))


def welcome_page(csrf, rev=None, extra=""):
    """v65: بوابة الضيف: زرّان كبيران فقط (إنشاء حساب / تسجيل دخول) + وعد «أول 3 حملات وأول صفحة هبوط مجاناً»."""
    return page("أهلاً بك", "<div class=\"c\" style=\"text-align:center\"><h1>ارفع حملاتك الإعلانية من مكان واحد</h1>"
                "<p class=\"m\">تيك توك · فيسبوك · إنستغرام · سناب شات<br>أول <b>3 حملات</b> وأول <b>صفحة هبوط</b> مجاناً، بدون بطاقة وبدون التزام.</p>"
                "<a class=\"b\" style=\"%s\" href=\"/signup\">إنشاء حساب مجاني</a>"
                "<a class=\"b\" style=\"%s;background:transparent;border:1px solid var(--pink);box-shadow:none\" href=\"/login\">تسجيل دخول</a></div>" % (BIG, BIG)
                + fb_login_btn(True) + extra + how_block() + site_blocks(rev, csrf, False), public=True)


def login_page(csrf, error="", ok="", rev=None):
    """v128: شكل التطبيقات الرسمية: نموذج الدخول أول شي، وتحته فاصل «أو» وزر ثانوي «إنشاء حساب مجاني» (بدل البانر الكبير فوق)."""
    return page("تسجيل الدخول", fb_login_btn() + "<div class=\"c\"><h1>تسجيل الدخول</h1>%s%s<form method=\"post\" action=\"/login\" autocomplete=\"on\">"
                "<input type=\"hidden\" name=\"csrf\" value=\"%s\"><label>البريد الإلكتروني</label><input name=\"email\" type=\"email\" required autocomplete=\"username\">"
                "<label>كلمة السر</label><input name=\"password\" type=\"password\" required autocomplete=\"current-password\"><button class=\"full\">دخول</button></form>"
                "<p style=\"text-align:center;margin:.8rem 0 0\"><a href=\"/forgot\">نسيت كلمة السر؟</a></p>"
                "<div class=\"or\" role=\"separator\">أو</div><a class=\"b alt\" href=\"/signup\">إنشاء حساب مجاني</a>"
                "<p class=\"m lgnote\">أول <b>3 حملات</b> وأول <b>صفحة هبوط</b> مجاناً، بدون بطاقة.</p></div>" % (msg("e", error), msg("o", ok), esc(csrf)) + how_block() + site_blocks(rev, csrf, False), public=True)


def signup_page(csrf, error="", name="", email="", rev=None, phone=""):
    return page("حساب جديد", fb_login_btn() + "<div class=\"c\"><h1>أنشئ حسابك مجاناً</h1><p class=\"m\">سجّل بالاسم والإيميل وكلمة السر، واربط حساباتك وشوف حملاتك واسأل الموظف الذكي. أول <b>3 حملات</b> (على تيك توك، فيسبوك، إنستغرام، سناب) وأول <b>صفحة هبوط</b> مجاناً، وبعدها للاستمرار اشترك أو تواصل مع الدعم عبر واتساب.</p>%s"
                "<form method=\"post\" action=\"/signup\" autocomplete=\"on\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">"
                "<label>الاسم</label><input name=\"name\" value=\"%s\" maxlength=\"60\" required autocomplete=\"name\">"
                "<label>البريد الإلكتروني</label><input name=\"email\" type=\"email\" value=\"%s\" maxlength=\"120\" required autocomplete=\"username\">"
                "<label>رقم الهاتف (واتساب، عراقي)</label><input name=\"phone\" type=\"tel\" inputmode=\"tel\" dir=\"ltr\" value=\"%s\" maxlength=\"20\" required autocomplete=\"tel\" placeholder=\"07XXXXXXXXX\">"
                "<label>كلمة السر (6 خانات فأكثر، أرقام وحروف إنكليزية، لازم فيها حرف ورقم)</label><input name=\"password\" type=\"password\" required autocomplete=\"new-password\">"
                "<label>أعد كتابة كلمة السر</label><input name=\"confirm\" type=\"password\" required autocomplete=\"new-password\">"
                "<div class=\"hp\" aria-hidden=\"true\"><input name=\"hp_field\" tabindex=\"-1\" autocomplete=\"off\"></div>"
                "<button>ابدأ التجربة المجانية</button></form><p class=\"m\">عندك حساب؟ <a href=\"/login\">سجّل دخول</a></p></div>" % (msg("e", error), esc(csrf), esc(name), esc(email), esc(phone)) + how_block() + site_blocks(rev, csrf, False), public=True)


FB_FAIL = {"no_email": "فيسبوك ما رجّع إيميل لحسابك. سجّل بالإيميل وكلمة السر.", "email_taken": "هذا الإيميل عنده طلب تسجيل شغّال. انتظر دقيقة أو سجّل دخول بالإيميل.", "user_disabled": "هذا الحساب موقوف. تواصل مع الدعم.", "fb_mismatch": "هذا الإيميل مربوط بحساب فيسبوك ثاني. ادخل بالإيميل وكلمة السر.",
           "signup_rate_limited": "محاولات كثيرة من نفس الجهاز. حاول بعد ساعة.", "signup_busy": "الضغط عالي هسه. حاول بعد شوي.", "signup_closed": "التسجيل المجاني مغلق مؤقتاً.", "code_rejected": "فيسبوك رفض الدخول (انتهت المحاولة). اضغط «المتابعة بفيسبوك» من جديد."}


def signup_wait_page(failed=False, why=""):
    if failed: return page("تعذّر التجهيز", "<div class=\"c\"><h1>تعذّر تجهيز حسابك</h1><p class=\"m\">%s</p><a class=\"b\" href=\"/login\">رجوع</a></div>" % esc(FB_FAIL.get(str(why or ""), "صار خلل مؤقت. حاول من جديد بعد شوي أو تواصل مع الدعم.")))
    return page("جاري التجهيز", "<div class=\"c\"><h1>جاري تجهيز حسابك…</h1><p class=\"m\">ثواني وتدخل لوحة التحكم.</p><span class=\"dots\"><i></i><i></i><i></i></span></div>").replace("<title>", "<meta http-equiv=\"refresh\" content=\"2\"><title>", 1)


def trial_expired_page(csrf, name=""):
    return page("انتهت التجربة", "<div class=\"c\"><h1>انتهت تجربتك المجانية</h1><p>أهلاً <b>%s</b>، انتهت فترة حسابك. للاستمرار تحتاج اشتراك: تواصل معنا واتساب ونفعّل حسابك بنفس اللحظة. بياناتك محفوظة.</p>"
                "<p><a class=\"b\" href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">اشترك عبر واتساب</a></p>"
                "<form method=\"post\" action=\"/logout\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">خروج</button></form></div>" % (esc(name), SUPPORT_WA, esc(csrf)))


def trial_banner(ends_at):
    """ends_at: نص ISO من القاعدة. يرجع شريط «باقي X» أو ''."""
    import datetime
    try:
        e = datetime.datetime.fromisoformat(str(ends_at).replace("Z", "+00:00")); left = e - datetime.datetime.now(datetime.timezone.utc)
    except Exception:
        return ""
    s = left.total_seconds()
    if s <= 0: return ""
    d, h = int(s // 86400), int((s % 86400) // 3600)
    txt = ("باقي %d يوم و%d ساعة" % (d, h)) if d else ("باقي %d ساعة" % max(h, 1))
    return ("<div class=\"c trial\"><span>🎁 تجربتك المجانية: <b>%s</b>. الرفع من الموقع يتفعّل بعد الاشتراك.</span><a class=\"b\" href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">اشترك</a></div>" % (esc(txt), SUPPORT_WA))


def quota_banner(w):
    """v65: حساب مجاني = أول 3 حملات (مجموع المنصات) + أول صفحة هبوط. w: ردّ الجلسة {trial, launches_used}. يرجع شريط أو ''."""
    if not isinstance(w, dict) or w.get("trial") is not True: return ""
    try: used = int(w.get("launches_used") or 0)
    except Exception: used = 0
    if used >= FREE_LAUNCHES:
        txt, sub = "انرفعت حملاتك الـ%d المجانية" % FREE_LAUNCHES, "وصلت الحد الأقصى للحساب المجاني. لرفع حملات إضافية اشترك أو تواصل مع الدعم عبر واتساب. تقدر تتابع حملاتك وتوقفها وتشغلها."
    elif used >= 1:
        txt, sub = "انرفعت %d من %d حملات مجانية" % (used, FREE_LAUNCHES), "باقي لك %d. وأول صفحة هبوط مجانية. بعدها للاستمرار اشترك أو تواصل مع الدعم عبر واتساب." % (FREE_LAUNCHES - used)
    else:
        txt, sub = "أول %d حملات مجاناً" % FREE_LAUNCHES, "اربط حساباتك وارفع أول حملاتك بدون اشتراك، مع أول صفحة هبوط مجانية. بعدها للاستمرار اشترك أو تواصل مع الدعم عبر واتساب."
    return ("<div class=\"c trial\"><span>🎁 حسابك المجاني: <b>%s</b>. %s</span><a class=\"b\" href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">اشترك / الدعم</a></div>" % (esc(txt), esc(sub), SUPPORT_WA))


def limit_page():
    """رسالة الحد الأقصى بعد الحملة الأولى (تُعرض عند محاولة رفع ثانية). حملته الحالية تبقى شغالة ومراقبة."""
    return page("وصلت الحد الأقصى", "<div class=\"c\"><h1>وصلت الحد الأقصى</h1><p>حسابك المجاني يسمح بـ3 حملات فقط، وانرفعت كلها. لرفع حملات إضافية <b>اشترك</b> أو <b>تواصل مع الدعم</b> عبر واتساب (%s).</p>"
                "<p class=\"m\">حملتك الحالية تبقى شغالة ومراقبة، وتقدر توقفها وتشغلها من «حملاتي».</p>"
                "<p><a class=\"b\" href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">اشترك / تواصل واتساب</a> <a class=\"b\" href=\"/campaigns\">حملاتي</a></p></div>" % (esc(CONTACT_PHONE), SUPPORT_WA))


def invite_page(csrf, token, email, error=""):
    return page("تعيين كلمة السر", "<div class=\"c\"><h1>أهلاً بك</h1><p>حسابك: <b dir=\"ltr\">%s</b></p>%s<form method=\"post\" action=\"/invite/%s\">"
                "<input type=\"hidden\" name=\"csrf\" value=\"%s\"><label>كلمة السر الجديدة (6 خانات فأكثر، أرقام وحروف إنكليزية، لازم فيها حرف ورقم)</label><input name=\"password\" type=\"password\" required minlength=\"6\" maxlength=\"64\" autocomplete=\"new-password\" dir=\"ltr\">"
                "<label>أعد كتابتها</label><input name=\"confirm\" type=\"password\" required minlength=\"6\" maxlength=\"64\" autocomplete=\"new-password\" dir=\"ltr\"><button>حفظ</button></form></div>" % (esc(email), msg("e", error), esc(token), esc(csrf)))


def invite_code_page(error=""):
    return page("رمز الدعوة", "<div class=\"c\"><h1>رمز الدعوة</h1>%s<form method=\"get\" action=\"/invite\"><label>اكتب الرمز (12 خانة، مثل 7k3m-q9xp-4tn2)</label>"
                "<input name=\"code\" required maxlength=\"40\" autocomplete=\"off\" autocapitalize=\"none\" spellcheck=\"false\" dir=\"ltr\"><button>متابعة</button></form></div>" % msg("e", error))


LINK_STATUS = {"pending": "بالانتظار", "processing": "جاري الربط", "done": "تم الربط", "failed": "فشل الربط", "expired": "انتهت المحاولة"}


def link_page(csrf, last, can_start, enabled, note=""):
    """last: آخر طلب ربط {status,message,result} أو None. can_start: يقدر يبدأ ربطاً جديداً. enabled: الربط مفعّل بالإعدادات."""
    pname = PLAT.get((last or {}).get("platform") or "tiktok", "تيك توك")
    body = "<div class=\"c\"><h1>ربط حساب %s</h1>%s" % (esc(pname), msg("e", note))
    refresh = ""
    if last:
        stt = last.get("status")
        refresh = "<meta http-equiv=\"refresh\" content=\"2\">" if stt in ("pending", "processing") else ""
        body += "<p>آخر محاولة: <span class=\"t\">%s</span></p>" % esc(LINK_STATUS.get(stt, stt))
        if stt in ("pending", "processing"): body += "<p class=\"m\">نقرأ حساباتك وصفحاتك الإعلانية. يأخذ عادة أقل من 20 ثانية، لا تسكّر الصفحة.</p>"
        if last.get("message"): body += "<p class=\"%s\">%s</p>" % ("o" if stt == "done" else "m", esc(last.get("message")))
        res = last.get("result") or {}
        rows = "".join("<tr><td dir=\"ltr\">%s</td><td>%s</td><td>%s</td></tr>" % (esc(a.get("id")), esc(a.get("name") or "-"), esc(a.get("currency") or "-")) for a in (res.get("linked") or []))
        if rows: body += "<table><tr><th>الرقم</th><th>الاسم</th><th>العملة</th></tr>%s</table>" % rows
    if can_start and enabled:
        lp = (last or {}).get("platform") if (last or {}).get("platform") in LINK_PATH else "tiktok"
        body += ("<p class=\"m\">راح تروح لصفحة %s الرسمية، وتختار حساباتك الإعلانية وتوافق، ونرجع بك. ما نشوف كلمة سرك ولا نخزنها.</p>"
                 "<a class=\"b\" href=\"%s\">%s</a>" % (esc(PLAT[lp]), LINK_PATH[lp], "اربط " + esc(PLAT[lp]) + (" من جديد" if last else "")))
    elif not enabled:
        body += "<p class=\"m\">الربط من الموقع غير متاح لهالمنصة حالياً. جرّب منصة ثانية أو حاول بعد شوي.</p>"
    body += "<p><a href=\"/\">رجوع للوحة</a></p></div>"
    return page("ربط الحسابات", body).replace("<title>", refresh + "<title>", 1)


def message_page(title, text):
    return page(title, "<div class=\"c\"><h1>%s</h1><p>%s</p><p><a href=\"/login\">تسجيل الدخول</a></p></div>" % (esc(title), esc(text)))


PLAT = {"tiktok": "تيك توك", "meta": "فيسبوك/إنستغرام", "snapchat": "سناب شات"}
LINK_PATH = {"tiktok": "/link/tiktok", "meta": "/link/facebook", "snapchat": "/link/snapchat"}
STAT = {"READY": "جاهز", "NEEDS_REVIEW": "يحتاج مراجعة", "TESTING": "قيد الإعداد", "CONFIGURATION_REQUIRED": "قيد الإعداد", "SUSPENDED": "موقوف"}


# شعارات المنصات: SVG مضمّن (ما فيه طلبات خارجية؛ الـCSP يمنعها). فيسبوك: دائرة زرقاء وحرف f أبيض. تيك توك: مربع أسود بنوتة بثلاث طبقات (سماوي/وردي/أبيض).
_TT = "M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"
LOGO = {
    "meta": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"Facebook\"><circle cx=\"12\" cy=\"12\" r=\"12\" fill=\"#1877F2\"/><path fill=\"#fff\" d=\"M16.671 15.469 17.203 12h-3.329V9.75c0-.949.465-1.875 1.956-1.875h1.513V4.922s-1.373-.234-2.686-.234c-2.741 0-4.533 1.66-4.533 4.668V12H7.078v3.469h3.047v8.385a12.1 12.1 0 0 0 3.75 0V15.469z\"/></svg>",
    "tiktok": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"TikTok\"><rect width=\"24\" height=\"24\" rx=\"6\" fill=\"#010101\"/><g transform=\"translate(4.6 4.2) scale(.62)\"><path d=\"" + _TT + "\" fill=\"#25F4EE\" transform=\"translate(-.9 -.7)\"/><path d=\"" + _TT + "\" fill=\"#FE2C55\" transform=\"translate(.9 .7)\"/><path d=\"" + _TT + "\" fill=\"#fff\"/></g></svg>",
    "snapchat": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"Snapchat\"><rect width=\"24\" height=\"24\" rx=\"6\" fill=\"#FFFC00\"/><path d=\"M12 4.5c-2.3 0-3.6 1.7-3.6 3.8v1.6c-.5-.1-.9-.2-1.1.1-.3.4.1.8.7 1-.1.9-1.2 2.1-2.1 2.4.1.5 1 .6 1.5.8.1.4.1.8.5.9.6.1 1.3-.4 2.1.3.6.6 1.2 1.1 2 1.1s1.4-.5 2-1.1c.8-.7 1.5-.2 2.1-.3.4-.1.4-.5.5-.9.5-.2 1.4-.3 1.5-.8-.9-.3-2-1.5-2.1-2.4.6-.2 1-.6.7-1-.2-.3-.6-.2-1.1-.1V8.3c0-2.1-1.3-3.8-3.6-3.8z\" fill=\"#fff\" stroke=\"#111\" stroke-width=\".9\" stroke-linejoin=\"round\"/></svg>",
    "instagram": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"Instagram\"><defs><radialGradient id=\"gIg\" cx=\".3\" cy=\"1.05\" r=\"1.2\"><stop offset=\"0\" stop-color=\"#FFD600\"/><stop offset=\".25\" stop-color=\"#FF7A00\"/><stop offset=\".5\" stop-color=\"#FF0069\"/><stop offset=\".75\" stop-color=\"#D300C5\"/><stop offset=\"1\" stop-color=\"#7638FA\"/></radialGradient></defs><rect width=\"24\" height=\"24\" rx=\"6.5\" fill=\"url(#gIg)\"/><rect x=\"5\" y=\"5\" width=\"14\" height=\"14\" rx=\"4\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.7\"/><circle cx=\"12\" cy=\"12\" r=\"3.3\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.7\"/><circle cx=\"16.2\" cy=\"7.8\" r=\"1\" fill=\"#fff\"/></svg>",
    "all": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"\"><rect width=\"24\" height=\"24\" rx=\"7\" fill=\"url(#gA)\"/><defs><linearGradient id=\"gA\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop offset=\"0\" stop-color=\"#ff3d8b\"/><stop offset=\"1\" stop-color=\"#4f7dff\"/></linearGradient></defs><g fill=\"#fff\"><rect x=\"5\" y=\"5\" width=\"6\" height=\"6\" rx=\"1.6\"/><rect x=\"13\" y=\"5\" width=\"6\" height=\"6\" rx=\"1.6\" opacity=\".75\"/><rect x=\"5\" y=\"13\" width=\"6\" height=\"6\" rx=\"1.6\" opacity=\".75\"/><rect x=\"13\" y=\"13\" width=\"6\" height=\"6\" rx=\"1.6\"/></g></svg>",
    "camp": "<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"\"><rect width=\"24\" height=\"24\" rx=\"7\" fill=\"url(#gC)\"/><defs><linearGradient id=\"gC\" x1=\"0\" y1=\"1\" x2=\"1\" y2=\"0\"><stop offset=\"0\" stop-color=\"#7c3aed\"/><stop offset=\"1\" stop-color=\"#ff3d8b\"/></linearGradient></defs><g fill=\"#fff\"><rect x=\"5\" y=\"12\" width=\"3.4\" height=\"7\" rx=\"1.2\"/><rect x=\"10.3\" y=\"8\" width=\"3.4\" height=\"11\" rx=\"1.2\"/><rect x=\"15.6\" y=\"5\" width=\"3.4\" height=\"14\" rx=\"1.2\"/></g></svg>",
}


def _acct_rows(accts):
    if not accts: return "<div class=\"empty\">ما كو حسابات هنا بعد.</div>"
    out = []
    for i, a in enumerate(accts):
        pl = a.get("platform")
        link = (pl == "tiktok" and a.get("enabled") and re.fullmatch(r"[0-9]{5,25}", str(a.get("external_id") or ""))) or (pl == "meta" and a.get("enabled") and re.fullmatch(r"act_[0-9]{5,25}", str(a.get("external_id") or ""))) or (pl == "snapchat" and a.get("enabled") and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", str(a.get("external_id") or "")))
        tag, attr = ("a", " href=\"/account/%s/%s\"" % ("meta" if pl == "meta" else "snapchat" if pl == "snapchat" else "tiktok", esc(a.get("external_id")))) if link else ("div", "")
        out.append("<%s class=\"row%s\"%s style=\"--i:%d\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip\">%s</span><span class=\"chip %s\">%s</span>%s</%s>" % (
            tag, " lk" if link else "", attr, min(i, 14), LOGO.get(pl, LOGO["all"]), esc(a.get("name") or PLAT.get(pl, pl)), esc(a.get("external_id")), esc(a.get("currency") or "-"),
            "ok" if a.get("enabled") else "off", "مفعّل" if a.get("enabled") else "موقوف", "<span class=\"go\">فتح ‹</span>" if link else "", tag))
    return "".join(out)


ACTIVE_STATES = ("ACTIVE", "ENABLE", "ENABLED", "RUNNING", "STATUS_DELIVERY_OK", "CAMPAIGN_STATUS_ENABLE")


def campaigns_panel(campaigns, accounts):
    """لوحة «الحملات»: خيارين (نشطة / غير نشطة) CSS فقط. الحالة من سجل النظام (آخر تحديث)، وكل حملة تفتح صفحة حسابها (الحالة الحية) إذا الحساب مفعّل."""
    camps = [c for c in (campaigns or []) if isinstance(c, dict)]
    ok_acct = {str(a.get("external_id")): ("meta" if a.get("platform") == "meta" else "tiktok") for a in (accounts or []) if a.get("enabled") and a.get("platform") in ("tiktok", "meta")}
    def row(i, c):
        aid = str(c.get("ad_account_external_id") or c.get("ad_account") or ""); pl = ok_acct.get(aid); link = pl and re.fullmatch(r"(act_)?[0-9]{5,25}", aid)
        tag, attr = ("a", " href=\"/account/%s/%s\"" % (pl, esc(aid))) if link else ("div", "")
        return "<%s class=\"row%s\"%s style=\"--i:%d\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip\">%s</span><span class=\"chip\" dir=\"ltr\">%s</span>%s</%s>" % (
            tag, " lk" if link else "", attr, min(i, 14), LOGO["camp"], esc(c.get("name") or "-"), esc(c.get("external_id") or "-"), esc(c.get("status") or "-"), esc(str(c.get("created_at") or "")[:16]), "<span class=\"go\">فتح الحساب ‹</span>" if link else "", tag)
    on = [c for c in camps if str(c.get("status") or "").upper() in ACTIVE_STATES]; off = [c for c in camps if c not in on]
    lst = lambda xs, empty: "".join(row(i, c) for i, c in enumerate(xs)) or "<div class=\"empty\">%s</div>" % empty
    return ("<input class=\"r\" type=\"radio\" name=\"cs\" id=\"cs-on\" checked><input class=\"r\" type=\"radio\" name=\"cs\" id=\"cs-off\">"
            "<div class=\"seg\"><label for=\"cs-on\">🟢 حملات نشطة (%d)</label><label for=\"cs-off\">⚪ حملات غير نشطة (%d)</label></div>"
            "<div class=\"cl cl-on\">%s</div><div class=\"cl cl-off\">%s</div>"
            "<p class=\"m\">آخر %d حملة من سجل النظام (الحالة آخر ما سجّله النظام). للحالة الحية والصرف والنتائج افتح الحساب.</p>" % (len(on), len(off), lst(on, "ما كو حملات نشطة."), lst(off, "ما كو حملات غير نشطة."), len(camps)))


def onboarding_card(accounts, st, campaigns):
    """«ابدأ بـ3 خطوات»: ربط حساب ← جاهزية تلقائية ← أول حملة. تختفي بعد أول حملة. لا تواصل مع أحد بأي خطوة."""
    if campaigns: return ""
    linked = bool(accounts); ready = st == "READY"
    first = next((a for a in accounts if a.get("enabled") and a.get("platform") in ("tiktok", "meta", "snapchat")), None)
    href = ("/account/%s/%s" % ({"meta": "meta", "snapchat": "snapchat"}.get(first.get("platform"), "tiktok"), esc(first.get("external_id")))) if first else ""
    row = lambda ok, wait, text: "<li class=\"%s\"><b>%s</b> %s</li>" % ("ok" if ok else "", "✅" if ok else ("⏳" if wait else "⬜"), text)
    s1 = row(linked, False, "اربط حسابك الإعلاني (تيك توك أو فيسبوك أو سناب) من الأزرار تحت." if not linked else "حسابك الإعلاني مربوط.")
    s2 = row(ready, linked and not ready, "الحساب يتجهّز تلقائياً خلال دقائق (ما تحتاج تراسل أحد)." if not ready else "حسابك جاهز للرفع.")
    s3 = row(False, False, ("ارفع أول حملة: <a href=\"%s\">افتح حسابك</a> واختار الهدف. تظهر لك بطاقة مراجعة قبل أي صرف." % href) if (ready and href) else "ارفع أول حملة بعد ما يجهز الحساب.")
    return "<div class=\"c\"><h2>ابدأ بـ3 خطوات</h2><ul class=\"steps\" style=\"list-style:none;padding:0;margin:.4rem 0\">%s%s%s</ul></div>" % (s1, s2, s3)


def employee_card(report):
    """بطاقة «تقرير الموظف الذكي» أعلى لوحة العميل: آخر تقرير ساعي (من المحادثة) + زر الرد على الموظف. بدون تقرير = ما تظهر."""
    if not isinstance(report, dict) or not str(report.get("body") or "").strip(): return ""
    import datetime
    ago = ""
    try:
        t = datetime.datetime.fromisoformat(str(report.get("created_at")).replace("Z", "+00:00")); m = int((datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() // 60)
        ago = " · قبل %s" % ("دقايق" if m < 2 else "%d دقيقة" % m if m < 60 else "%d ساعة" % (m // 60))
    except Exception: pass
    return ("<div class=\"c\" id=\"emp\"><h2>🤖 تقرير الموظف الذكي%s</h2><div style=\"white-space:pre-wrap;overflow-wrap:anywhere\">%s</div>"
            "<p><a class=\"b\" href=\"#assistant\">ردّ على الموظف (نعم/طفّي/بدّل/كرر)</a></p></div>" % (esc(ago), esc(str(report.get("body"))[:2900])))


def dashboard_page(csrf, who, accounts, campaigns, note="", chat=None, links=None, rev=None, report=None, growth="", perf=None, fbs=None):
    links = links or {}
    name = who.get("name") or ""
    nav = ("<div class=\"c top\"><div class=\"who\"><div class=\"av\">%s</div><div><b>%s</b><div class=\"m\" dir=\"ltr\">%s</div></div></div>"
           "<form method=\"post\" action=\"/logout\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\" style=\"margin:0\">خروج</button></form></div>" % (esc(name[:1].upper() or "؟"), esc(name), esc(who.get("email")), esc(csrf)))
    st = who.get("status")
    chip = ""
    if st:
        chip = "<span class=\"chip %s\">حالة الحساب: %s</span>" % ("ok" if st == "READY" else "off", esc("بانتظار ربط حسابك" if (not accounts and st in ("TESTING", "CONFIGURATION_REQUIRED")) else STAT.get(st, st)))      # بلا حساب مربوط «قيد الإعداد» تضلّل: الناقص هو الربط مو الجاهزية
    hint = ""
    if st and st != "READY":
        hint = "<div class=\"c\"><p class=\"m\" style=\"margin:0\">%s</p></div>" % (
            ("ربطت حساباتك: نفحصها الحين فحص الأمان قبل الرفع (دقيقتين تقريباً). الصفحة تتحدّث لحالها." if accounts else "حسابك قيد الإعداد: اربط حسابك الإعلاني (تيك توك أو فيسبوك أو سناب) ويصير جاهزاً للرفع تلقائياً خلال دقائق.") if st in ("TESTING", "CONFIGURATION_REQUIRED") else "حسابك يتجهّز؛ حدّث الصفحة بعد شوي.")
    cta = ("<p><a class=\"b\" href=\"/link\">🔗 اربط حسابك الإعلاني الآن (الخطوة 1)</a></p>" if not accounts            # v83: العميل الجديد زره الأول الربط (قبل كان «ابدأ حملة» والربط بآخر الصفحة فأغلبهم ما يربطون)
           else "<p><a class=\"b\" href=\"/launch\">%s ابدأ حملة</a> <a class=\"b yes\" href=\"/campaigns\">%s حملاتي: متابعة وإيقاف وتشغيل</a></p>" % (ui.icon("rocket"), ui.icon("chart")))
    chat_on = chat is not None
    has_cta = "" if accounts else cta      # v126: بلا حساب مربوط زر الربط يبقى الأول؛ مع حسابات تغطيه «المهام السريعة» والشريط السفلي
    n_on = sum(1 for c in (campaigns or []) if isinstance(c, dict) and str(c.get("status") or "").upper() in ACTIVE_STATES); n_off = len([c for c in (campaigns or []) if isinstance(c, dict)]) - n_on
    hero = (dash_ui.header((chat or {}).get("unread"), chat_on) + dash_ui.proactive_card(chat) + dash_ui.hero(name, chip, dash_ui.agent_state(chat), chat_on) + has_cta
            + dash_ui.quick(csrf, chat_on, bool(accounts)) + dash_ui.stats(n_on, n_off, bool(accounts), perf, fbs))
    hint = onboarding_card(accounts, st, campaigns) + hint
    hint = employee_card(report) + hint
    fb = [a for a in accounts if a.get("platform") == "meta"]; tt = [a for a in accounts if a.get("platform") == "tiktok"]; sn = [a for a in accounts if a.get("platform") == "snapchat"]
    lcard = "" if tt else "<div class=\"c\"><h2>ربط الحسابات</h2><p class=\"m\">ما عندك حساب تيك توك مربوط.</p><a class=\"b\" href=\"/link\">اربط تيك توك</a></div>"
    def tile(i, tid, key, label, n, lst=None):
        chip = ""
        if lst:                                                                       # حالة مؤكدة فقط: كلها مفعّلة = متصل، وإلا نذكر عدد غير المفعّل (ما نخترع «يحتاج إعادة ربط»)
            off = sum(1 for a in lst if not a.get("enabled"))
            chip = ("<span class=\"tc\">متصل</span>" if not off else "<span class=\"tc w2\">%d غير مفعّل</span>" % off)
        return "<label class=\"tile\" for=\"%s\" style=\"--i:%d\">%s<b>%s</b><small>%s</small>%s</label>" % (tid, i, LOGO[key], n, label, chip)
    # الترتيب (RTL من اليمين): الكل، إنستغرام، فيسبوك، تيك توك، سناب شات، الحملات. إنستغرام يستعمل حسابات ميتا نفسها (ما له حساب إعلاني منفصل).
    tiles = (tile(0, "t-all", "all", "الحسابات الإعلانية", len(accounts)) + tile(1, "t-ig", "instagram", "إنستغرام", len(fb), fb) + tile(2, "t-meta", "meta", "فيسبوك", len(fb), fb) +
             tile(3, "t-tt", "tiktok", "تيك توك", len(tt), tt) + tile(4, "t-sn", "snapchat", "سناب شات", len(sn), sn) + tile(5, "t-camp", "camp", "الحملات", ("%d+" % len(campaigns)) if len(campaigns) >= 50 else len(campaigns)))
    camp = campaigns_panel(campaigns, accounts)
    soon = lambda what: "<div class=\"soon\">🔧 %s بزر تسجيل الدخول قريباً.</div>" % esc(what)
    def fb_btn(have):
        if links.get("meta_share"):
            sh = ("<p class=\"m\">تشارك حسابك الإعلاني وصفحتك مع حساب الإدارة بفيسبوك (دقائق، بدون تسجيل دخول ولا تطبيق مطوّرين)، وتكتب رقم الحساب هنا ونربطه.</p><a class=\"b fb\" href=\"%s\">%s</a>" % (esc(links["meta_share"]), "ربط حساب فيسبوك إضافي بالمشاركة" if have else "ربط فيسبوك بالمشاركة"))
            if links.get("meta"): sh += "<p class=\"m\">عندك دور بالتطبيق؟ <a href=\"%s\">سجّل بفيسبوك</a></p>" % esc(links["meta"])
            return sh
        if not links.get("meta"): return "" if have else soon("ربط فيسبوك وإنستغرام")
        return ("<p class=\"m\">تسجّل بحسابك بفيسبوك، تختار حساباتك الإعلانية وصفحاتك، ونربطها. ما نشوف كلمة سرك.</p><a class=\"b fb\" href=\"%s\">%s</a>" % (esc(links["meta"]), "إضافة / تحديث الربط بفيسبوك" if have else "سجّل بفيسبوك"))
    def tt_btn(have):      # v102: ربط وكالة تيك توك إضافية (بحساب تيك توك مختلف)
        if not have or not links.get("tiktok"): return ""
        return ("<p class=\"m\">🔄 ربطك انتهى أو تيك توك يطلب تجديد؟ اضغط الزر وفوّض بنفس حسابك واختر كل حساباتك؛ يتجدد تلقائياً (بدون فسخ وبدون حسابات جديدة).</p>"
                "<p class=\"m\">عندك وكالة ثانية؟ سجّل بحساب تيك توك مختلف (مو نفس الوكالة الأولى) ونضيف حساباتها.</p><a class=\"b\" href=\"%s\">🔄 جدّد الربط / ➕ ربط وكالة تيك توك إضافية</a>") % esc(links["tiktok"])
    def sn_btn(have):
        if not links.get("snapchat"): return "" if have else soon("ربط سناب شات")
        return ("<p class=\"m\">تسجّل بحساب سناب شات، تختار حساباتك الإعلانية، ونربطها. ما نشوف كلمة سرك.</p><a class=\"b snap\" href=\"%s\">%s</a>" % (esc(links["snapchat"]), "إضافة / تحديث الربط بسناب" if have else "اربط سناب شات"))
    panels = ("<div class=\"panels\"><div class=\"pickhint\">اضغط على أيقونة المنصة فوق لتشوف حساباتها 👆</div>"
              "<div class=\"panel p-all c\"><h2>كل الحسابات الإعلانية</h2>%s</div>"
              "<div class=\"panel p-ig c\"><h2>إنستغرام</h2><p class=\"m\">إنستغرام يشتغل عبر حسابك الإعلاني بفيسبوك (ميتا): نفس الحساب ونفس الميزانية، والإعلان يطلع على إنستغرام وفيسبوك حسب اختيارك.</p>%s%s</div>"
              "<div class=\"panel p-meta c\"><h2>فيسبوك</h2>%s%s</div>"
              "<div class=\"panel p-tt c\"><h2>تيك توك</h2>%s%s</div>"
              "<div class=\"panel p-sn c\"><h2>سناب شات</h2>%s%s</div>"
              "<div class=\"panel p-camp c\"><h2>الحملات</h2><p><a class=\"b\" href=\"/campaigns\">حملاتي: إيقاف وتشغيل ومتابعة ‹</a></p>%s</div></div>" % (
                  _acct_rows(accounts), _acct_rows(fb), fb_btn(bool(fb)), _acct_rows(fb), fb_btn(bool(fb)),
                  _acct_rows(tt), tt_btn(bool(tt)), _acct_rows(sn), sn_btn(bool(sn)), camp))
    radios = "".join("<input class=\"r\" type=\"radio\" name=\"tab\" id=\"%s\">" % i for i in ("t-all", "t-ig", "t-meta", "t-tt", "t-sn", "t-camp"))      # ولا وحدة محددة: الحسابات تنخفي لحد ما العميل يضغط أيقونة
    start = "" if accounts else ("<div class=\"c\"><h2>ابدأ بربط حساباتك</h2><p class=\"m\">اربط منصاتك حتى يقدر الموظف الذكي يرفع ويتابع حملاتك.</p>"
                                   "<div class=\"two plats\"><div>%s <b>تيك توك</b><br><a class=\"b\" href=\"/link\">اربط تيك توك</a></div><div>%s <b>فيسبوك وإنستغرام</b><br>%s</div><div>%s <b>سناب شات</b><br>%s</div></div></div>" % (
                                       LOGO["tiktok"], LOGO["meta"], (("<a class=\"b fb\" href=\"%s\">%s</a>" % (esc(links.get("meta_share") or links["meta"]), "ربط فيسبوك بالمشاركة" if links.get("meta_share") else "سجّل بفيسبوك")) if (links.get("meta") or links.get("meta_share")) else soon("ربط فيسبوك")), LOGO["snapchat"],
                                       (("<a class=\"b snap\" href=\"%s\">اربط سناب شات</a>" % esc(links["snapchat"])) if links.get("snapchat") else soon("ربط سناب شات"))))
    body = ("<div class=\"dv2\">" + hero + (start if not accounts else "") + growth + (trial_banner(who.get("trial_ends_at")) or quota_banner(who)) + (("<div class=\"c\">%s</div>" % msg("e", note)) if note else "") + hint + ("" if not accounts else lcard) + radios + "<div class=\"tiles\">" + tiles + "</div>" + panels + dash_ui.recent(campaigns, ACTIVE_STATES, LOGO) + "</div>" + site_blocks(rev, csrf, True))
    out = page("لوحة التحكم", body + assistant_widget(csrf, chat))
    if accounts and st in ("TESTING", "CONFIGURATION_REQUIRED") and not (chat and chat.get("pending")):      # ربط وينتظر الفحص التلقائي: تحديث كل 15 ثانية بدل «حدّث الصفحة»
        out = out.replace("<title>", "<meta http-equiv=\"refresh\" content=\"15\"><title>", 1)
    return out.replace("<title>", "<noscript><meta http-equiv=\"refresh\" content=\"3\"></noscript>" + "<title>", 1) if chat and chat.get("pending") else out


# ---------- صفحة الحساب + رفع حملة تيك توك ----------
OBJ_OPTS = (("whatsapp", "محادثات واتساب"), ("traffic", "زيارات للموقع"), ("leads", "عملاء محتملين"), ("sales", "مبيعات"), ("views", "مشاهدات فيديو"))
COUNTRY_NAMES = {"IQ": "العراق", "SA": "السعودية", "KW": "الكويت", "AE": "الإمارات", "QA": "قطر", "BH": "البحرين", "OM": "عُمان", "JO": "الأردن", "EG": "مصر", "SY": "سوريا", "LB": "لبنان", "YE": "اليمن", "TR": "تركيا", "IR": "إيران", "PS": "فلسطين", "LY": "ليبيا", "TN": "تونس", "DZ": "الجزائر", "MA": "المغرب", "SD": "السودان", "MR": "موريتانيا", "SO": "الصومال", "DJ": "جيبوتي", "KM": "جزر القمر"}
ACT_STAT = {"draft": "مسودة", "confirmed": "بالانتظار", "processing": "جاري التنفيذ", "done": "تمت", "failed": "فشلت", "expired": "انتهت"}


def _recent_rows(recent):
    if not recent: return "<div class=\"empty\">ما كو رفعات من الموقع على هذا الحساب بعد.</div>"
    return "".join("<a class=\"row lk\" href=\"/action/%s\" style=\"--i:%d\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip\">%s</span><span class=\"chip %s\">%s</span></a>" % (
        esc(r.get("action_id")), min(i, 14), LOGO["camp"], esc(r.get("name") or "-"), esc(str(r.get("created_at") or "")[:16]), esc("%s$" % r.get("usd_total")),
        "ok" if r.get("status") == "done" else "off" if r.get("status") == "failed" else "", esc(ACT_STAT.get(r.get("status"), r.get("status")))) for i, r in enumerate(recent))


def pages_field(st, acct_id, selected=""):
    """خانة «صفحة الهبوط» لهدف المبيعات/العملاء المحتملين: قائمة صفحات الحساب المقروءة من تيك توك، أو إدخال يدوي لو القراءة فشلت/فاضية (ما نخترع أسماء). id=pgs ثابت لأن JS يبدّله."""
    manual = "<input name=\"page_name\" maxlength=\"80\" value=\"%s\" placeholder=\"اسم صفحة الهبوط بالضبط كما بتيك توك\">" % esc(selected or "")
    if not isinstance(st, dict): return "<div id=\"pgs\" data-state=\"none\">%s<div class=\"cap\">ما قدرت أقرأ صفحات الحساب. اكتب اسم الصفحة (لازم منشورة بتيك توك).</div></div>" % manual
    s = st.get("status")
    if s in ("pending", "processing"): return "<div id=\"pgs\" data-state=\"pending\" data-read=\"%s\" data-acct=\"%s\"><span class=\"m\">جاري قراءة صفحات الهبوط من تيك توك…</span> <span class=\"dots\"><i></i><i></i><i></i></span></div>" % (esc(st.get("read_id")), esc(acct_id))
    if s != "done" or not isinstance(st.get("result"), dict): return "<div id=\"pgs\" data-state=\"failed\">%s<div class=\"cap\">ما قدرت أقرأ الصفحات (%s). اكتب اسم الصفحة يدوياً.</div></div>" % (manual, esc(st.get("message") or "خطأ"))
    names = [str(x) for x in (st["result"].get("pages") or []) if str(x).strip()]
    if not names: return "<div id=\"pgs\" data-state=\"empty\">%s<div class=\"cap\">ما لقيت صفحات هبوط منشورة بهذا الحساب. أنشئ صفحة (Instant Page) من تيك توك Ads Manager وارجع، أو اكتب اسمها إذا تعرفه.</div></div>" % manual
    opts = "".join("<option value=\"%s\"%s>%s</option>" % (esc(n), " selected" if (n == selected or len(names) == 1) else "", esc(n)) for n in names)
    return "<div id=\"pgs\" data-state=\"done\"><select name=\"page_name\"><option value=\"\">اختر صفحة الهبوط</option>%s</select><div class=\"cap\">%d صفحة منشورة بهذا الحساب.</div></div>" % (opts, len(names))


def _money(v, cur):
    if v is None: return "—"
    return ("{:,}".format(int(round(v))) + " د.ع") if cur == "IQD" else "$%.2f" % v


def _ago(iso):
    import datetime
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")); m = int((datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() // 60)
    except Exception: return ""
    return "الحين" if m < 1 else "قبل %d دقيقة" % m if m < 60 else "قبل %d ساعة" % (m // 60)


def campaigns_card(st, cur, acct_id):
    """بطاقة «حملات الحساب» مثل Ads Manager: العدد، شغّالة/متوقفة، وكل حملة بحالتها وصرفها ونتائجها. st = {'status','message','result','read_id','updated_at'} أو None (القراءة غير متاحة). id=camps ثابت لأن JS يبدّلها."""
    ttl = "<h2>حملات هذا الحساب</h2>"
    refresh = "<a class=\"g\" href=\"/account/tiktok/%s?refresh=1\">تحديث</a>" % esc(acct_id)
    if not isinstance(st, dict): return "<div class=\"c\" id=\"camps\" data-state=\"none\">%s<p class=\"m\">قراءة الحملات غير متاحة حالياً. حاول بعد شوي.</p></div>" % ttl
    s = st.get("status")
    if s in ("pending", "processing"):
        return "<div class=\"c\" id=\"camps\" data-state=\"pending\" data-read=\"%s\" data-acct=\"%s\">%s<p class=\"m rd\">جاري قراءة الحملات من تيك توك… ثواني.</p><span class=\"dots\"><i></i><i></i><i></i></span></div>" % (esc(st.get("read_id")), esc(acct_id), ttl)
    if s != "done" or not isinstance(st.get("result"), dict):
        return "<div class=\"c\" id=\"camps\" data-state=\"failed\">%s<div class=\"warn\">ما قدرت أقرأ الحملات: %s</div><p>%s</p></div>" % (ttl, esc(st.get("message") or "خطأ غير معروف"), refresh)
    r = st["result"]; cur = (r.get("currency") or cur or "")[:3]; items = [x for x in (r.get("items") or []) if isinstance(x, dict)]
    if not items:
        return "<div class=\"c\" id=\"camps\" data-state=\"done\">%s<div class=\"empty\">ما في أي حملة بهذا الحساب.</div><p class=\"m\">آخر تحديث: %s · %s</p></div>" % (ttl, esc(_ago(r.get("updated"))), refresh)
    head = "<p class=\"m\"><b>%d حملة</b> · <span class=\"chip ok\">%d شغّالة</span> <span class=\"chip off\">%d متوقفة/منتهية</span>%s</p>" % (
        int(r.get("total") or 0), int(r.get("on") or 0), int(r.get("off") or 0), (" <span class=\"chip\">%d غير ذلك</span>" % int(r.get("other") or 0)) if r.get("other") else "")
    rows = "".join("<div class=\"row\" style=\"--i:%d\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip %s\">%s</span></div>" % (
        min(i, 14), LOGO["camp"], esc(x.get("name")), esc("الصرف %s · %s %s%s" % (_money(x.get("spend"), cur), "رسائل واتساب" if x.get("results_kind") == "messages" else "النتائج", "—" if x.get("results") is None else int(x["results"]), (" · سعر %s %s" % ("الرسالة" if x.get("results_kind") == "messages" else "النتيجة", _money(x.get("cpr"), cur))) if x.get("cpr") is not None else "")),
        "ok" if x.get("code") == "on" else "off" if x.get("code") in ("off", "done") else "", esc(x.get("label"))) for i, x in enumerate(items))
    note = "" if r.get("metrics") else "<p class=\"m\">أرقام الصرف والنتائج غير متوفرة حالياً من تيك توك.</p>"
    more = "<p class=\"m\">عرضت أول 100 حملة.</p>" if r.get("truncated") else ""
    return "<div class=\"c\" id=\"camps\" data-state=\"done\">%s%s%s%s%s<p class=\"m\">الصرف من بداية الحملة · آخر تحديث: %s · %s</p></div>" % (ttl, head, rows, note, more, esc(_ago(r.get("updated"))), refresh)


def wa_picker(nums):
    """حقل اختيار رقم واتساب لنموذج حملة تيك توك (الأرقام المربوطة فعلاً لهذا الحساب فقط). يرجع HTML أو ''."""
    if not nums: return ""
    opts = "<option value=\"\">اكتب رقماً يدوياً (الطريقة القديمة)</option>" + "".join("<option value=\"%s\">%s — %s</option>" % (esc(n.get("id")), esc(n.get("name")), esc(n.get("phone"))) for n in nums)
    return ("<div class=\"fld only f-wa\"><label>رقم واتساب من «أرقام واتساب»</label><select name=\"wa_pick\">%s</select>"
            "<div class=\"cap\">أرقامك المربوطة فعلاً بحساب الإعلان بتيك توك فقط. إذا اخترت رقم، نتجاهل الرقم المكتوب أدناه. <a href=\"/wa-numbers\">إدارة الأرقام</a></div></div>") % opts


def web_fields(acct_id, v):
    """حقول «تحويلات موقع ويب» (v86): البكسل وحدث التحويل من قراءة بكسلات هذا الحساب (static/webpx.js، قراءة فقط)؛ الخادم يتحقق منهم بالقاعدة عند المراجعة. بدون required (الحقل مخفي لغير هذا الهدف)."""
    return ("<div class=\"fld only f-web\" id=\"wp\" data-acct=\"%s\" data-px=\"%s\" data-ev=\"%s\"><label>البكسل (من بكسلات هذا الحساب)</label>"
            "<select name=\"pixel_id\" id=\"wpx\"><option value=\"\">اضغط «حدّث البكسلات»</option></select>"
            "<label>حدث التحويل (يتبدّل حسب البكسل)</label><select name=\"event\" id=\"wev\"><option value=\"\">اختار البكسل أول</option></select>"
            "<div class=\"cap\" id=\"wmsg\">لازم يكون البكسل مركّب بموقعك ويرسل أحداث (مثل SHOPPING). التحسين يتعلّم بعد كم تحويل، والحارس قد يوقف الحملة قبل أول تحويل.</div>"
            "<button type=\"button\" class=\"b g\" id=\"wref\">🔄 حدّث البكسلات</button></div>") % (esc(acct_id), esc(v.get("pixel_id", "")), esc(v.get("event", "")))


def vsrc_ui(v):
    """v108: اختيار مصدر الفيديو: كود Spark أو رابط فيديو (راديو مخفي + أزرار؛ CSS يبدّل الحقل)."""
    link = (v.get("vsrc") == "link") or (not v.get("vsrc") and v.get("video_url") and not v.get("codes"))
    return ("<input class=\"r\" type=\"radio\" name=\"vsrc\" id=\"vs-code\" value=\"code\"%s><input class=\"r\" type=\"radio\" name=\"vsrc\" id=\"vs-link\" value=\"link\"%s>"
            "<div class=\"seg vss\"><label for=\"vs-code\">🔑 كود Spark</label><label for=\"vs-link\">🔗 رابط فيديو</label></div>") % ("" if link else " checked", " checked" if link else "")


def guard_box(v):
    """p362: خانة الحارس الذكي (اختياري، غير مفعّلة افتراضياً)."""
    on = str((v or {}).get("guard") or "").lower() in ("1", "on", "yes", "true")
    return ("<div class=\"fld\"><label class=\"ck\"><input type=\"checkbox\" name=\"guard\" value=\"1\"%s> 🛡️ فعّل الحارس الذكي لهذي الحملة (اختياري)</label>"
            "<div class=\"cap\">إذا فعّلته: تنبيه لما سعر النتيجة يوصل 0.30$ ثم 0.40$ وإيقاف تلقائي عند 0.50$. إذا ما فعّلته: الحملة تكمل بدون إيقاف تلقائي وتراقب الصرف بنفسك.</div></div>") % (" checked" if on else "")


def cont_box(v, dg=False):
    """v153.6: خيار «مستمر» (تيك توك): الميزانية تصير يومية وتظل لين توقفها. المعلن يحجز 30 يوم من رصيده."""
    on = str((v or {}).get("cont") or "").lower() in ("1", "on", "yes", "true")
    return ("<div class=\"fld\"><label class=\"ck\"><input type=\"checkbox\" name=\"cont\" value=\"1\"%s> 🔁 مستمر (الميزانية أعلاه تصير <b>يومية</b> وتظل شغالة لين توقفها)</label>"
            "<div class=\"cap\">إذا فعّلته: الرقم اللي كتبته يُصرف كل يوم، وحقل «عدد الأيام» يُتجاهل. تظل الحملة تصرف يومياً لين توقفها بنفسك من زر الإيقاف (أو لين تنتهي نافذة %d يوم). %s</div></div>") % (" checked" if on else "", 30 if dg else 90, "يُحجز من رصيدك مقدار 30 يوم (ميزانية اليوم × 30) وما يرجع بعد الإيقاف؛ الصرف الحقيقي بس اللي يصرفه تيك توك فعلاً." if dg else "سقف الرفعة يُحسب على 7 أيام من الميزانية اليومية.")


def account_page(csrf, who, acct, enabled, recent, note="", v=None, opts=None, chat=None, camps=None, acct_id="", pgs=None, dg=False):
    v = v or {}; opts = opts or {"countries": ["IQ"], "audiences": []}
    g = lambda k, d="": esc(v.get(k, d))
    sel = v.get("objective") or "whatsapp"
    head = ("<div class=\"c top\"><div class=\"who\">%s<div><b>%s</b><div class=\"m\" dir=\"ltr\">%s</div></div></div><div><span class=\"chip\">%s</span> <a href=\"/\">‹ رجوع</a></div></div>" % (
        LOGO["tiktok"], esc(acct.get("name") or acct.get("external_id")), esc(acct.get("external_id")), esc(acct.get("currency") or "-")))
    if not enabled:
        form = "<div class=\"c\"><h2>رفع حملة</h2>%s</div>" % launch_off_note()
    else:
        radios, seg = obj_cards("tiktok", sel)
        cur = v.get("currency") or ("IQD" if acct.get("currency") == "IQD" else "USD")
        curseg = "<div class=\"seg\">%s%s</div>" % ("<input type=\"radio\" name=\"currency\" id=\"c-iqd\" value=\"IQD\"%s><label for=\"c-iqd\">دينار</label>" % (" checked" if cur == "IQD" else ""),
                                                  "<input type=\"radio\" name=\"currency\" id=\"c-usd\" value=\"USD\"%s><label for=\"c-usd\">دولار</label>" % (" checked" if cur == "USD" else ""))
        ages = lambda name: "<select name=\"%s\"><option value=\"\">الكل</option>%s</select>" % (name, "".join("<option value=\"%d\"%s>%d</option>" % (n, " selected" if str(v.get(name, "")) == str(n) else "", n) for n in range(18, 66)))
        gsel = v.get("gender") or "all"
        gseg = "<div class=\"seg\">%s</div>" % "".join("<input type=\"radio\" name=\"gender\" id=\"g-%s\" value=\"%s\"%s><label for=\"g-%s\">%s</label>" % (k, k, " checked" if k == gsel else "", k, l) for k, l in (("all", "الكل"), ("male", "ذكور"), ("female", "إناث")))
        picked = v.get("countries") or []; picked = [picked] if isinstance(picked, str) else picked
        cseg = "<div class=\"seg\">%s</div>" % "".join("<input type=\"checkbox\" name=\"countries\" id=\"k-%s\" value=\"%s\"%s><label for=\"k-%s\">%s</label>" % (esc(c), esc(c), " checked" if c in picked else "", esc(c), esc(COUNTRY_NAMES.get(c, c))) for c in (opts.get("countries") or ["IQ"]))
        asel = ("<div id=\"itg\"><div class=\"srch\"><input id=\"iq\" type=\"search\" maxlength=\"40\" placeholder=\"اكتب اسم المنتج اللي تروّج له: كوزمتيك، ملابس، عطور، سيارات…\" autocomplete=\"off\"><button type=\"button\" id=\"ib\" class=\"g\">ابحث</button></div>"
                "<div class=\"cap\" id=\"imsg\">اكتب اسم منتجك ويطلع لك اهتمامات تيك توك القريبة منه (أسماؤها بالإنكليزي من تيك توك). اضغط على اللي تريده (حتى 50)؛ بدون اختيار = استهداف عام.</div>"
                "<div id=\"ires\" class=\"chips\"></div><div class=\"cap\" id=\"icnt\"></div><div id=\"isel\" class=\"chips sel\"></div></div>")
        form = ("<div class=\"c\"><h2>رفع حملة جديدة</h2>%s<form method=\"post\" action=\"/launch/preview\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"account\" value=\"%s\">"
                "<label>الهدف</label>%s"
                "<label>مصدر الفيديو (واحد منهم)</label>%s"
                "<div class=\"fld vsb f-vcode\"><label>أكواد Spark (كود بكل سطر)</label><textarea name=\"codes\" rows=\"3\" dir=\"ltr\" placeholder=\"AbCdEf123456\">%s</textarea></div>"
                "<div class=\"fld vsb f-vlink\"><label>رابط الفيديو (https مباشر لملف الفيديو)</label><input name=\"video_url\" inputmode=\"url\" dir=\"ltr\" value=\"%s\" placeholder=\"https://.../video.mp4\"><div class=\"cap\">بدل كود Spark: نرفع الفيديو من الرابط كإعلان عادي (بدون لايكات وتعليقات منشور). لازم الرابط يفتح الملف مباشرة. إذا اخترت «رابط فيديو» ما نستعمل الكود، والعكس.</div></div>"
                "<div class=\"two\"><div><label>الميزانية الإجمالية (أرقام فقط)</label><input name=\"budget\" inputmode=\"decimal\" required dir=\"ltr\" value=\"%s\" placeholder=\"25000\"></div><div><label>العملة</label>%s</div></div>"
                "<div class=\"two\"><div><label>عدد الأيام (1 إلى 30)</label><input name=\"days\" inputmode=\"numeric\" dir=\"ltr\" value=\"%s\" placeholder=\"1\"></div><div><label>اسم الحملة (اختياري)</label><input name=\"name\" maxlength=\"120\" value=\"%s\"></div></div>"
                "<!--CONT--><!--WAP-->"
                "<div class=\"fld only f-wa\"><label>رقم واتساب (للمحادثات)</label><input name=\"whatsapp\" inputmode=\"tel\" dir=\"ltr\" value=\"%s\" placeholder=\"0770XXXXXXX\"><div class=\"cap\">لازم يكون مربوط بحساب الإعلان بتيك توك.</div></div>"
                "<div class=\"fld only f-sm\"><label>نوع الحملة</label><div class=\"seg\"><input type=\"radio\" name=\"mode\" id=\"m-manual\" value=\"manual\" checked><label for=\"m-manual\">يدوية</label><input type=\"radio\" name=\"mode\" id=\"m-smart\" value=\"smart\"><label for=\"m-smart\">سمارت</label></div>"
                "<div class=\"cap\">يدوية: استهدافك المختار بالضبط. سمارت (هجين): نصف الميزانية يدوي ونصفها حملة سمارت+ منفصلة، تيك توك يوسّع جمهورها تلقائياً (ما تحترم العمر/الجنس/الاهتمامات، والعراق فقط).</div></div>"
                "<div class=\"two\"><div><label>العمر من</label>%s</div><div><label>إلى</label>%s</div></div>"
                "<label>الجنس</label>%s"
                "<label>الدول (إذا ما اخترت شي: العراق)</label>%s"
                "<label>الاستهداف التفصيلي (اهتمامات تيك توك)</label>%s"
                "<!--PG-->"
                "<!--WEB-->"
                "<div class=\"fld only f-url\"><label>رابط الوجهة (للزيارات) / رابط موقعك (لتحويلات الموقع)</label><input name=\"url\" inputmode=\"url\" dir=\"ltr\" value=\"%s\" placeholder=\"https://...\"><div class=\"cap\">عندك صفحة هبوط من «صفحات الهبوط»؟ حط رابطها هنا ونضيف مصدر الحملة تلقائياً لتعرف من وين جت الطلبات.</div></div>"
                "<p class=\"cap\">الميزانية إجمالية للحملة كلها (مو يومية)، إلا إذا فعّلت «مستمر». حد الموقع 300$ للرفعة. اللغة: العربية. راح تشوف بطاقة مراجعة قبل أي صرف.</p>"
                "<!--GRD--><button>مراجعة الحملة</button></form></div>" % (msg("e", note), radios, esc(csrf), esc(acct.get("external_id")), seg, vsrc_ui(v), g("codes"), g("video_url"), g("budget"), curseg, g("days", "1"), g("name"), g("whatsapp"), ages("age_min"), ages("age_max"), gseg, cseg, asel, g("url")))
    form = form.replace("<!--WAP-->", wa_picker(opts.get("wa_numbers"))).replace("<!--GRD-->", guard_box(v)).replace("<!--CONT-->", cont_box(v, dg))
    form = form.replace("<!--WEB-->", web_fields(acct_id or acct.get("external_id"), v))
    form = form.replace("<!--PG-->", "<div class=\"fld only f-pg\"><label>صفحة الهبوط (من صفحات هذا الحساب)</label>%s</div>" % pages_field(pgs, acct_id or acct.get("external_id"), v.get("page_name")))
    body = head + ("" if dg else campaigns_card(camps, acct.get("currency"), acct_id or acct.get("external_id"))) + form + ("" if dg else "<div class=\"c\"><h2>آخر رفعات الموقع على هذا الحساب</h2>%s</div>" % _recent_rows(recent))
    out = page("حساب تيك توك", body + assistant_widget(csrf, chat) + "<script src=\"/static/acct.js\" defer></script><script src=\"/static/webpx.js\" defer></script>")
    return out.replace("<title>", "<noscript><meta http-equiv=\"refresh\" content=\"3\"></noscript>" + "<title>", 1) if chat and chat.get("pending") else out


IQ_PROVINCES_UI = ("بغداد", "البصرة", "نينوى", "أربيل", "السليمانية", "دهوك", "كركوك", "الأنبار", "ديالى", "صلاح الدين", "بابل", "كربلاء", "النجف", "القادسية", "ذي قار", "ميسان", "المثنى", "واسط")


WHERE_META = ("<details class=\"c\" style=\"margin:8px 0\"><summary>وين تظهر الحملة؟</summary><p class=\"m\">حسب اختيارك: <b>فيسبوك</b> (الفيد، الريلز، الستوري) و/أو <b>إنستغرام</b> (الفيد، الريلز، الستوري). "
              "إنستغرام يحتاج حساب إنستغرام مربوط بنفس الصفحة. تتابعها بصفحة «حملاتي» بالموقع وبـ Meta Ads Manager (نفس المعرّف). "
              "ميتا هي اللي توزّع الصرف على الأماكن؛ ما نضمن نتائج. الحملة تنفّعل بعد تأكيدك.</p></details>")


# v112: فحص مسبق قبل رفع تيك توك: الحالات المانعة ← رسالة بالعربي بالحل (بدل ما يفشل بعد التأكيد). limit/ok ما تمنع.
TT_PREFLIGHT_MSG = {
    "disabled": "تيك توك مو مفعّل لحسابك بالنظام حالياً. كلّم الدعم ونفعّله لك (ما تحتاج تعيد الربط).",
    "not_ready": "حسابك قيد المراجعة الأمنية حالياً (فحص دوري). ما تحتاج تعيد الربط؛ كلّم الدعم برقم حسابك وغالباً يرجع جاهز خلال دقائق.",
    "expired": "ربط تيك توك انتهى. افتح لوحة التحكم واضغط «ربط تيك توك» وفوّض بنفس حساب الوكالة واختر كل حساباتك؛ يتجدد تلقائياً بدون فسخ.",
    "auth": "ربط تيك توك انتهى. افتح لوحة التحكم واضغط «ربط تيك توك» وفوّض بنفس حساب الوكالة واختر كل حساباتك؛ يتجدد تلقائياً بدون فسخ.",
    "noperm": "تيك توك رفض صلاحية بعض حساباتك بالربط الحالي. اضغط «ربط تيك توك» بلوحة التحكم وفوّض بنفس حساب الوكالة واختر كل حساباتك.",
}


META_HEALTH_MSG = {"noaccess": "حسابك الإعلاني بفيسبوك مو مشارك معنا حالياً (أو شلت المشاركة)، فما نقدر نرفع عليه حملات. شاركه من جديد وبعدها يشتغل الرفع.",
                   "perm": "حسابك الإعلاني مشارك معنا بصلاحية ناقصة: ما نقدر ننشئ حملات. غيّر الصلاحية إلى «إدارة الحملات (تحكم كامل)» وبعدها يشتغل الرفع."}


def meta_health_bad(h):
    """True لو الفحص الاستباقي أكّد (قبل أقل من 24 ساعة) إن الحساب غير مشارك/صلاحيته ناقصة. أي حالة ثانية أو فحص قديم = ما نمنع شي."""
    try: return isinstance(h, dict) and h.get("state") in META_HEALTH_MSG and int(h.get("age_s")) < 86400
    except (TypeError, ValueError): return False


def meta_health_card(h):
    if not meta_health_bad(h): return ""
    return ("<div class=\"c\" style=\"border:1px solid #ff9f1c\"><h2>⚠️ لازم تكمّل المشاركة مع فيسبوك</h2><p>%s</p><p class=\"m\">الخطوات: إعدادات الأعمال بفيسبوك ← المستخدمون ← الشركاء ← إضافة، الصق رقم الشريك، شارك الحساب الإعلاني والصفحة بصلاحية «إدارة الحملات (تحكم كامل)». نرجع نتأكد تلقائياً كل ساعات.</p>"
            "<div class=\"btns\"><a class=\"b\" href=\"/link/facebook-share?s=1\">افتح خطوات المشاركة ←</a></div></div>") % esc(META_HEALTH_MSG[h["state"]])


def meta_account_page(csrf, who, acct, enabled, recent, note="", v=None, chat=None, pgs=None, countries=None, health=None):
    """صفحة حساب فيسبوك/إنستغرام: نموذج رفع حملة من منشور فيديو/ريل (نفس شكل صفحة تيك توك) ← بطاقة مراجعة ← تأكيد. نفس build_meta_plan اللي يستعمله الموظف الذكي."""
    v = v or {}; g = lambda k, d="": esc(v.get(k, d)); sel = v.get("objective") or "whatsapp"
    head = ("<div class=\"c top\"><div class=\"who\">%s<div><b>%s</b><div class=\"m\" dir=\"ltr\">%s</div></div></div><div><span class=\"chip\">%s</span> <a href=\"/\">‹ رجوع</a></div></div>" % (
        LOGO["meta"], esc(acct.get("name") or acct.get("external_id")), esc(acct.get("external_id")), esc(acct.get("currency") or "-")))
    head += meta_health_card(health)
    if not enabled:
        form = "<div class=\"c\"><h2>رفع حملة</h2>%s</div>" % launch_off_note()
    else:
        radios, seg = obj_cards("meta", sel)
        cur = v.get("currency") or ("IQD" if acct.get("currency") == "IQD" else "USD")
        curseg = "<div class=\"seg\">%s%s</div>" % ("<input type=\"radio\" name=\"currency\" id=\"c-iqd\" value=\"IQD\"%s><label for=\"c-iqd\">دينار</label>" % (" checked" if cur == "IQD" else ""),
                                                  "<input type=\"radio\" name=\"currency\" id=\"c-usd\" value=\"USD\"%s><label for=\"c-usd\">دولار</label>" % (" checked" if cur == "USD" else ""))
        ages = lambda name: "<select name=\"%s\"><option value=\"\">الكل</option>%s</select>" % (name, "".join("<option value=\"%d\"%s>%d</option>" % (n, " selected" if str(v.get(name, "")) == str(n) else "", n) for n in range(18, 66)))
        gsel = v.get("gender") or "all"
        gseg = "<div class=\"seg\">%s</div>" % "".join("<input type=\"radio\" name=\"gender\" id=\"g-%s\" value=\"%s\"%s><label for=\"g-%s\">%s</label>" % (k, k, " checked" if k == gsel else "", k, l) for k, l in (("all", "الكل"), ("male", "ذكور"), ("female", "إناث")))
        pgs = [p for p in (pgs or []) if isinstance(p, dict) and re.fullmatch(r"[0-9]{5,25}", str(p.get("id") or ""))]
        psel = (("<label>الصفحة (المنشور لازم يكون منها)</label><select name=\"page_id\" required>%s</select>" % "".join("<option value=\"%s\" data-ig=\"%d\"%s>%s</option>" % (esc(p["id"]), 1 if p.get("ig") is True else 0, " selected" if str(v.get("page_id", "")) == str(p["id"]) or len(pgs) == 1 else "", esc(p.get("name") or p["id"])) for p in pgs))
                if pgs else "<div class=\"warn\">ما في صفحة فيسبوك مربوطة بحسابك. اربط صفحة من «ربط فيسبوك بالمشاركة» (اكتب رقم الصفحة) قبل ما ترفع.</div>")
        cur_pg = next((p for p in pgs if str(p["id"]) == str(v.get("page_id", ""))), pgs[0] if pgs else {})
        no_ig_plan = plan_of().get("instagram") is False      # باقة 1: فيسبوك فقط (الحارس الحقيقي بالقاعدة 107)
        any_ig = any(p.get("ig") is True for p in pgs) and not no_ig_plan; ig0 = cur_pg.get("ig") is True and not no_ig_plan
        plsel = v.get("placement") if v.get("placement") in ("fb", "ig", "both") else ("both" if ig0 else "fb")
        if plsel != "fb" and no_ig_plan: plsel = "fb"      # v66: بدون اكتشاف إنستغرام الخيار يبقى متاح (ميتا تقرر)؛ يُقفل فقط إذا الباقة ما تشمله
        MSG_OK = "إنستغرام شغّال لهذي الصفحة: تقدر تروّج على إنستغرام فقط (الموجز، الريلز، الستوري) بدون فيسبوك."
        MSG_NOIG = "⚠️ ما كشفنا حساب إنستغرام مربوط بهذي الصفحة. تقدر تختار إنستغرام: إذا الصفحة مربوطة بإنستغرام فعلاً يشتغل، وإلا ميتا ترفض الحملة وتشوف السبب. (للتأكد: اربط إنستغرام بالصفحة من إعدادات الصفحة بفيسبوك ثم أعد «ربط فيسبوك بالمشاركة».)"
        MSG_PLAN = "إنستغرام غير مشمول بباقتك: الإعلان يطلع على فيسبوك فقط. افتح «الباقات» للترقية."
        cap0 = MSG_PLAN if no_ig_plan else (MSG_OK if ig0 else MSG_NOIG)
        PL = (("fb", "فيسبوك فقط", "الموجز والريلز والستوري على فيسبوك"), ("ig", "إنستغرام فقط", "الموجز والريلز والستوري على إنستغرام فقط، ما يطلع على فيسبوك"), ("both", "الاثنين (فيسبوك + إنستغرام)", "كل الأماكن بالمنصتين"))
        plh = ("<label>أماكن العرض (وين يطلع الإعلان)</label><div class=\"seg\" id=\"plseg\">%s</div><div class=\"cap\" id=\"plcap\" data-ok=\"%s\" data-noig=\"%s\" data-plan=\"%d\">%s</div><ul class=\"cap\">%s</ul>" % (
            "".join("<input type=\"radio\" name=\"placement\" id=\"pl-%s\" value=\"%s\"%s%s><label for=\"pl-%s\">%s</label>" % (k, k, " checked" if k == plsel else "", "" if k == "fb" or not no_ig_plan else " disabled", k, l) for k, l, _ in PL),
            esc(MSG_OK), esc(MSG_NOIG), 1 if no_ig_plan else 0, esc(cap0), "".join("<li><b>%s:</b> %s</li>" % (esc(l), esc(d)) for _, l, d in PL)))
        ibox = ("<label>الاستهداف التفصيلي (اهتمامات فيسبوك)</label><div id=\"itg\"><div class=\"srch\"><input id=\"iq\" data-plat=\"meta\" type=\"search\" maxlength=\"40\" placeholder=\"اكتب اسم المنتج اللي تروّج له: كوزمتيك، تبييض، عطور، ملابس…\" autocomplete=\"off\"><button type=\"button\" id=\"ib\" class=\"g\">ابحث</button></div>"
                "<div class=\"cap\" id=\"imsg\">اكتب اسم منتجك ويطلع لك اهتمامات فيسبوك القريبة منه مع حجم الجمهور. اضغط على اللي تريده (حتى 150)؛ بدون اختيار = استهداف عام.</div>"
                "<div id=\"ires\" class=\"chips\"></div><div class=\"cap\" id=\"icnt\"></div><div id=\"isel\" class=\"chips sel\"></div></div>")
        cs_ok = [c for c in (countries or ["IQ"]) if re.fullmatch(r"[A-Z]{2}", str(c))] or ["IQ"]; cpk = v.get("countries") or []; cpk = [cpk] if isinstance(cpk, str) else list(cpk)
        cpk = [c for c in cpk if c in cs_ok] or (["IQ"] if "IQ" in cs_ok else cs_ok[:1])
        cbx = ("<label>الدول (اختار دولة أو أكثر)</label><div class=\"seg\">%s</div><div class=\"cap\">%s</div>" % ("".join("<input type=\"checkbox\" name=\"countries\" id=\"k-%s\" value=\"%s\"%s><label for=\"k-%s\">%s</label>" % (esc(c), esc(c), " checked" if c in cpk else "", esc(c), esc(COUNTRY_NAMES.get(c, c))) for c in cs_ok),
               "الدول المتاحة هي المسموحة لحسابك. المحافظات تظهر لما تختار العراق وحده." if len(cs_ok) > 1 else "حسابك مفعّل للعراق. اختيار دول ثانية يحتاج تفعيلها لحسابك من الإدارة."))
        picked = v.get("provinces") or []; picked = [picked] if isinstance(picked, str) else picked
        prov = ("<div class=\"fld only f-wa f-prov\"><label>المحافظات (إذا ما اخترت شي: كل العراق)</label><div class=\"seg\">%s</div></div>" % "".join("<input type=\"checkbox\" name=\"provinces\" id=\"pv-%d\" value=\"%s\"%s><label for=\"pv-%d\">%s</label>" % (i, esc(n), " checked" if n in picked else "", i, esc(n)) for i, n in enumerate(IQ_PROVINCES_UI)))
        form = ("<div class=\"c\"><h2>رفع حملة جديدة (فيسبوك/إنستغرام)</h2>%s<form method=\"post\" action=\"/launch/preview\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"platform\" value=\"meta\"><input type=\"hidden\" name=\"account\" value=\"%s\">"
                "<label>الهدف</label>%s%s"
                "<label>رابط منشور الفيديو/الريل من صفحتك (فيسبوك)</label><input name=\"post\" inputmode=\"url\" dir=\"ltr\" required maxlength=\"800\" value=\"%s\" placeholder=\"https://fb.watch/xxxx أو https://www.facebook.com/...\"><div class=\"cap\">لازم المنشور من صفحة مربوطة بهذا الحساب. إنستغرام يشتغل تلقائياً بنفس الحملة. رابط <b>/share/p/</b> غالباً منشور بدون فيديو، فالأضمن تختار الفيديو من القائمة تحت.</div>"
                "<div class=\"srch\"><button type=\"button\" id=\"vb\" class=\"g\">🎬 اعرض فيديوهات الصفحة واختر منها</button></div><div class=\"cap\" id=\"vmsg\"></div><div id=\"vres\" class=\"vl\"></div>"
                "<div class=\"two\"><div><label>الميزانية الإجمالية (أرقام فقط)</label><input name=\"budget\" inputmode=\"decimal\" required dir=\"ltr\" value=\"%s\" placeholder=\"10\"></div><div><label>العملة</label>%s</div></div>"
                "<div class=\"two\"><div><label>عدد الأيام (1 إلى 30)</label><input name=\"days\" inputmode=\"numeric\" required dir=\"ltr\" value=\"%s\" placeholder=\"1\"></div><div><label>اسم الحملة (اختياري)</label><input name=\"name\" maxlength=\"120\" value=\"%s\"></div></div>"
                "<div class=\"fld only f-wa\"><label>رقم واتساب (للرسائل)</label><input name=\"whatsapp\" inputmode=\"tel\" dir=\"ltr\" value=\"%s\" placeholder=\"0770XXXXXXX\"></div>%s"
                "<div class=\"fld only f-url\"><label>رابط الموقع (للزيارات)</label><input name=\"url\" inputmode=\"url\" dir=\"ltr\" value=\"%s\" placeholder=\"https://...\"><div class=\"cap\">عندك صفحة هبوط من «صفحات الهبوط»؟ حط رابطها هنا ونضيف مصدر الحملة تلقائياً لتعرف من وين جت الطلبات.</div></div>"
                "<div class=\"fld\"><div class=\"two\"><div><label>العمر من</label>%s</div><div><label>إلى</label>%s</div></div><label>الجنس</label>%s</div>%s%s"
                "<p class=\"cap\">الميزانية إجمالية للحملة كلها (مو يومية). حد الموقع 300$ للرفعة. حملة يدوية: الاستهداف اللي تختاره أنت (دول/محافظات/عمر/جنس/اهتمامات) بدون توسّع تلقائي. العمر والجنس (رجال/نساء/الكل) يطبّقون على كل الأهداف بما فيها الرسائل. 🛡️ بعد التأكيد تنفعّل الحملة مباشرة وتصرف. الحارس الذكي اختياري: علّم الخانة أدناه إذا تريد تنبيه عند 0.30$/0.40$ وإيقاف تلقائي عند 0.50$ (وتقدر تتابعها من Ads Manager). راح تشوف بطاقة مراجعة قبل أي صرف.</p>"
                "<!--GRD--><button>مراجعة الحملة</button></form></div>" % (msg("e", note), radios, esc(csrf), esc(acct.get("external_id")), seg, psel, g("post"), g("budget"), curseg, g("days", "1"), g("name"), g("whatsapp"), cbx + prov, g("url"), ages("age_min"), ages("age_max"), gseg, plh + WHERE_META, ibox))
    form = form.replace("<!--GRD-->", guard_box(v))
    body = head + form + "<div class=\"c\"><h2>آخر رفعات الموقع على هذا الحساب</h2>%s</div>" % _recent_rows(recent)
    out = page("حساب فيسبوك", body + assistant_widget(csrf, chat) + "<script src=\"/static/chat.js\" defer></script><script src=\"/static/acct.js\" defer></script>")
    return out.replace("<title>", "<noscript><meta http-equiv=\"refresh\" content=\"3\"></noscript>" + "<title>", 1) if chat and chat.get("pending") else out


def snap_target_field(st, acct_id, v=None):
    """المحافظات + الاهتمامات من قراءة سناب (هجرة 99). id=snt ثابت لأن acct.js يبدّله عند اكتمال القراءة. بدون قوائم = الرفع بكل العراق وبدون اهتمامات."""
    v = v or {}
    if not isinstance(st, dict): return "<div id=\"snt\" data-state=\"none\"><div class=\"cap\">ما قدرت أقرأ خيارات الاستهداف من سناب. حدّث الصفحة بعد شوي.</div></div>"
    s = st.get("status")
    if s in ("pending", "processing"): return "<div id=\"snt\" data-state=\"pending\" data-read=\"%s\" data-acct=\"%s\"><span class=\"m\">جاري قراءة المحافظات والاهتمامات من سناب…</span> <span class=\"dots\"><i></i><i></i><i></i></span></div>" % (esc(st.get("read_id")), esc(acct_id))
    if s != "done" or not isinstance(st.get("result"), dict): return "<div id=\"snt\" data-state=\"failed\"><div class=\"cap\">ما قدرت أقرأ خيارات الاستهداف (%s). حدّث الصفحة وحاول من جديد.</div></div>" % esc(st.get("message") or "خطأ")
    _l = lambda x: [str(x)] if isinstance(x, str) else [str(y) for y in (x or [])]
    res = st["result"]; rsel = _l(v.get("regions")); isel = _l(v.get("interests"))
    regs = [r for r in (res.get("regions") or []) if isinstance(r, dict) and re.fullmatch(r"[0-9]{1,12}", str(r.get("id") or ""))]
    ints = [i for i in (res.get("interests") or []) if isinstance(i, dict) and re.fullmatch(r"SLC_[0-9]{1,6}", str(i.get("id") or ""))]
    rg = "".join("<input type=\"checkbox\" name=\"regions\" id=\"sr-%s\" value=\"%s\"%s><label for=\"sr-%s\">%s</label>" % (esc(r["id"]), esc(r["id"]), " checked" if str(r["id"]) in rsel else "", esc(r["id"]), esc(r.get("name") or r["id"])) for r in regs)
    it = "".join("<label class=\"ck\"><input type=\"checkbox\" name=\"interests\" value=\"%s\"%s>%s</label>" % (esc(i["id"]), " checked" if str(i["id"]) in isel else "", esc(i.get("name") or i["id"])) for i in ints)
    return ("<div id=\"snt\" data-state=\"done\"><label>المحافظات (إذا ما اخترت شي: كل العراق)</label><div class=\"seg\">%s</div>"
            "<label>الاهتمامات (اختياري، حتى 10)</label>%s<div class=\"cap\">%s</div></div>") % (rg or "<span class=\"m\">ما رجعت محافظات.</span>", ("<div class=\"scr chips\">%s</div>" % it) if it else "<div class=\"cap\">ما رجعت اهتمامات من سناب: تنرفع الحملة بدون اهتمامات.</div>", esc(res.get("note") or "الاهتمامات من فئات سناب نفسه. أي اهتمام تختاره يضيّق الجمهور."))


def snap_media_field(st, acct_id, v=None):
    """قائمة فيديوات مكتبة حساب سناب (الجاهزة فقط). الفيديو لازم يكون مرفوع مسبقاً بـSnap Ads Manager (الرفع من الموقع غير متاح بعد)."""
    v = v or {}; refresh = "<a href=\"/account/snapchat/%s?refresh=1\">تحديث القائمة</a>" % esc(acct_id)
    if not isinstance(st, dict): return "<div id=\"snm\" data-state=\"none\"><div class=\"cap\">ما قدرت أقرأ مكتبة الفيديو من سناب. %s</div></div>" % refresh
    s = st.get("status")
    if s in ("pending", "processing"): return "<div id=\"snm\" data-state=\"pending\" data-read=\"%s\" data-acct=\"%s\"><span class=\"m\">جاري قراءة فيديوات مكتبتك بسناب…</span> <span class=\"dots\"><i></i><i></i><i></i></span></div>" % (esc(st.get("read_id")), esc(acct_id))
    if s != "done" or not isinstance(st.get("result"), dict): return "<div id=\"snm\" data-state=\"failed\"><div class=\"cap\">ما قدرت أقرأ مكتبة الفيديو (%s). %s</div></div>" % (esc(st.get("message") or "خطأ"), refresh)
    items = [x for x in (st["result"].get("items") or []) if isinstance(x, dict) and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", str(x.get("id") or ""))]
    if not items: return "<div id=\"snm\" data-state=\"empty\"><div class=\"warn\">ما لقيت فيديوات جاهزة بمكتبة حسابك بسناب. ارفع الفيديو من Snap Ads Manager (Creative Library ← Media ← Upload)، وبعدين اضغط %s.</div></div>" % refresh
    opts = "".join("<option value=\"%s\"%s>%s%s</option>" % (esc(x["id"]), " selected" if str(v.get("media_id", "")) == x["id"] or len(items) == 1 else "", esc(x.get("name") or x["id"][:8]), (" — " + esc(str(x.get("created") or "")[:10])) if x.get("created") else "") for x in items)
    return "<div id=\"snm\" data-state=\"done\"><select name=\"media_id\" required><option value=\"\">اختر الفيديو</option>%s</select><div class=\"cap\">%d فيديو جاهز بمكتبة حسابك. إذا رفعت فيديو جديد بسناب: %s.</div></div>" % (opts, len(items), refresh)


def snap_account_page(csrf, who, acct, enabled, recent, note="", v=None, chat=None, tgt=None, med=None):
    """صفحة حساب سناب شات: نموذج رفع حملة (زيارات/مشاهدات فيديو) ← بطاقة مراجعة ← تأكيد. نفس ترتيب صفحات تيك توك وفيسبوك. كل الاستهداف من قوائم سناب المقروءة والفيديو من مكتبة الحساب."""
    v = v or {}; g = lambda k, d="": esc(v.get(k, d)); sel = v.get("objective") or "trf"; aid = acct.get("external_id")
    head = ("<div class=\"c top\"><div class=\"who\">%s<div><b>%s</b><div class=\"m\" dir=\"ltr\">%s</div></div></div><div><span class=\"chip\">%s</span> <a href=\"/\">‹ رجوع</a></div></div>" % (
        LOGO["snapchat"], esc(acct.get("name") or aid), esc(aid), esc(acct.get("currency") or "-")))
    if not enabled:
        form = "<div class=\"c\"><h2>رفع حملة</h2>%s</div>" % launch_off_note()
    else:
        radios, seg = obj_cards("snapchat", sel)
        cur = v.get("currency") or ("IQD" if acct.get("currency") == "IQD" else "USD")
        curseg = "<div class=\"seg\">%s%s</div>" % ("<input type=\"radio\" name=\"currency\" id=\"c-iqd\" value=\"IQD\"%s><label for=\"c-iqd\">دينار</label>" % (" checked" if cur == "IQD" else ""),
                                                  "<input type=\"radio\" name=\"currency\" id=\"c-usd\" value=\"USD\"%s><label for=\"c-usd\">دولار</label>" % (" checked" if cur == "USD" else ""))
        ages = lambda name: "<select name=\"%s\"><option value=\"\">الكل</option>%s</select>" % (name, "".join("<option value=\"%d\"%s>%d</option>" % (n, " selected" if str(v.get(name, "")) == str(n) else "", n) for n in range(18, 51)))
        gsel = v.get("gender") or "all"
        gseg = "<div class=\"seg\">%s</div>" % "".join("<input type=\"radio\" name=\"gender\" id=\"g-%s\" value=\"%s\"%s><label for=\"g-%s\">%s</label>" % (k, k, " checked" if k == gsel else "", k, l) for k, l in (("all", "الكل"), ("male", "ذكور"), ("female", "إناث")))
        lsel = v.get("lang") if v.get("lang") is not None else "ar"
        lang = "<select name=\"lang\">%s</select>" % "".join("<option value=\"%s\"%s>%s</option>" % (k, " selected" if k == lsel else "", l) for k, l in (("ar", "العربية"), ("", "كل اللغات"), ("en", "English"), ("ku", "کوردی")))
        ctas = "<select name=\"cta\">%s</select>" % "".join("<option value=\"%s\"%s>%s</option>" % (k, " selected" if k == (v.get("cta") or "MORE") else "", l) for k, l in (("MORE", "المزيد"), ("LEARN_MORE", "اعرف أكثر"), ("SHOP_NOW", "تسوق الآن"), ("ORDER_NOW", "اطلب الآن"), ("SIGN_UP", "سجّل"), ("BOOK_NOW", "احجز الآن"), ("WATCH", "شاهد"), ("VIEW", "اعرض"), ("VISIT", "زيارة")))
        form = ("<div class=\"c\"><h2>رفع حملة جديدة (سناب شات)</h2>%s<form method=\"post\" action=\"/launch/preview\" autocomplete=\"off\">%s<input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"platform\" value=\"snapchat\"><input type=\"hidden\" name=\"account\" value=\"%s\">"
                "<label>الهدف</label>%s"
                "<div class=\"fld only f-url\"><label>رابط الوجهة (للزيارات)</label><input name=\"url\" inputmode=\"url\" dir=\"ltr\" value=\"%s\" placeholder=\"https://...\"><div class=\"cap\">سناب يرفض روابط wa.me المباشرة؛ استعمل صفحة وسيطة (مثل wa.twasuliraq.com).</div></div>"
                "<label>الفيديو (من مكتبة حسابك بسناب)</label>%s"
                "%s"
                "<div class=\"two\"><div><label>العمر من</label>%s</div><div><label>إلى</label>%s</div></div><div class=\"two\"><div><label>الجنس</label>%s</div><div><label>اللغة</label>%s</div></div>"
                "<div class=\"two\"><div><label>الميزانية الإجمالية (أرقام فقط)</label><input name=\"budget\" inputmode=\"decimal\" required dir=\"ltr\" value=\"%s\" placeholder=\"10\"></div><div><label>العملة</label>%s</div></div>"
                "<div class=\"two\"><div><label>عدد الأيام (1 إلى 30)</label><input name=\"days\" inputmode=\"numeric\" required dir=\"ltr\" value=\"%s\" placeholder=\"1\"></div><div><label>اسم الحملة (اختياري)</label><input name=\"name\" maxlength=\"120\" value=\"%s\"></div></div>"
                "<div class=\"two\"><div><label>عنوان الإعلان (حتى 34 حرف)</label><input name=\"headline\" maxlength=\"34\" value=\"%s\"></div><div><label>اسم البراند (حتى 25 حرف)</label><input name=\"brand_name\" maxlength=\"25\" value=\"%s\" placeholder=\"%s\"></div></div>"
                "<div class=\"fld only f-url\"><label>زر الإجراء</label>%s</div>"
                "<p class=\"cap\">الميزانية إجمالية للحملة كلها (مو يومية). حد الموقع 300$ للرفعة. الدولة: العراق. ℹ️ سناب ما عنده تفعيل من الموقع: الحملة والمجموعة والإعلان تنرفع <b>متوقفة</b> وأنت تفعّلها من Snap Ads Manager بعد المراجعة (ما في صرف قبل ذلك). سناب عنده حد أدنى للميزانية؛ لو رفضها يظهر لك سببه.</p>"
                "<!--GRD--><button>مراجعة الحملة</button></form></div>" % (msg("e", note), radios, esc(csrf), esc(aid), seg, g("url"), snap_media_field(med, aid, v), snap_target_field(tgt, aid, v), ages("age_min"), ages("age_max"), gseg, lang, g("budget"), curseg, g("days", "1"), g("name"), g("headline"), g("brand_name"), esc(str(acct.get("name") or "")[:25]), ctas))
    form = form.replace("<!--GRD-->", guard_box(v))
    body = head + form + "<div class=\"c\"><h2>آخر رفعات الموقع على هذا الحساب</h2>%s</div>" % _recent_rows(recent)
    out = page("حساب سناب شات", body + assistant_widget(csrf, chat) + "<script src=\"/static/chat.js\" defer></script><script src=\"/static/acct.js\" defer></script>")
    return out.replace("<title>", "<noscript><meta http-equiv=\"refresh\" content=\"3\"></noscript>" + "<title>", 1) if chat and chat.get("pending") else out


def preview_page(csrf, acct, plan, action_id, token):
    rows = "".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in plan["card"]); meta = plan.get("kind") == "meta_launch"; snap = plan.get("kind") == "snap_launch"
    warn = ("ℹ️ بعد «تأكيد وارفع» تنرفع الحملة والمجموعة والإعلان «متوقفة» (PAUSED). ما في صرف لين تفعّلها بنفسك من Snap Ads Manager بعد ما تراجعها." if snap else
            "⚠️ بعد «تأكيد وارفع» تنرفع الحملة وتنفعّل وتصرف من رصيد الحساب. %s" % (("حارس الصرف يراقب الحملة كل 5 دقايق ويوقفها تلقائياً عند الحد (0.50$) ويبلّغك هنا، وتقدر تطفّيها بنفسك بأي وقت من Ads Manager." if (plan.get("params") or {}).get("guard") else "الحارس الذكي مطفأ لهذي الحملة: ما في إيقاف تلقائي، راقب الصرف بنفسك أو أطفّيها من Ads Manager.") if meta else "تيك توك يوزّع الصرف على المدة وما يضمن صرف الميزانية كلها."))
    body = ("<div class=\"c card\"><h1>راجع الحملة قبل الرفع</h1><dl>%s</dl><div class=\"warn\">%s</div>"
            "<div class=\"btns\"><form method=\"post\" action=\"/launch/confirm\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"action_id\" value=\"%s\"><input type=\"hidden\" name=\"token\" value=\"%s\"><button class=\"go\" type=\"submit\">تأكيد وارفع</button></form>"
            "<a class=\"b neutral\" href=\"/account/%s/%s\">إلغاء وتعديل</a></div><p class=\"m\">المراجعة صالحة 15 دقيقة.</p></div>" % (rows, esc(warn), esc(csrf), esc(action_id), esc(token), "snapchat" if snap else "meta" if meta else "tiktok", esc(acct.get("external_id"))))
    return page("مراجعة الحملة", body)


def _dual_seg(name, key, val, opts):
    return "<div class=\"seg\">%s</div>" % "".join("<input type=\"radio\" name=\"%s\" id=\"%s-%s\" value=\"%s\"%s><label for=\"%s-%s\">%s</label>" % (name, key, k, k, " checked" if k == val else "", key, k, esc(l)) for k, l in opts)


def dual_form_page(csrf, meta_accts, tt_accts, pgs, v=None, err=""):
    """v136b: نموذج «حملة مزدوجة» (رسائل واتساب): ميتا (فيسبوك+إنستغرام) + تيك توك بخطوة وحدة. ميزانية كل منصة منفصلة. كل منصة تنبني بنفس بناة الخطط ومراجعتها ومحققاتها."""
    v = v or {}; g = lambda k, d="": esc(v.get(k, d))
    sel = lambda name, accts: "<select name=\"%s\" required>%s</select>" % (name, "".join("<option value=\"%s\"%s>%s · %s</option>" % (esc(a["external_id"]), " selected" if str(v.get(name, "")) == str(a["external_id"]) else "", esc(a.get("name") or a["external_id"]), esc(a.get("currency") or "-")) for a in accts))
    cur = lambda name, key, acct_cur: _dual_seg(name, key, v.get(name) or ("IQD" if acct_cur == "IQD" else "USD"), (("IQD", "دينار"), ("USD", "دولار")))
    pgs = [p for p in (pgs or []) if isinstance(p, dict) and re.fullmatch(r"[0-9]{5,25}", str(p.get("id") or ""))]
    psel = (("<label>الصفحة (المنشور لازم يكون منها)</label><select name=\"page_id\" required>%s</select>" % "".join("<option value=\"%s\"%s>%s</option>" % (esc(p["id"]), " selected" if str(v.get("page_id", "")) == str(p["id"]) else "", esc(p.get("name") or p["id"])) for p in pgs))
            if pgs else "<div class=\"warn\">ما في صفحة فيسبوك مربوطة بحسابك. اربط صفحة من «ربط فيسبوك بالمشاركة» أول.</div>")
    pl = _dual_seg("placement", "dpl", v.get("placement") if v.get("placement") in ("fb", "ig", "both") else "both", (("both", "فيسبوك + إنستغرام"), ("fb", "فيسبوك فقط"), ("ig", "إنستغرام فقط")))
    e = ("<div class=\"c\">%s</div>" % msg("e", err)) if err else ""
    body = ("<div class=\"c card\"><h1>🚀 حملة مزدوجة</h1><p class=\"m\">ترفع حملة رسائل واتساب على <b>ميتا (فيسبوك + إنستغرام)</b> و<b>تيك توك</b> مع بعض. كل منصة لها ميزانيتها، وتراجع الاثنين قبل ما يرفع أي شي.</p></div>" + e +
            "<form method=\"post\" action=\"/launch/dual/preview\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">" % esc(csrf) +
            "<div class=\"c card\"><h2>معلومات مشتركة</h2><label>اسم الحملة</label><input name=\"name\" maxlength=\"100\" value=\"%s\" placeholder=\"مثال: عرض الشتاء\">"
            "<label>رقم واتساب (07XXXXXXXXX)</label><input name=\"whatsapp\" inputmode=\"numeric\" maxlength=\"20\" dir=\"ltr\" required value=\"%s\">"
            "<label>عدد الأيام (1 إلى 30)</label><input name=\"days\" inputmode=\"numeric\" maxlength=\"2\" required value=\"%s\"></div>" % (g("name"), g("whatsapp"), g("days", "3")) +
            "<div class=\"c card\"><h2>%s ميتا (فيسبوك + إنستغرام)</h2><label>حساب فيسبوك الإعلاني</label>%s%s"
            "<label>رابط منشور الفيديو/الريل من فيسبوك</label><input name=\"post\" type=\"url\" dir=\"ltr\" required maxlength=\"300\" value=\"%s\" placeholder=\"https://www.facebook.com/…\">%s"
            "<label>أماكن العرض</label>%s<label>الميزانية الكلية</label><input name=\"meta_budget\" inputmode=\"decimal\" required maxlength=\"12\" value=\"%s\">%s</div>" % (LOGO["meta"], sel("meta_account", meta_accts), "", g("post"), psel, pl, g("meta_budget"), cur("meta_currency", "mc", (meta_accts[0].get("currency") if meta_accts else "")) ) +
            "<div class=\"c card\"><h2>%s تيك توك</h2><label>حساب تيك توك الإعلاني</label>%s"
            "<label>كود Spark (من فيديو منشور بحسابك)</label><textarea name=\"codes\" rows=\"2\" dir=\"ltr\" required maxlength=\"600\">%s</textarea>"
            "<label>الميزانية الكلية</label><input name=\"tt_budget\" inputmode=\"decimal\" required maxlength=\"12\" value=\"%s\">%s</div>" % (LOGO["tiktok"], sel("tt_account", tt_accts), g("codes"), g("tt_budget"), cur("tt_currency", "tc", (tt_accts[0].get("currency") if tt_accts else ""))) +
            "<div class=\"btns\"><button class=\"go\" type=\"submit\">راجع الحملتين</button><a class=\"b neutral\" href=\"/launch\">رجوع</a></div></form>")
    return page("حملة مزدوجة", body)


def dual_preview_page(csrf, items):
    """items: [{plat:'meta'|'tiktok', title, ok, plan, action_id, token, error}]. لو الاثنين جاهزين: زر تأكيد واحد؛ ولو واحد فشل: التأكيد لكل منصة بزرها وتبقى الثانية بسببها (ما في نجاح مزيّف)."""
    cards = []; ready = [i for i in items if i["ok"]]
    for i in items:
        if i["ok"]:
            rows = "".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in i["plan"]["card"])
            one = ("" if len(ready) == 2 else "<form method=\"post\" action=\"/launch/confirm\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"action_id\" value=\"%s\"><input type=\"hidden\" name=\"token\" value=\"%s\"><button class=\"go\" type=\"submit\">تأكيد وارفع %s فقط</button></form>" % (esc(csrf), esc(i["action_id"]), esc(i["token"]), esc(i["label"])))
            cards.append("<div class=\"c card\"><h2>%s %s</h2><dl>%s</dl>%s</div>" % (LOGO[i["plat"]], esc(i["title"]), rows, one))
        else:
            cards.append("<div class=\"c card\"><h2>%s %s</h2>%s<p class=\"m\">ما تجهّزت هذي الحملة، فلا شي انرفع لها. عدّل البيانات وحاول من جديد.</p></div>" % (LOGO[i["plat"]], esc(i["title"]), msg("e", i["error"])))
    if len(ready) == 2:
        m, t = ready[0], ready[1]
        both = ("<div class=\"c card\"><div class=\"warn\">⚠️ بعد «تأكيد الاثنين» تنرفع الحملتين وتنفعّلان وتصرفان من رصيد كل حساب. التأكيد ما يعني نجاح الرفع: تابع كل منصة بصفحتها بعد التأكيد.</div>"
                "<form method=\"post\" action=\"/launch/dual/confirm\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">"
                "<input type=\"hidden\" name=\"a1\" value=\"%s\"><input type=\"hidden\" name=\"t1\" value=\"%s\"><input type=\"hidden\" name=\"a2\" value=\"%s\"><input type=\"hidden\" name=\"t2\" value=\"%s\">"
                "<div class=\"btns\"><button class=\"go\" type=\"submit\">تأكيد الاثنين وارفع</button><a class=\"b neutral\" href=\"/launch/dual\">إلغاء وتعديل</a></div></form><p class=\"m\">المراجعة صالحة 15 دقيقة.</p></div>" % (esc(csrf), esc(m["action_id"]), esc(m["token"]), esc(t["action_id"]), esc(t["token"])))
    else:
        both = "<div class=\"c card\"><div class=\"btns\"><a class=\"b neutral\" href=\"/launch/dual\">رجوع وتعديل</a></div></div>"
    return page("مراجعة الحملة المزدوجة", "<div class=\"c card\"><h1>راجع الحملتين قبل الرفع</h1></div>" + "".join(cards) + both)


def dual_done_page(results):
    """results: [{title, plat, action_id, ok, error}]: كل منصة بحالتها الفعلية (التأكيد ≠ تم الرفع)."""
    rows = []
    for r in results:
        if r["ok"]: rows.append("<div class=\"c card\"><h2>%s %s</h2><p class=\"o\"><b>تأكدت</b> وانرسلت للتنفيذ.</p><div class=\"btns\"><a class=\"b\" href=\"/action/%s\">تابع حالتها ‹</a></div></div>" % (LOGO[r["plat"]], esc(r["title"]), esc(r["action_id"])))
        else: rows.append("<div class=\"c card\"><h2>%s %s</h2>%s<p class=\"m\">ما تأكدت (لا شي انرفع لها). ارجع وراجعها من جديد.</p></div>" % (LOGO[r["plat"]], esc(r["title"]), msg("e", r["error"])))
    allok = all(r["ok"] for r in results)
    head = "<div class=\"c card\"><h1>%s</h1><p class=\"m\">التأكيد يعني انرسل الطلب للتنفيذ، مو إن الحملة انرفعت. صفحة كل منصة تنعرض فيها الحالة الحقيقية.</p></div>" % ("انرسلت الحملتين للتنفيذ" if allok else "نتيجة التأكيد")
    return page("نتيجة الحملة المزدوجة", head + "".join(rows) + "<p><a href=\"/campaigns\">كل حملاتي ‹</a></p>")


def action_page(a, csrf="", who=None):
    st = a.get("status"); res = a.get("result") or {}
    refresh = "<meta http-equiv=\"refresh\" content=\"3\">" if st in ("confirmed", "processing") else ""
    rows = "".join("<dt>%s</dt><dd>%s</dd>" % (esc(k), esc(v)) for k, v in (a.get("card") or []))
    lab = {"verified": "تحقق من المنصة", "campaign_id": "رقم الحملة", "adgroup_id": "رقم المجموعة", "ad_id": "رقم الإعلان", "status": "الحالة عند تيك توك", "readback": "قراءة راجعة", "interests_note": "ملاحظة الاستهداف", "activation_error": "خطأ التفعيل", "guard": "الحارس", "adsquad_id": "رقم المجموعة (سناب)", "creative": "التصميم", "start_time": "البداية", "end_time": "النهاية"}
    det = "".join("<dt>%s</dt><dd dir=\"ltr\">%s</dd>" % (esc(lab.get(k, k)), esc(("نعم" if res[k] is True else "لا") if k == "verified" else res[k] if not isinstance(res[k], (dict, list)) else str(res[k])[:300])) for k in list(lab) + sorted(x for x in res if x not in lab) if res.get(k) not in (None, ""))
    kind = {"done": "o", "failed": "e"}.get(st, "m")
    stline = "<p class=\"%s\"><b>%s</b>%s</p>" % (kind, esc(ACT_STAT.get(st, st)), (" — " + esc(a.get("message"))) if a.get("message") else "")
    snap = a.get("kind") == "snap_launch"
    note = ("<p class=\"m\">سناب: الحملة والمجموعة والإعلان انرفعوا كمسودة «متوقفة». افتح Snap Ads Manager، راجع الإعلان، وفعّلها بنفسك. ما في صرف قبل التفعيل.</p>" if snap else "<p class=\"m\">تأكد من الحالة الفعلية (تفعيل/صرف) من تيك توك Ads Manager أو بوت تليجرام: «تمت» تعني أن تيك توك قبل الإنشاء، مو ضمان وصول الصرف.</p>") if st == "done" else ""
    ctl = ""
    if a.get("kind") in ("tiktok_launch", "meta_launch", "snap_launch") and st == "done" and res.get("campaign_id") and csrf and re.fullmatch(r"[0-9a-f-]{36}", str(a.get("action_id") or "")):
        ctl = "<div class=\"btns\">%s%s</div><p class=\"m\">الإيقاف ينفّذ فوراً. التشغيل يطلب منك تأكيد، وبعده تصرف الحملة من رصيدك. <a href=\"/campaigns\">كل حملاتي ‹</a></p>" % (status_form(csrf, a["action_id"], "resume", "▶ تشغيل الحملة"), status_form(csrf, a["action_id"], "pause", "⏸ إيقاف الحملة"))
    if a.get("kind") in ("tiktok_launch", "meta_launch", "snap_launch") and st in ("confirmed", "processing", "done") and isinstance(who, dict) and who.get("trial") is True:
        try: _u = int(who.get("launches_used") or 0)
        except Exception: _u = 0
        if _u >= FREE_LAUNCHES:
            note += ("<p class=\"c trial\"><b>وصلت الحد الأقصى للحساب المجاني (%d حملات).</b> لرفع حملات إضافية اشترك أو تواصل مع الدعم عبر واتساب <a href=\"https://wa.me/%s\" target=\"_blank\" rel=\"noopener noreferrer\">%s</a>. حملاتك تبقى شغالة ومراقبة.</p>" % (FREE_LAUNCHES, SUPPORT_WA, esc(CONTACT_PHONE)))
        else:
            note += "<p class=\"c trial\"><b>حسابك المجاني: انرفعت %d من %d حملات.</b> حملاتك تبقى شغالة ومراقبة.</p>" % (_u, FREE_LAUNCHES)
    ttl = "إيقاف/تشغيل حملة" if a.get("kind") == "campaign_status" else "رفع الحملة"
    if st == "failed" and a.get("kind") in ("tiktok_launch", "meta_launch", "snap_launch"):
        d = errdiag.diagnose(a.get("message"), res, a.get("kind"))
        plat = {"tiktok_launch": "tiktok", "meta_launch": "meta", "snap_launch": "snapchat"}[a["kind"]]; acct = str(a.get("ad_account") or "")
        pgb = ("<a href=\"/link/facebook-share?s=1&amp;page=%s\">🔗 اربط هذي الصفحة (%s)</a>" % (esc(d.get("page_id")), esc(d.get("page_id")))) if d.get("page_id") else ""
        again = {"edit": ("<a href=\"/account/%s/%s\">✏️ عدّل وحاول من جديد</a>" % (plat, esc(acct))) if re.fullmatch(r"[A-Za-z0-9_-]{5,40}", acct) else "", "plans": "<a href=\"/plans\">💎 الباقات</a>", "link": "<a href=\"/\">🔌 لوحة الحسابات</a>"}.get(d["action"], "") + pgb
        aid = str(a.get("action_id") or "")[:8]
        wa = "https://wa.me/%s?text=%s" % (SUPPORT_WA, urllib.parse.quote("السلام عليكم، فشلت عندي رفعة حملة (%s - رقم الرفعة %s). أريد مساعدة." % (d["title"], aid), safe=""))
        part = "<p class=\"m\"><b>تنبيه:</b> انخلق جزء من الحملة قبل الفشل (متوقف). افتح «حملاتي» أو منصة الإعلانات وأكملها أو احذفها؛ ما نحذف شي تلقائياً.</p>" if d["partial"] else ""
        plain = ""
        if d.get("plain_ok") and csrf and a.get("kind") == "tiktok_launch" and re.fullmatch(r"[0-9a-f-]{36}", str(a.get("action_id") or "")):      # v107: بدل التحويل التلقائي: العميل يوافق صراحةً
            plain = ("<form method=\"post\" action=\"/launch/plain\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"action_id\" value=\"%s\">"
                     "<button class=\"b yes\" type=\"submit\">🎞 ارفعها كفيديو عادي (بموافقتي)</button></form>" % (esc(csrf), esc(a["action_id"])))
            part += "<p class=\"m\"><b>خيار بموافقتك:</b> نرفع نفس الفيديو كفيديو عادي بدل منشور Spark (يخسر لايكات وتعليقات وإضافات المنشور الأصلي). ما يصير شي إلا إذا ضغطت الزر وراجعت البطاقة وأكدت. كودك ما انحذف ولا انغيّر.</p>"
        diag = ("<div class=\"c diag\"><h2>%s %s</h2><p><b>معناه:</b> %s</p><p><b>شنو تسوي:</b> %s</p>%s<div class=\"btns\">%s%s<a href=\"%s\" target=\"_blank\" rel=\"noopener noreferrer\">💬 تواصل مع الدعم</a></div></div>" % (
            d["icon"], esc(d["title"]), esc(d["why"]), esc(d["fix"]), part, plain, again, wa))
        tech = "<details><summary>تفاصيل تقنية (للدعم)</summary><p class=\"m\" dir=\"ltr\">%s</p>%s</details>" % (esc(a.get("message") or ""), ("<dl>%s</dl>" % det) if det else "")
        stline = "<p class=\"e\"><b>%s</b> — %s %s</p>" % (esc(ACT_STAT.get(st, st)), d["icon"], esc(d["title"]))
        body = ("<div class=\"c card\"><h1>%s</h1>%s%s<dl>%s</dl>%s<p><a href=\"/campaigns\">حملاتي</a> · <a href=\"/\">‹ رجوع للوحة</a></p></div>" % (ttl, stline, diag, rows, tech))
        return page(ttl, body).replace("<title>", refresh + "<title>", 1)
    body = ("<div class=\"c card\"><h1>%s</h1>%s%s%s<dl>%s</dl>%s<p><a href=\"/campaigns\">حملاتي</a> · <a href=\"/\">‹ رجوع للوحة</a></p></div>" % (ttl, stline, ("<dl>%s</dl>" % det) if det else "", note, rows, ctl))
    return page(ttl, body).replace("<title>", refresh + "<title>", 1)


def status_form(csrf, src, to, label):
    return "<form method=\"post\" action=\"/campaign/status\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"src\" value=\"%s\"><input type=\"hidden\" name=\"to\" value=\"%s\"><button class=\"%s\" type=\"submit\">%s</button></form>" % (esc(csrf), esc(src), esc(to), "no" if to == "pause" else "go", esc(label))


PLAT_AR = {"tiktok": "تيك توك", "meta": "فيسبوك/إنستغرام", "snapchat": "سناب شات"}


def campaigns_page(csrf, who, items, note=""):
    """«حملاتي»: كل حملات المستخدم المرفوعة من الموقع (آخر 90 يوم). الحالة الفعلية والصرف الحي عند المنصة؛ هنا آخر ما قرأه الحارس/آخر أمر. إيقاف فوري، تشغيل بتأكيد."""
    rows = []
    for c in items or []:
        if not isinstance(c, dict) or not re.fullmatch(r"[0-9a-f-]{36}", str(c.get("action_id") or "")): continue
        g = c.get("guard") or {}; lc = c.get("last_cmd") or {}; info = []
        if g.get("stopped"): info.append("⏸ أوقفها الحارس: %s" % (g.get("reason") or "حد الصرف"))
        elif g.get("spend_usd") is not None: info.append("آخر قراءة للحارس: صرف %s$ · نتائج %s" % (g.get("spend_usd"), g.get("results") if g.get("results") is not None else "؟"))
        if lc.get("status"):
            lab = "إيقاف" if lc.get("status") == "PAUSED" else "تشغيل"; stt = {"done": "تم", "failed": "فشل", "confirmed": "بالانتظار", "processing": "جاري"}.get(lc.get("state"), lc.get("state"))
            info.append("آخر أمر: %s (%s)" % (lab, stt))
        plat = c.get("platform"); extra = "" if plat != "tiktok" else " · الصرف الحي بصفحة الحساب"
        rows.append("<div class=\"c\"><h2>%s</h2><p class=\"m\">%s · حساب %s · %s%s</p>%s<div class=\"btns\">%s%s<a class=\"b neutral\" href=\"/action/%s\">تفاصيل الرفعة</a></div></div>" % (
            esc(c.get("name") or "حملة بلا اسم"), esc(PLAT_AR.get(plat, plat)), esc(c.get("ad_account")), esc(str(c.get("created_at") or "")[:10]), esc(extra),
            ("<p>%s</p>" % esc(" — ".join(info))) if info else "", status_form(csrf, c["action_id"], "pause", "⏸ إيقاف"), status_form(csrf, c["action_id"], "resume", "▶ تشغيل"), esc(c["action_id"])))
    empty = "<div class=\"c\"><h2>ما عندك حملات مرفوعة من الموقع بعد</h2><p class=\"m\">أول ما ترفع حملة من حسابك تظهر هنا مع أزرار الإيقاف والتشغيل. <a href=\"/\">ارجع للوحة</a></p></div>"
    body = ("<div class=\"c\"><h1>حملاتي</h1><p class=\"m\">الحملات اللي رفعتها من الموقع. «إيقاف» ينفّذ فوراً. «تشغيل» يطلب تأكيدك لأن الحملة بعدها تصرف. الحارس الذكي اختياري: يراقب فقط الحملات اللي فعّلته لها ويوقفها تلقائياً ويبلّغك بالمحادثة.</p>%s<p><a href=\"/\">‹ رجوع للوحة</a></p></div>%s"
            % (("<p class=\"e\">%s</p>" % esc(note)) if note else "", "".join(rows) or empty))
    return page("حملاتي", body)


ACTIVE_DAYS, DORMANT_DAYS = 3, 14      # نشط: دخل خلال 3 أيام | خامل: 4-14 يوم | غير نشط: أكثر من 14 يوم أو ما دخل أبداً


def _days_since(ts, now):
    """عدد الأيام من آخر دخول (ISO) لين الآن، أو None لو ما دخل/التاريخ غير مفهوم."""
    import datetime
    try:
        d = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
        return max(0, (now - d).total_seconds() / 86400.0)
    except Exception: return None



SUB_KIND_AR = {"renew": "تجديد 30 يوم", "suspend": "إيقاف", "resume": "تفعيل", "set_plan": "تغيير الباقة"}
SUB_CMD_ST = {"pending": "بالانتظار", "processing": "جاري التنفيذ", "done": "تم ✅", "failed": "فشل ❌"}
SUB_STATES = (("", "الكل"), ("active", "اشتراك ساري"), ("expiring", "ينتهي خلال 7 أيام"), ("expired", "منتهي"), ("suspended", "موقوف"), ("free", "مجاني"), ("noend", "بدون تاريخ"))
SUB_MSG = {"ok": ("o", "✅ انرسل الأمر. العامل ينفّذه خلال ثواني، حدّث الصفحة وشوف «آخر العمليات»."), "dup": ("m", "نفس الأمر بالانتظار أصلاً، لا تكرر."), "nf": ("e", "ما لقيت مستخدم بهذا الإيميل."),
           "bad": ("e", "أمر غير صالح."), "adm": ("e", "ما تقدر توقف مديراً أو نفسك."), "rate": ("e", "أوامر كثيرة، انتظر شوي."), "err": ("e", "تعذّر حالياً، حاول بعد قليل.")}


def sub_state(u, now):
    """حالة اشتراك المستخدم: (مفتاح، نص، صنف CSS، أيام متبقية أو None). الأيام من sub_ends_at (نسخة العرض اللي يكتبها التجديد)."""
    import datetime
    if u.get("status") == "disabled": return "suspended", "موقوف", "e", None
    if u.get("status") == "invited": return "invited", "مدعو (ما فعّل)", "m", None
    left = None
    try:
        d = datetime.datetime.fromisoformat(str(u.get("sub_ends_at")).replace("Z", "+00:00")) if u.get("sub_ends_at") else None
        if d is not None:
            if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
            left = (d - now).total_seconds() / 86400.0
    except Exception: left = None
    if left is None: return ("free", "مجاني", "m", None) if u.get("free") else ("noend", "مشترك (بدون تاريخ)", "m", None)
    if left < 0: return "expired", "منتهي منذ %d يوم" % int(-left), "e", left
    if left <= 7: return "expiring", "ينتهي بعد %d يوم" % max(0, int(-(-left // 1))), "e", left
    return "active", "ساري (%d يوم)" % int(-(-left // 1)), "o", left


LINK_PLATS = (("tiktok", "🎵 تيك توك"), ("meta", "🔵 فيسبوك"), ("snapchat", "👻 سناب"))


def link_info(links, email):
    """ربط المستخدم من web.admin_links: {'on': {plat: n}, 'all': {...}, 'l': {...}, 'state': 'ok'|'inactive'|'err'|'na'}. links=None (فشل القراءة) = na."""
    j = ((links or {}).get("users") or {}).get(str(email or "").lower()) if isinstance(links, dict) else None
    if not isinstance(j, dict): return {"state": "na", "on": {}, "all": {}, "l": {}}
    num = lambda k: int(j.get(k) or 0) if str(j.get(k) or 0).lstrip("-").isdigit() else 0
    st = "err" if j.get("err") else ("inactive" if j.get("inactive") else "ok")
    return {"state": st, "on": {p: num(p + "_on") for p, _ in LINK_PLATS}, "all": {p: num(p + "_all") for p, _ in LINK_PLATS}, "l": {p: num("l_" + p) for p, _ in LINK_PLATS}}


def link_cell(li, launches):
    """خلية «المنصات المربوطة»: شارات بعدد الحسابات المفعّلة لكل منصة + سطر «رفع حملات: نعم/لا»."""
    if li["state"] == "na": return "<span class=\"m\">—</span>"
    if li["state"] == "inactive": return "<span class=\"m\">لم يفعّل حسابه بعد</span>"
    if li["state"] == "err": return "<span class=\"m\">⚠️ تعذّرت قراءة الحسابات</span>"
    chips = []
    for p, lab in LINK_PLATS:
        on, al = li["on"][p], li["all"][p]
        txt = "%s %d" % (lab, on) + ((" من %d" % al) if al > on else "")
        chips.append("<span class=\"chip%s\" title=\"مربوط %d · مفعّل %d\">%s</span>" % (" ok" if on else "", al, on, esc(txt)))
    tot = sum(li["l"].values()) or (launches or 0)
    det = " ".join("%s%d" % (lab.split(" ")[0], n) for (p, lab), n in zip(LINK_PLATS, (li["l"][p] for p, _ in LINK_PLATS)) if n)
    return "<div style=\"display:flex;gap:4px;flex-wrap:wrap\">%s</div><span class=\"m\">%s</span>" % ("".join(chips), ("رفع حملات: نعم (%d%s)" % (tot, (": " + det) if det else "")) if tot else "رفع حملات: لا")


def admin_subs_section(subs, csrf="", flt=None, m="", now=None, links=None):
    """قسم «المشتركين وإدارة الاشتراك» بلوحة المالك: بطاقات إحصاء، فلاتر (بحث/باقة/حالة)، نموذج تجديد بالإيميل، جدول فيه أزرار (تجديد/إيقاف/تفعيل/باقة)، وآخر العمليات. كل القيم مهروبة."""
    import datetime
    now = now or datetime.datetime.now(datetime.timezone.utc); flt = flt or {}
    users = [u for u in (subs or {}).get("users") or [] if isinstance(u, dict)]; cmds = [c for c in (subs or {}).get("cmds") or [] if isinstance(c, dict)]
    rows_all = []
    for u in users:
        k, lab, cls, left = sub_state(u, now); rows_all.append((u, k, lab, cls, left))
    cnt = lambda f: sum(1 for r in rows_all if f(r))
    LI = {r[0].get("email"): link_info(links, r[0].get("email")) for r in rows_all}
    n_linked = sum(1 for li in LI.values() if li["state"] == "ok" and any(li["on"].values())); n_launched = sum(1 for r in rows_all if (r[0].get("launches") or 0) > 0)
    tier = lambda r: r[0].get("tier") if r[0].get("tier") in ("p1", "p2", "p3") else ""
    def tile(lab, v, href="", col="#fff"):
        inner = "<span style=\"font-size:.82rem;color:var(--mut)\">%s</span><b style=\"display:block;font-size:1.7rem;line-height:1.2;color:%s\">%s</b>" % (esc(lab), col, esc(v))
        st = "display:block;padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);text-decoration:none;color:inherit"
        return ("<a href=\"%s#subs\" style=\"%s\">%s</a>" % (esc(href), st, inner)) if href else ("<div style=\"%s\">%s</div>" % (st, inner))
    stats = ("<div style=\"display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0\">%s</div>" % "".join((
        tile("👥 المستخدمين", len(rows_all), "/admin"), tile("✅ اشتراك ساري", cnt(lambda r: r[1] == "active"), "/admin?st=active", "#86efac"), tile("⏳ ينتهي خلال 7 أيام", cnt(lambda r: r[1] == "expiring"), "/admin?st=expiring", "#fcd34d"),
        tile("⛔ منتهي", cnt(lambda r: r[1] == "expired"), "/admin?st=expired", "#fca5a5"), tile("⏸ موقوف", cnt(lambda r: r[1] == "suspended"), "/admin?st=suspended"), tile("🔗 ربطوا حساب", n_linked, "/admin?lk=linked", "#93c5fd"), tile("🚀 رفعوا حملة", n_launched, "/admin?lk=launched", "#86efac"), tile("🆓 مجاني", cnt(lambda r: r[1] == "free"), "/admin?st=free"),
        tile(PLAN_AR["p1"], cnt(lambda r: tier(r) == "p1"), "/admin?plan=1"), tile(PLAN_AR["p2"], cnt(lambda r: tier(r) == "p2"), "/admin?plan=2"), tile(PLAN_AR["p3"], cnt(lambda r: tier(r) == "p3"), "/admin?plan=3"))))
    q = str(flt.get("q") or "").strip().lower()[:60]; pf = str(flt.get("plan") or ""); sf = str(flt.get("st") or ""); lf = str(flt.get("lk") or "") if str(flt.get("lk") or "") in ("none", "linked", "nolaunch", "launched") else ""
    sel = []
    for u, k, lab, cls, left in rows_all:
        if q and q not in " ".join(str(u.get(x) or "") for x in ("email", "name", "phone")).lower(): continue
        if pf in ("1", "2", "3") and (u.get("tier") or "") != "p" + pf: continue
        if pf == "none" and (u.get("tier") or ""): continue
        if sf and k != sf: continue
        li = LI.get(u.get("email")) or {"state": "na", "on": {}}; lnk = li["state"] == "ok" and any(li["on"].values()); lch = (u.get("launches") or 0) > 0
        if lf == "none" and (lnk or li["state"] != "ok"): continue
        if lf == "linked" and not lnk: continue
        if lf == "nolaunch" and not (lnk and not lch): continue
        if lf == "launched" and not lch: continue
        sel.append((u, k, lab, cls, left))
    sel.sort(key=lambda r: (r[4] is None, r[4] if r[4] is not None else 0))      # الأقرب انتهاءً أول
    c = esc(csrf)
    def form(email, kind, arg, label, cls="g", extra=""):
        return ("<form method=\"post\" action=\"/admin/sub\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"email\" value=\"%s\"><input type=\"hidden\" name=\"kind\" value=\"%s\">"
                "<input type=\"hidden\" name=\"arg\" value=\"%s\"><button class=\"%s\"%s style=\"margin:0;padding:6px 12px;font-size:.82rem\">%s</button></form>" % (c, esc(email), kind, esc(arg), cls, extra, label))
    rows = []
    for u, k, lab, cls, left in sel[:200]:
        ph = str(u.get("phone") or ""); wa = re.sub(r"\D", "", ph); wa = ("964" + wa[1:]) if wa.startswith("07") and len(wa) == 11 else ""
        phl = ("<a href=\"https://wa.me/%s\" dir=\"ltr\">%s</a>" % (esc(wa), esc(ph))) if wa else esc(ph or "-")
        tr = PLAN_AR.get(u.get("tier"), "بدون باقة (كامل)"); end = str(u.get("sub_ends_at") or "")[:10] or "-"
        em = u.get("email") or ""; adm = bool(u.get("is_admin"))
        act = form(em, "renew", "", "تجديد +30 يوم", "") + (" " + (form(em, "resume", "", "تفعيل") if u.get("status") == "disabled" else ("" if adm else form(em, "suspend", "", "إيقاف"))))
        plansel = ("<form method=\"post\" action=\"/admin/sub\" class=\"inl\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"email\" value=\"%s\"><input type=\"hidden\" name=\"kind\" value=\"set_plan\">"
                   "<select name=\"arg\" style=\"width:auto;padding:6px 8px;font-size:.82rem;display:inline-block\">%s</select> <button class=\"g\" style=\"margin:0;padding:6px 12px;font-size:.82rem\">حفظ</button></form>" % (c, esc(em), "".join("<option value=\"%s\"%s>%s</option>" % (v, " selected" if (u.get("tier") or "none") == ("p" + v if v != "none" else "none") else "", l) for v, l in (("1", PLAN_AR["p1"]), ("2", PLAN_AR["p2"]), ("3", PLAN_AR["p3"]), ("none", "بدون باقة")))))
        if u.get("free") and not adm: plansel += "<span class=\"m\" style=\"display:block\">⏳ تجربة: حفظ الباقة يحوّله لمشترك 30 يوم</span>"
        rows.append("<tr><td>%s<br><span class=\"m\" dir=\"ltr\">%s</span></td><td>%s</td><td>%s</td><td><span class=\"chip%s\">%s</span><br><span class=\"m\" dir=\"ltr\">%s</span></td><td>%s</td><td>%s</td><td>%s</td><td>%s/%s · %s صفحات · %s طلبات</td><td><div style=\"display:flex;gap:6px;flex-wrap:wrap;align-items:center\">%s %s</div></td></tr>" % (
            esc(u.get("name") or "-"), esc(em), phl, esc(tr), {"o": " ok", "e": " off"}.get(cls, ""), esc(lab), esc(end), link_cell(LI.get(em) or {"state": "na", "on": {}}, u.get("launches")), esc(str(u.get("last_login_at") or "-")[:10]), esc("أدمن" if adm else {"active": "فعّال", "disabled": "موقوف", "invited": "مدعو"}.get(u.get("status"), u.get("status"))), esc(u.get("launches") or 0), esc(u.get("failed") or 0), esc(u.get("pages") or 0), esc(u.get("orders") or 0), act, plansel))
    table = ("<div style=\"overflow-x:auto\"><table style=\"width:100%%;border-collapse:collapse;font-size:.85rem\"><thead><tr><th>العميل</th><th>الهاتف</th><th>الباقة</th><th>الاشتراك</th><th>المنصات المربوطة</th><th>آخر دخول</th><th>الحساب</th><th>رفع (تم/فشل) · صفحات · طلبات</th><th>إجراءات</th></tr></thead><tbody>%s</tbody></table></div>" % "".join(rows)) if rows else "<p class=\"m\">ما في نتائج بهذا الفلتر.</p>"
    fo = lambda cur, items: "".join("<option value=\"%s\"%s>%s</option>" % (esc(v), " selected" if v == cur else "", esc(l)) for v, l in items)
    filt = ("<form method=\"get\" action=\"/admin\" class=\"inl\"><input name=\"q\" value=\"%s\" placeholder=\"بحث: اسم / إيميل / هاتف\" maxlength=\"60\" style=\"width:240px;display:inline-block\"> <select name=\"plan\" style=\"width:auto;display:inline-block\">%s</select> <select name=\"st\" style=\"width:auto;display:inline-block\">%s</select> <select name=\"lk\" style=\"width:auto;display:inline-block\">%s</select> <button class=\"g\">فلترة</button> <a class=\"b g\" href=\"/admin#subs\">مسح</a></form>"
            % (esc(q), fo(pf, (("", "كل الباقات"), ("1", PLAN_AR["p1"]), ("2", PLAN_AR["p2"]), ("3", PLAN_AR["p3"]), ("none", "بدون باقة"))), fo(sf, SUB_STATES), fo(lf, (("", "كل الربط"), ("none", "ما ربط شي"), ("linked", "ربط حساب"), ("nolaunch", "ربط ولا رفع حملة"), ("launched", "رفع حملات")))))
    quick = ("<form method=\"post\" action=\"/admin/sub\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"kind\" value=\"renew\"><label>تجديد اشتراك بالإيميل (+30 يوم من نهاية اشتراكه الحالي)</label>"
             "<input name=\"email\" type=\"email\" dir=\"ltr\" required placeholder=\"client@example.com\" maxlength=\"120\"><label>الباقة (اختياري: نفس باقته الحالية)</label><select name=\"arg\"><option value=\"\">نفس الباقة</option><option value=\"1\">%s</option><option value=\"2\">%s</option><option value=\"3\">%s</option></select><button>تجديد شهر</button></form>" % (c, PLAN_AR["p1"], PLAN_AR["p2"], PLAN_AR["p3"])) if csrf else ""
    mm = SUB_MSG.get(m); note = ("<p class=\"%s\">%s</p>" % mm) if mm else ""
    hist = "".join("<tr><td>%s</td><td dir=\"ltr\">%s</td><td>%s%s</td><td>%s</td><td>%s</td></tr>" % (esc(str(x.get("created_at") or "")[:16].replace("T", " ")), esc(x.get("email")), esc(SUB_KIND_AR.get(x.get("kind"), x.get("kind"))), (" ← " + esc(x.get("arg"))) if x.get("arg") else "", esc(SUB_CMD_ST.get(x.get("status"), x.get("status"))), esc(x.get("message") or "")) for x in cmds)
    histb = ("<h3>آخر العمليات</h3><div style=\"overflow-x:auto\"><table style=\"width:100%%;border-collapse:collapse;font-size:.85rem\"><thead><tr><th>الوقت (UTC)</th><th>الإيميل</th><th>العملية</th><th>الحالة</th><th>النتيجة</th></tr></thead><tbody>%s</tbody></table></div>" % hist) if hist else ""
    return ("<div class=\"c\" id=\"subs\"><h1>👥 المشتركين وإدارة الاشتراك</h1><p class=\"m\">التجديد يمدّد 30 يوم (ويحوّل التجربة لمشترك). الإيقاف يمنع الدخول والرفع فوراً؛ حملاته الجارية يبقى حارس الصرف يراقبها. التغيير ينفّذه العامل خلال ثواني. «نهاية الاشتراك» تظهر للتجديدات من هذي اللوحة (القديمة: بدون تاريخ لحد أول تجديد).</p>%s</div>%s<div class=\"c\">%s</div><div class=\"c\"><h2>قائمة المشتركين (%d من %d)</h2>%s%s%s</div>"
            % (note, stats, quick, len(sel), len(rows_all), filt, table, histb))



def _fold(title, inner, count=None, open_=False):
    """قسم قابل للفتح بصفحة المالك (details/summary بدون JS). فاضي = ما نعرضه."""
    if not inner: return ""
    return "<details class=\"fold\"%s><summary><span>%s</span>%s</summary><div class=\"fb\">%s</div></details>" % (" open" if open_ else "", esc(title), ("<em>%s</em>" % esc(count)) if count is not None else "", inner)


def admin_page(ov, now=None, fb_business_set=True, usage=None, obj_enabled=frozenset(), review=None, notes=None, csrf="", sent="", biz_id="", subs=None, flt=None, subm="", links=None, extra="", alerts=""):
    """نظرة المالك (مدير فقط): أرقام عامة + المستخدمون بثلاث فئات حسب آخر دخول: نشطين / خاملين / غير نشطين. كل القيم مهروبة. للقراءة فقط."""
    import datetime
    now = now or datetime.datetime.now(datetime.timezone.utc)
    t = (ov or {}).get("totals") or {}
    box = lambda lab, v: "<div class=\"c\"><h2>%s</h2><p><b>%s</b></p></div>" % (esc(lab), esc(v if v is not None else "؟"))
    users = [u for u in (ov or {}).get("users") or [] if isinstance(u, dict)]
    seg = {"act": [], "dor": [], "ina": []}
    for u in users:
        d = _days_since(u.get("last_login_at"), now); u["_d"] = d
        seg["ina" if d is None or d > DORMANT_DAYS else "dor" if d > ACTIVE_DAYS else "act"].append(u)
    for k in seg: seg[k].sort(key=lambda u: (u["_d"] is None, u["_d"] or 0))
    def tbl(us, title, hint, cls):
        rows = []
        for u in us:
            ph = str(u.get("phone") or ""); wa = re.sub(r"\D", "", ph); wa = ("964" + wa[1:]) if wa.startswith("07") and len(wa) == 11 else ""
            phl = ("<a href=\"https://wa.me/%s\" dir=\"ltr\">%s</a>" % (esc(wa), esc(ph))) if wa else esc(ph or "-")
            d = u["_d"]; ago = "ما دخل أبداً" if d is None else ("اليوم" if d < 1 else "قبل %d يوم" % int(d))
            rows.append("<tr><td>%s</td><td dir=\"ltr\">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s/%s</td><td>%s</td><td>%s</td></tr>" % (
                esc(u.get("name") or "-"), esc(u.get("email")), phl, esc(u.get("status")), esc(str(u.get("trial_ends_at") or ("مجاني (حملة وحدة)" if u.get("free") else "مشترك"))[:10]), esc(u.get("launches") or 0), esc(u.get("failed") or 0), esc(u.get("guard_stops") or 0), esc(ago)))
        body = ("<div style=\"overflow-x:auto\"><table style=\"width:100%%;border-collapse:collapse;font-size:.85rem\"><thead><tr><th>الاسم</th><th>الإيميل</th><th>الهاتف</th><th>الحالة</th><th>نهاية التجربة</th><th>رفعات (نجح/فشل)</th><th>إيقافات الحارس</th><th>آخر دخول</th></tr></thead><tbody>%s</tbody></table></div>" % "".join(rows)) if rows else "<p class=\"m\">ما في أحد بهذي الفئة.</p>"
        return "<div class=\"c seg-%s\"><h2>%s (%d)</h2><p class=\"m\">%s</p>%s</div>" % (cls, esc(title), len(us), esc(hint), body)
    fw = []
    for w in (ov or {}).get("fb_waiting") or []:
        if not isinstance(w, dict): continue
        ph = str(w.get("phone") or ""); wa = re.sub(r"\D", "", ph); wa = ("964" + wa[1:]) if wa.startswith("07") and len(wa) == 11 else ""
        txt = ("هلا %s 👋 لربط حسابك الإعلاني بفيسبوك لازم تكمل المشاركة من عندك: إعدادات الأعمال ← المستخدمون ← الشركاء ← إضافة ← الصق رقم الشريك%s ← اختار الحساب الإعلاني بصلاحية تحكم كامل ← حفظ. أول ما تخلص ينربط حسابك لحاله بدون ما تنتظر موافقة." % (str(w.get("name") or "")[:30], (" (%s)" % biz_id) if biz_id else ""))
        fw.append("<li><b>%s</b> · <span dir=\"ltr\">%s</span> · حساب <span dir=\"ltr\">%s</span> · %s</li>" % (esc(w.get("name") or w.get("email")), esc(w.get("email")), esc(w.get("account")), ("<a href=\"https://wa.me/%s?text=%s\" dir=\"ltr\" target=\"_blank\" rel=\"noopener noreferrer\">%s ✉ رسالة جاهزة</a>" % (esc(wa), urllib.parse.quote(txt), esc(ph))) if wa else esc(ph or "بدون رقم")))
    fwb = ("<div class=\"c seg-fbw\"><h2>🔗 فيسبوك: بانتظار العميل (%d) — ما عليك موافقة</h2><p class=\"m\">عملاء أرسلوا رقم حسابهم والحساب لسا ما ظهر عندنا. ميتا ما تطلب قبول منك ولا أنت توافق على شي: العميل لازم يكمل المشاركة (إعدادات الأعمال ← المستخدمون ← الشركاء ← إضافة ← رقم الشريك، بصلاحية تحكم كامل). أول ما يظهر ينربط لحاله؛ إذا طالت كلّمه بواتساب.</p><ul>%s</ul></div>" % (len(fw), "".join(fw))) if fw else ""
    nobid = "" if fb_business_set else "<div class=\"c\"><p class=\"e\"><b>⚠️ رقم الشريك لربط فيسبوك غير مضبوط:</b> العملاء لن يقدروا يكملون ربط فيسبوك. شغّل بالسيرفر: <code dir=\"ltr\">cd /opt/central &amp;&amp; python3 ops/web-portal.py fb-agency-business --id رقم_إدارة_الأعمال</code> (الرقم الحقيقي من إعدادات الأعمال ← معلومات الأعمال).</p></div>"
    tile = lambda lab, v: "<div><b>%s</b><span>%s</span></div>" % (esc(v if v is not None else "؟"), esc(lab))
    stats = "<div class=\"ast\">%s</div>" % "".join((tile("🟢 نشطين", len(seg["act"])), tile("🟡 خاملين", len(seg["dor"])), tile("🔴 غير نشطين", len(seg["ina"])), tile("تسجيلات 7 أيام", t.get("signups_7d")), tile("رفعات ناجحة 7 أيام", t.get("launches_7d")), tile("رفعات فاشلة 7 أيام", t.get("failed_7d"))))
    tools = "<div class=\"c\"><a class=\"b\" href=\"/admin/pages\">📄 مراجعة صفحات الهبوط</a> <a class=\"b\" href=\"/admin/growth\">📈 مركز النمو</a></div>"
    ugrp = (_fold("🟢 نشطين", tbl(seg["act"], "🟢 نشطين", "دخلوا الموقع خلال آخر %d أيام (يستعملونه شبه يومياً)." % ACTIVE_DAYS, "act"), len(seg["act"]))
            + _fold("🟡 خاملين", tbl(seg["dor"], "🟡 خاملين", "آخر دخول قبل %d إلى %d يوم (يفتحونه مرة بالأسبوع تقريباً): كلمهم قبل ما يبرد." % (ACTIVE_DAYS + 1, DORMANT_DAYS), "dor"), len(seg["dor"]))
            + _fold("🔴 غير نشطين", tbl(seg["ina"], "🔴 غير نشطين", "أكثر من %d يوم بدون دخول، أو ما دخلوا أبداً." % DORMANT_DAYS, "ina"), len(seg["ina"])))
    ex = [("🧩 أقسام أخرى", extra)] if isinstance(extra, str) and extra else [x for x in (extra or []) if isinstance(x, (tuple, list)) and len(x) == 2]
    filt = bool(subm) or any((flt or {}).get(k) for k in ("q", "plan", "st", "lk"))
    folds = (_fold("👥 المستخدمون — إيميلات وأرقام", ugrp, len(users)) + _fold("💳 المشتركين وإدارة الاشتراك", admin_subs_section(subs, csrf, flt, subm, now, links), None, filt)
             + _fold("📨 أرسل تذكير لعميل", admin_message_form(users, csrf, sent, biz_id), None, bool(sent)) + "".join(_fold(t_, h_) for t_, h_ in ex)
             + _fold("🎯 أهداف الحملات", objectives_admin(usage, obj_enabled)) + _fold("🤖 الموظف الذكي", employee_admin(review, notes, csrf)))
    return page("لوحة المالك", "<div class=\"c\"><h1>لوحة المالك</h1><p class=\"m\">اضغط على أي قسم يفتح، واضغط مرة ثانية تسكّره. التصنيف حسب آخر تسجيل دخول. الأرقام للتواصل والمتابعة، ما تظهر لأي عميل ثاني. <a href=\"/\">‹ رجوع</a></p></div>"
                + stats + tools + nobid + fwb + (alerts or "") + folds)


def admin_templates(biz_id=""):
    """قوالب رسائل المالك الجاهزة (مفتاح ← (عنوان، نص)). نص مخصّص بالنموذج يتغلّب على القالب."""
    bz = biz_id if re.fullmatch(r"[0-9]{5,25}", str(biz_id or "")) else "الرقم المكتوب بصفحة «ربط فيسبوك بالمشاركة»"
    return {
        "fb_share": ("تذكير: شارك حساب فيسبوك معنا", "أهلاً 👋 طلب ربط فيسبوك الخاص بك لسا ما اكتمل: الحساب ما ظهر عندنا مشارك معنا.\n\nللإكمال (دقيقتين):\n1) افتح فيسبوك ← إعدادات الأعمال ← المستخدمون ← الشركاء ← إضافة.\n2) اكتب رقم الشريك: %s\n3) شارك الحساب الإعلاني والصفحة بصلاحية «تحكم كامل» واحفظ.\n4) ارجع هنا وأعد طلب الربط من صفحة «ربط فيسبوك بالمشاركة».\n\nإذا ما عندك إعدادات أعمال: أنشئ بزنس مجاني من business.facebook.com وأضف حسابك الإعلاني والصفحة له، وبعدها شاركه بنفس الطريقة. أي مشكلة كلمنا واتساب %s." % (bz, CONTACT_PHONE)),
        "tiktok_link": ("تذكير: اربط حساب تيك توك", "أهلاً 👋 لسا ما ربطت حساب تيك توك. من اللوحة اضغط «اربط تيك توك»، سجّل بحسابك ووافق على الصلاحيات، وبعدها تقدر ترفع حملتك الأولى. أي مشكلة كلمنا واتساب %s." % CONTACT_PHONE),
        "first_launch": ("تذكير: ارفع حملتك الأولى", "أهلاً 👋 حساباتك مربوطة وجاهزة. افتح «ابدأ حملة» ← اختار المنصة والحساب وعبّي الميزانية ورابط المنشور، وراجع بطاقة المراجعة وأكّد. أول حملة مجاناً. إذا تحتاج مساعدة كلمنا واتساب %s." % CONTACT_PHONE),
        "subscribe": ("تذكير: الاشتراك", "أهلاً 👋 استعملت حملتك المجانية. لرفع حملات إضافية اشترك أو تواصل معنا عبر واتساب %s. حملتك الحالية تبقى شغالة ومراقبة." % CONTACT_PHONE),
    }


def admin_message_form(users, csrf="", sent="", biz_id=""):
    """«أرسل تذكير لعميل»: تختار العميل + قالب جاهز (أو نص مخصّص يتغلّب عليه) ← يوصله بمحادثة الموظف الذكي (تنبيه أحمر). للمدير فقط (POST /admin/message + قاعدة البيانات)."""
    if not csrf: return ""
    opts = "".join("<option value=\"%s\">%s — %s</option>" % (esc(u.get("email")), esc(u.get("name") or "-"), esc(u.get("email"))) for u in users if isinstance(u, dict) and u.get("email") and u.get("status") == "active")
    tp = "".join("<option value=\"%s\">%s</option>" % (esc(k), esc(v[0])) for k, v in admin_templates(biz_id).items())
    note = {"ok": "<p class=\"o\">✅ انرسلت الرسالة لمحادثة العميل.</p>", "bad": "<p class=\"e\">ما انرسلت: اختار عميل واكتب نص (5 أحرف فأكثر) أو اختار قالب.</p>", "err": "<p class=\"e\">تعذّر الإرسال هسه. حاول بعد قليل.</p>"}.get(sent, "")
    return ("<div class=\"c\" id=\"msg\"><h2>📨 أرسل تذكير لعميل</h2><p class=\"m\">تظهر الرسالة بمحادثة «الموظف الذكي» عند العميل مع نقطة حمراء. اختار قالب جاهز، أو اكتب نص خاص (إذا كتبت نص يُرسل هو بدل القالب).</p>%s"
            "<form method=\"post\" action=\"/admin/message\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><label>العميل</label><select name=\"email\" required><option value=\"\">— اختار —</option>%s</select>"
            "<label>القالب</label><select name=\"template\">%s</select><label>نص خاص (اختياري، حتى 1500 حرف)</label><textarea name=\"body\" maxlength=\"1500\" rows=\"4\"></textarea><button>أرسل</button></form></div>" % (note, esc(csrf), opts, tp))


def objectives_admin(usage, enabled=frozenset()):
    """قسم «أهداف الحملات» بصفحة المالك: كل الأهداف × المنصات (الحالة + ترجمة المنصة + التحسين/الحدث) + استعمال كل هدف. للقراءة فقط (التعديل بالكود/الأمر objectives-enable)."""
    use = {}
    for r in usage or []:
        if isinstance(r, dict): use[(str(r.get("unified")), str(r.get("platform")))] = r
    chip = {objectives.READY: "ok", objectives.LIMITED: "", objectives.HIDDEN: "", objectives.UNSUPPORTED: "off"}
    rows = []
    for u in objectives.ORDER:
        tds = []
        for p in objectives.PLATFORMS:
            c = objectives.cell(p, u); st = objectives.effective_status(p, u, enabled); n = use.get((u, p))
            det = ("%s · %s%s" % (c["platform_objective"], c["optimization"], (" · " + c["event"]) if c["event"] else "")) if c["key"] else c["reason"]
            tds.append("<td><span class=\"chip %s\">%s</span><div class=\"m\" style=\"font-size:.75rem\">%s</div>%s</td>" % (chip.get(st, ""), esc(objectives.STATUS_AR.get(st, st)), esc(det), ("<div class=\"m\">استعمال: %d (نجح %d)</div>" % (int(n.get("total") or 0), int(n.get("done") or 0))) if n else ""))
        i = objectives.INFO[u]
        rows.append("<tr><td><b>%s %s</b><div class=\"m\">%s</div></td>%s</tr>" % (esc(i["icon"]), esc(i["ar"]), esc(u), "".join(tds)))
    legacy = [r for r in usage or [] if isinstance(r, dict) and r.get("unified") == "legacy"]
    leg = ("<p class=\"m\">حملات قديمة بدون هدف موحد مسجّل: %s.</p>" % esc("، ".join("%s %d" % (objectives.PLAT_AR.get(str(r.get("platform")), r.get("platform")), int(r.get("total") or 0)) for r in legacy))) if legacy else ""
    return ("<div class=\"c\"><h2>🎯 أهداف الحملات</h2><p class=\"m\">المصدر: كتالوج واحد (service/objectives.py) · آخر تحديث %s. للقراءة فقط: تفعيل هدف «مخفي» بعد اختباره يتم بالأمر <code dir=\"ltr\">ops/web-portal.py objectives-enable</code>.</p>"
            "<div style=\"overflow-x:auto\"><table style=\"width:100%%;border-collapse:collapse;font-size:.85rem\"><thead><tr><th>الهدف</th>%s</tr></thead><tbody>%s</tbody></table></div>%s</div>" % (
                esc(objectives.CATALOG_UPDATED), "".join("<th>%s</th>" % esc(objectives.PLAT_AR[p]) for p in objectives.PLATFORMS), "".join(rows), leg))


_LAUNCH_PATH = {"tiktok": "/account/tiktok/%s", "meta": "/account/meta/%s", "snapchat": "/account/snapchat/%s"}
_LAUNCH_LINK = {"tiktok": "/link/tiktok", "meta": "/link/facebook", "snapchat": "/link/snapchat"}
_PQ = {"tiktok": "tiktok", "meta": "meta", "snapchat": "snapchat"}


def launch_accounts_by_platform(accounts):
    return {p: [a for a in accounts if a.get("platform") == p and a.get("enabled", True) and re.fullmatch(r"[A-Za-z0-9_-]{5,60}", str(a.get("external_id") or ""))] for p in objectives.PLATFORMS}


def launch_steps(n):
    labs = ("١ المنصة", "٢ الحساب", "٣ الحملة")
    return "<p class=\"m\" style=\"display:flex;gap:10px;flex-wrap:wrap\">%s</p>" % " ← ".join(("<b style=\"color:#fff\">%s</b>" if k == n else "%s") % esc(l) for k, l in enumerate(labs, 1))


PLAT_BLOCKED = {"meta": "حسابك بفيسبوك مربوط وظاهر عندنا، لكن ميتا ترفض إنشاء الحملات عليه (صلاحية «إدارة الحملات» ناقصة)، فالرفع على فيسبوك/إنستغرام موقوف مؤقتاً. تيك توك ما يتأثر.",
                "tiktok": "تيك توك موقوف مؤقتاً عندك: ربط الحساب يحتاج مراجعة. فيسبوك وسناب ما يتأثران.",
                "snapchat": "سناب شات موقوف مؤقتاً عندك: ربط الحساب يحتاج مراجعة. باقي المنصات ما تتأثر."}


def blocked_note(plat):
    """سطر شرح عندما تكون المنصة مغلقة للمستخدم (features.<plat>=false) + رابط الدعم؛ يستعمل بالمنتقي وبرفض الإرسال."""
    return "%s <a href=\"%s\" target=\"_blank\" rel=\"noopener noreferrer\">كلّم الدعم</a> حتى نرجّعها بعد ما نتأكد من الربط." % (esc(PLAT_BLOCKED.get(plat, "المنصة موقوفة مؤقتاً عندك.")), "https://wa.me/" + SUPPORT_WA)


def blocked_page(plat):
    return page("المنصة موقوفة مؤقتاً", "<div class=\"c\"><h1>%s موقوف مؤقتاً</h1><p>%s</p><p class=\"m\">ما انخلق شي ولا انصرف شي.</p><p><a href=\"/launch\">‹ رجوع لاختيار منصة ثانية</a></p></div>" % (esc(PLAT.get(plat, "المنصة")), blocked_note(plat)))


def launch_platforms_page(accounts, flags=None):
    """«ابدأ حملة» الخطوة 1: اختر المنصة فقط (3 بطاقات). الباقي (الحساب ثم الهدف) بالخطوات التالية."""
    by = launch_accounts_by_platform(accounts); cards = []; flags = flags if isinstance(flags, dict) else {}
    for p in objectives.PLATFORMS:
        n = len(by[p]); logo = LOGO.get({"meta": "meta", "snapchat": "snapchat", "tiktok": "tiktok"}[p], "")
        if flags.get(p) is False:      # v129: منصة مغلقة لهذا العميل (عزل الحارس/المراجعة): نوضح السبب من البداية بدل فشل الرفعة بآخر المعالج
            cards.append("<div class=\"row\" style=\"opacity:.85;cursor:default\">%s<div class=\"nm\"><b>%s</b><small>🔒 موقوف مؤقتاً</small><small style=\"white-space:normal;display:block;margin-top:4px\">%s</small></div></div>" % (logo, esc(objectives.PLAT_AR[p]), blocked_note(p)))
        elif p == "snapchat" and plan_of().get("snapchat") is False:
            cards.append("<a class=\"row\" href=\"/plans\" style=\"opacity:.65\">%s<div class=\"nm\"><b>%s</b><small>🔒 غير مشمول بباقتك</small></div><span class=\"go\">ترقية ‹</span></a>" % (logo, esc(objectives.PLAT_AR[p])))
        elif n: cards.append("<a class=\"row\" href=\"/launch?p=%s\">%s<div class=\"nm\"><b>%s</b><small>%d %s</small></div><span class=\"go\">اختر ‹</span></a>" % (_PQ[p], logo, esc(objectives.PLAT_AR[p]), n, "حساب" if n == 1 else "حسابات"))
        else: cards.append("<a class=\"row\" href=\"%s\" style=\"opacity:.7\">%s<div class=\"nm\"><b>%s</b><small>ما عندك حساب مربوط</small></div><span class=\"go\">اربط حسابك ‹</span></a>" % (_LAUNCH_LINK[p], logo, esc(objectives.PLAT_AR[p])))
    return page("ابدأ حملة", "<div class=\"c\">%s<h1>على أي منصة تريد تعلن؟</h1>%s<p><a href=\"/\">‹ رجوع</a></p></div>" % (launch_steps(1), "".join(cards)))


def launch_accounts_page(plat, accounts):
    """الخطوة 2: حسابات المنصة المختارة (بطاقات كبيرة)؛ الضغط يفتح نموذج الحملة."""
    acc = launch_accounts_by_platform(accounts).get(plat) or []; logo = LOGO.get(plat, "")
    rows = "".join("<a class=\"row\" href=\"%s\">%s<div class=\"nm\"><b>%s</b><small>%s</small></div><span class=\"chip\">%s</span><span class=\"go\">اختر ‹</span></a>" % (
        esc(_LAUNCH_PATH[plat] % a["external_id"]), logo, esc(str(a.get("name") or a["external_id"])[:40]), esc(a["external_id"]), esc(a.get("currency") or "-")) for a in acc[:40])
    return page("اختر الحساب", "<div class=\"c\">%s<h1>%s: اختر الحساب</h1>%s<p><a href=\"/launch\">‹ رجوع للمنصات</a></p></div>" % (launch_steps(2), esc(objectives.PLAT_AR[plat]), rows or "<p class=\"m\">ما عندك حساب مربوط بهالمنصة.</p>"))


def employee_admin(review, notes, csrf=""):
    """«الموظف الذكي» بصفحة المالك: ملخص المراجعات والاقتراحات + «تعليم الموظف» (ملاحظات/نصائح بصياغتك تُمرَّر للذكاء الاصطناعي، تؤثر على الصياغة فقط)."""
    rv = review if isinstance(review, dict) else {}; pr = rv.get("proposals") if isinstance(rv.get("proposals"), dict) else {}
    lab = {"open": "مفتوحة", "accepted": "قُبلت", "declined": "رُفضت", "done": "نُفّذت", "failed": "فشلت", "expired": "انتهت"}
    stats = "، ".join("%s: %d" % (lab.get(k, esc(k)), int(v)) for k, v in sorted(pr.items())) or "لا اقتراحات بعد"
    rows = []
    for n in notes or []:
        if not isinstance(n, dict): continue
        on = bool(n.get("active"))
        rows.append("<li style=\"margin:.6rem 0;opacity:%s\"><b>%s</b> <span class=\"m\">%s</span><div>%s</div><form method=\"post\" action=\"/admin/note/off\" style=\"display:inline\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"id\" value=\"%d\"><input type=\"hidden\" name=\"to\" value=\"%s\"><button class=\"g\">%s</button></form></li>" % (
            "1" if on else ".5", esc(n.get("title")), esc(n.get("tags") or ""), esc(n.get("body")), esc(csrf), int(n.get("id") or 0), "0" if on else "1", "تعطيل" if on else "تفعيل"))
    form = ("<form method=\"post\" action=\"/admin/note\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><label>العنوان (قصير)</label><input name=\"title\" maxlength=\"80\" required placeholder=\"مثال: مرحلة التعلّم\">"
            "<label>النصيحة/الشرح (بصياغتك، حتى 600 حرف)</label><textarea name=\"body\" maxlength=\"600\" rows=\"4\" required placeholder=\"مثال: أول 24 ساعة الحملة تتعلّم، لا تغيّر الجمهور بسرعة…\"></textarea>"
            "<label>كلمات مفتاحية (اختياري، تساعد الموظف يلقى الملاحظة المناسبة)</label><input name=\"tags\" maxlength=\"120\" placeholder=\"تعلم نتائج ضعيفة\"><button>أضف للموظف</button></form>" % esc(csrf)) if csrf else ""
    return ("<div class=\"c\" id=\"notes\"><h2>🤖 الموظف الذكي</h2><p class=\"m\">مراجعة كل ساعة لكل عميل عنده حملات (حكم + اقتراحات). آخر 30 يوم: %s. مستخدمون راجعهم آخر ساعتين: %d.</p>"
            "<h3>تعليم الموظف</h3><p class=\"m\">اكتب هنا شرحك ونصائحك (شنو يقول للعميل بكل موقف). الموظف يستعملها بصياغته لما العميل يسأل عن موضوع قريب منها. ما تغيّر شي بتنفيذ الحملات.</p>%s<ul style=\"list-style:none;padding:0\">%s</ul></div>" % (
                stats, int(rv.get("reviewed_users") or 0), form, "".join(rows) or "<li class=\"m\">ما أضفت ملاحظات بعد.</li>"))


def status_confirm_page(csrf, name, plat, action_id, token):
    body = ("<div class=\"c card\"><h1>تأكيد تشغيل الحملة</h1><dl><dt>الحملة</dt><dd>%s</dd><dt>المنصة</dt><dd>%s</dd></dl>"
            "<div class=\"warn\">⚠️ بعد «تأكيد التشغيل» تشتغل الحملة وتصرف من رصيد حسابك ضمن ميزانيتها. %s</div>"
            "<div class=\"btns\"><form method=\"post\" action=\"/launch/confirm\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"action_id\" value=\"%s\"><input type=\"hidden\" name=\"token\" value=\"%s\"><button>تأكيد التشغيل</button></form><a href=\"/campaigns\">إلغاء</a></div>"
            "<p class=\"m\">المراجعة صالحة 15 دقيقة.</p></div>" % (esc(name or "حملة"), esc(PLAT_AR.get(plat, plat)), esc("سناب: يفعّل الحملة والمجموعة والإعلان." if plat == "snapchat" else "حارس الصرف يراقبها من جديد."), esc(csrf), esc(action_id), esc(token)))
    return page("تأكيد التشغيل", body)


# ---------- الموظف الذكي: زر دائري عائم + لوحة محادثة (CSS فقط: الفتح بـ#assistant) ----------
BOT = ("<svg viewBox=\"0 0 24 24\" role=\"img\" aria-label=\"الموظف الذكي\"><rect x=\"4\" y=\"7\" width=\"16\" height=\"12\" rx=\"4\" fill=\"#fff\"/><circle cx=\"9.2\" cy=\"13\" r=\"1.7\" fill=\"#7c3aed\"/><circle cx=\"14.8\" cy=\"13\" r=\"1.7\" fill=\"#ff3d8b\"/>"
       "<rect x=\"11\" y=\"3.2\" width=\"2\" height=\"3.4\" rx=\"1\" fill=\"#fff\"/><circle cx=\"12\" cy=\"3\" r=\"1.4\" fill=\"#ff7ab6\"/><rect x=\"2\" y=\"11\" width=\"2\" height=\"4\" rx=\"1\" fill=\"#fff\"/><rect x=\"20\" y=\"11\" width=\"2\" height=\"4\" rx=\"1\" fill=\"#fff\"/></svg>")


def _bidi(t):
    """أرقام/مبالغ بسياق عربي (≈$25.72) تنعكس بالعرض؛ نعزلها بعلامات اتجاه Unicode (LRI/PDI) بدون تغيير النص."""
    return re.sub(r"(≈\s?\$?[0-9][0-9,\.]*|\$[0-9][0-9,\.]*)", lambda m: "\u2066" + m.group(1) + "\u2069", t)


def _say_form(csrf, text, cls, label, ic):
    """زر يرسل نصاً جاهزاً عبر نفس نموذج الدردشة (/assistant/send) = نفس كتابته بإيدك؛ المنطق ما يتغير."""
    return ("<form method=\"post\" action=\"/assistant/send\" class=\"say\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"text\" value=\"%s\"><button class=\"%s\" type=\"submit\">%s<span>%s</span></button></form>"
            % (esc(csrf), esc(text), cls, ui.icon(ic), esc(label)))


def _rc_acts(rc, csrf):
    try: n = int(rc.get("seq"))
    except (TypeError, ValueError): return ""
    if not (1 <= n <= 999): return ""
    v = str(rc.get("v"))
    if v == "weak": return "<div class=\"acts\">%s%s%s</div>" % (_say_form(csrf, "تبديل %d" % n, "yes", "تبديل", "sparkles"), _say_form(csrf, "طفّي %d" % n, "no", "طفّي", "x"), _say_form(csrf, "خليها %d" % n, "neutral", "خليها", "check"))
    if v == "strong": return "<div class=\"acts\">%s</div>" % _say_form(csrf, "كرر %d" % n, "yes", "كرر الحملة", "rocket")
    return ""


CARD_KEYS = ("الحساب", "الهدف", "الميزانية الإجمالية", "المدة", "الدول", "العمر", "الجنس", "الجمهور", "التفاصيل", "أكواد Spark", "المنصة", "الاسم", "اللغة", "أماكن العرض", "الصفحة", "الاهتمامات", "نوع الحملة",
             "المنشور", "الفيديو", "العنوان", "بعد التأكيد", "البداية", "النهاية", "وقت التشغيل", "وقت الإيقاف", "التشغيل", "الإيقاف")
CARD_WIDE = ("التفاصيل", "أكواد Spark", "بعد التأكيد", "الاهتمامات", "المنشور", "الفيديو", "الجمهور", "الصفحة", "العنوان")


def _card_plat(rows):
    t = " ".join(str(v) for _, v in rows)
    for kw, lg in (("تيك", "tiktok"), ("سناب", "snapchat"), ("انستغرام", "instagram"), ("إنستغرام", "instagram"), ("فيس", "meta")):
        if kw in t: return lg
    return ""


def _review_card(pay, csrf):
    """بطاقة مراجعة منظمة: رأس (شعار المنصة + عنوان + حالة)، أهم المعلومات بارزة والثانوية أهدأ، وأزرار تأكيد (نفس /launch/confirm) وإلغاء (يرسل «إلغاء» للدردشة؛ ما ينفّذ شي)."""
    rows = [(k, v) for k, v in (pay.get("card") or []) if isinstance(k, str) and k in CARD_KEYS]
    c = pay.get("confirm"); ok = bool(c) and re.fullmatch(r"[0-9a-f-]{36}", str((c or {}).get("action_id"))) and re.fullmatch(r"[0-9a-f]{32}", str((c or {}).get("token")))
    if not rows and not ok: return ""
    lg = _card_plat(rows); pl = ("<span class=\"pl\">%s</span>" % LOGO[lg]) if lg in LOGO else ""
    cells = "".join("<div class=\"%s\"><dt>%s</dt><dd>%s</dd></div>" % ("pri" if k in ("الحساب", "الهدف") else ("wide" if k in CARD_WIDE else ("" if k in ("الميزانية الإجمالية", "المدة") else "sec")), esc(k), esc(v)) for k, v in rows)
    btns = ""
    if ok:
        btns = ("<div class=\"rvbtns\"><form method=\"post\" action=\"/launch/confirm\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"action_id\" value=\"%s\"><input type=\"hidden\" name=\"token\" value=\"%s\"><button class=\"go\" type=\"submit\">%s<span>تأكيد وارفع</span></button></form>%s</div>"
                % (esc(csrf), esc(c["action_id"]), esc(c["token"]), ui.icon("check"), _say_form(csrf, "إلغاء", "no", "إلغاء", "x")))
    return ("<div class=\"rv\"><div class=\"rvh\">%s<div class=\"tt\"><b>مراجعة الحملة</b><small>تأكد قبل أي صرف</small></div>%s</div>%s%s</div>"
            % (pl, "<span class=\"rvs\">بانتظار تأكيدك</span>" if ok else "", ("<dl class=\"rvg\">%s</dl>" % cells) if cells else "", btns))


def chat_bubble(m, csrf):
    """فقاعة رسالة واحدة (HTML مهروب). نفس الدالة لعرض الصفحة ولنقطة /assistant/poll."""
    body = esc(m.get("body"))
    if m.get("role") == "user":
        return "<div class=\"bub u\" data-id=\"%s\">%s</div>" % (int(m.get("msg_id") or 0), body)
    extra = ""; pay = m.get("payload") or {}
    rc = pay.get("rcard") if isinstance(pay.get("rcard"), dict) else None
    if rc and rc.get("name"):                                                                          # v60: بطاقة حملة بالتقرير الساعي (الحقول مهروبة، الحكم من قائمة بيضاء)
        v = str(rc.get("v")) if str(rc.get("v")) in ("strong", "ok", "weak", "learning", "nodata", "stopped", "paused") else "ok"
        cells = "".join("<div><dt>%s</dt><dd>%s</dd></div>" % (esc(r[0]), _bidi(esc(r[1]))) for r in (rc.get("rows") or [])[:8] if isinstance(r, (list, tuple)) and len(r) == 2)
        hl = ("<p class=\"rhl\"><b>%s</b></p>" % "<br>".join(esc(x) for x in str(rc.get("headline"))[:400].split("\n")[:3])) if rc.get("headline") else ""
        return ("<div class=\"bub a rcb\" data-id=\"%s\"><div class=\"rc v-%s\">%s<div class=\"rh\"><b>%s</b><span class=\"pl\">%s</span><span class=\"vd\">%s</span></div>%s%s%s</div></div>"
                % (int(m.get("msg_id") or 0), v, hl, esc(str(rc.get("name"))[:60]), esc(str(rc.get("plat") or "")[:30]), esc(str(rc.get("verdict") or "")[:20]), ("<dl class=\"rg\">%s</dl>" % cells) if cells else "",
                   ("<div class=\"ra\">%s</div>" % esc(str(rc.get("hint"))[:400])) if rc.get("hint") else "", _rc_acts(rc, csrf)))
    rvc = _review_card(pay, csrf)
    if rvc:                                                                                              # v61: بطاقة مراجعة منظمة (نص الرد فوقها). جذر واحد لأن chat.js يدرج firstChild فقط
        return "<div class=\"bub a rvb\" data-id=\"%s\"><p class=\"rvt\">%s</p>%s</div>" % (int(m.get("msg_id") or 0), body, rvc)
    kind = pay.get("kind") if pay.get("kind") in ("alert", "stop", "report", "order") else ""      # رسائل تلقائية من الحارس/التقرير: شكل مميّز
    return "<div class=\"bub a%s\" data-id=\"%s\">%s%s</div>" % ((" al" if kind in ("alert", "stop") else " rp" if kind else ""), int(m.get("msg_id") or 0), body, extra)


def assistant_widget(csrf, chat):
    """chat = {'pending': bool, 'messages': [...]} (الأقدم أول). ما ينعرض إذا chat=None (الميزة مطفية)."""
    if chat is None: return ""
    items = [chat_bubble(m, csrf) for m in chat.get("messages") or []]
    if chat.get("pending"): items.append("<div class=\"bub a wait\"><span class=\"dots\"><i></i><i></i><i></i></span></div>")
    if not items: items.append("<div class=\"bub a\">%s</div>" % esc("أهلاً! أنا الموظف الذكي. اكتب لي مثلاً: «ارفع حملة على حساب boostpro13 محادثات واتساب…» أو «طفّي حملة زوز»."))
    try: unread = max(0, int(chat.get("unread") or 0))
    except Exception: unread = 0
    dot = ("<b class=\"dot\">%d</b>" % min(unread, 99)) if unread else ""      # نقطة حمراء بعدد رسائل الحارس/التقرير غير المقروءة
    allm = chat.get("messages") or []; last = allm[-1] if allm else None
    awaiting = bool(last and last.get("role") != "user" and isinstance(last.get("payload"), dict) and last["payload"].get("confirm"))
    scls, stxt = ("st-work", "يحلل ويجهّز طلبك…") if chat.get("pending") else (("st-wait", "ينتظر موافقتك") if awaiting else ("", "جاهز"))      # فقط الحالات المعروفة من الخادم (ما نخترع مراحل)
    if chat.get("pro"): return _pro_widget(csrf, items, dot, scls, stxt)
    return ("<a class=\"fab\" href=\"#assistant\" aria-label=\"الموظف الذكي\">%s%s<small>الموظف الذكي</small></a>"
            "<div id=\"assistant\" class=\"c chat\"><div class=\"hd\"><div class=\"who\"><span class=\"av\">%s</span><div><b>الموظف الذكي</b><span class=\"st %s\" id=\"ai-st\" role=\"status\" aria-live=\"polite\">%s</span></div></div><a class=\"x\" href=\"#\" aria-label=\"إغلاق\">%s</a></div><div class=\"msgs\">%s</div>"
            "<form class=\"send\" method=\"post\" action=\"/assistant/send\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><textarea name=\"text\" rows=\"2\" maxlength=\"3000\" required placeholder=\"اكتب طلبك…\"></textarea><button aria-label=\"إرسال\">%s<span>إرسال</span></button></form></div>" % (ui.bot_glyph(), dot, ui.icon("bot"), scls, stxt, ui.icon("x"), "".join(reversed(items)), esc(csrf), ui.icon("send")) + "<script src=\"/static/chat.js\" defer></script>")


# v119: أزرار المهام السريعة: كل زر يرسل جملة حقيقية لنفس مسار الموظف (قراءة حقيقية أو بطاقة مراجعة؛ لا شي ينفّذ مباشرة)
QUICK_TASKS = (("🔍", "افحص حملاتي", "شنو وضع حملاتي؟"),
               ("🚀", "ارفع حملة جديدة", "أريد أرفع حملة جديدة"),
               ("📊", "تقارير اليوم", "كم صرفت اليوم وشنو نتائج حملاتي؟"),
               ("🔗", "افحص حساباتي الإعلانية", "شنو وضع ربط حساباتي الإعلانية؟"),
               ("🛠️", "حل مشاكل الحملات", "ليش حملاتي فشلت أو وقفت؟ شنو المشاكل وشلون أحلها؟"),
               ("💡", "شنو تقترح عليّ اليوم؟", "شنو تقترح عليّ أسوي اليوم؟"))
PRO_IDLE = "متصل وجاهز للعمل"


def _pro_widget(csrf, items, dot, scls, stxt):
    """v119: نفس النافذة والمسارات، برأس موظف (رسمة + «موظف الترويج الذكي» + حالة) وشريط مهام سريعة. الحالة الخاملة «متصل وجاهز للعمل»؛ باقي الحالات من الخادم فقط."""
    stxt = PRO_IDLE if stxt == "جاهز" else stxt
    qk = "".join("<form class=\"say\" method=\"post\" action=\"/assistant/send\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><input type=\"hidden\" name=\"text\" value=\"%s\"><button type=\"submit\">%s %s</button></form>" % (esc(csrf), esc(t), i, esc(l)) for i, l, t in QUICK_TASKS)
    return ("<a class=\"fab pro\" href=\"#assistant\" aria-label=\"موظف الترويج الذكي\">%s%s<small>موظف الترويج الذكي</small></a>"
            "<div id=\"assistant\" class=\"c chat pro\"><div class=\"hd\"><div class=\"who\"><span class=\"av\">%s</span><div><b>موظف الترويج الذكي</b><i>مساعدك لإدارة الحملات</i><span class=\"st %s\" id=\"ai-st\" role=\"status\" aria-live=\"polite\" data-idle=\"%s\">%s</span></div></div><a class=\"x\" href=\"#\" aria-label=\"إغلاق\">%s</a></div>"
            "<div class=\"qk\" role=\"toolbar\" aria-label=\"مهام سريعة\">%s</div><div class=\"msgs\">%s<div class=\"hero\"><img src=\"/static/emp-full.webp\" alt=\"موظف الترويج الذكي\" width=\"%d\" height=\"%d\" decoding=\"async\"></div></div>"
            "<form class=\"send\" method=\"post\" action=\"/assistant/send\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><textarea name=\"text\" rows=\"2\" maxlength=\"3000\" required placeholder=\"اكتب طلبك…\"></textarea><button aria-label=\"إرسال\">%s<span>إرسال</span></button></form></div>"
            % (ui.employee_glyph(), dot, ui.employee_glyph(), scls, esc(PRO_IDLE), esc(stxt), ui.icon("x"), qk, "".join(reversed(items)), 520, 468, esc(csrf), ui.icon("send")) + "<script src=\"/static/chat.js\" defer></script>")


# ---------- شرح الموقع + آراء العملاء الحقيقية (هجرة 89): الآراء من مستخدمين مسجّلين وبعد موافقة المالك فقط؛ بدون آراء = ما يظهر شي مصطنع ----------
ABOUT = (("🔗", "اربط حساباتك الإعلانية", "تيك توك وفيسبوك/إنستغرام وسناب شات بتسجيل الدخول الرسمي للمنصة. ما نشوف كلمة سرك."),
         ("🤖", "موظف ذكي يفهمك", "اكتب له بالعراقي «ارفع حملة…» ويجهّز لك بطاقة مراجعة، وانت تأكد قبل ما يصرف أي شي."),
         ("🛡️", "حماية للميزانية", "تنبيه عند ارتفاع سعر الرسالة وإيقاف تلقائي لحملات تيك توك وفيسبوك عند حد الحماية (0.50$)، وإشعار فوري بالموقع."),
         ("📊", "متابعة بمكان واحد", "حساباتك وحملاتك ونتائجها وتنبيهات الحارس داخل الموقع."),
         ("🎁", "أول 3 حملات وصفحة هبوط مجاناً", "سجّل، اربط حساباتك وارفع أول 3 حملات بدون اشتراك مع أول صفحة هبوط، وبعدها اشتراك عبر واتساب الدعم."))


def stars_html(n):
    try: k = max(0, min(5, int(round(float(n)))))
    except Exception: k = 0
    return "<span class=\"st\" aria-label=\"%d من 5\">%s%s</span>" % (k, "★" * k, "☆" * (5 - k))


VID_CSS = ("<style>.vds{display:grid;grid-template-columns:1fr;gap:12px}@media(min-width:640px){.vds{grid-template-columns:1fr 1fr}}@media(min-width:1000px){.vds{grid-template-columns:1fr 1fr 1fr}}"
           ".vd{background:#ffffff0f;border:1px solid #ffffff22;border-radius:14px;padding:10px}.vd b{display:block;margin:8px 4px 2px}.vd span.m{display:block;margin:0 4px 4px;font-size:.88rem}"
           ".vp,.vf{display:block;position:relative;width:100%;aspect-ratio:16/9;border-radius:10px;overflow:hidden}.vp{background:linear-gradient(135deg,#111B45,#7438C8 60%,#E83EAA);text-decoration:none}"
           ".vp .pl{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:2.6rem;color:#fff;text-shadow:0 2px 12px #0008}.vp:hover .pl,.vp:focus-visible .pl{transform:scale(1.12)}"
           ".vf iframe{position:absolute;inset:0;width:100%;height:100%;border:0}</style>")


def videos_block(items):
    """v89: «🎓 فيديوهات الشرح» (يوتيوب غير مدرج). تُرسم فقط معرّفات يوتيوب الصحيحة (11 حرف)؛ الضغط يشغّل iframe من youtube-nocookie عبر /static/videos.js وبدونه رابط يفتح يوتيوب. فاضي = لا قسم."""
    cards = []
    for v in (items if isinstance(items, list) else [])[:12]:
        if not isinstance(v, dict): continue
        yid = str(v.get("yt_id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", yid): continue
        title = esc(str(v.get("title") or "")[:80]); desc = esc(str(v.get("descr") or "")[:200])
        cards.append("<div class=\"vd\"><a class=\"vp\" href=\"https://www.youtube.com/watch?v=%s\" target=\"_blank\" rel=\"noopener\" data-vid=\"%s\" aria-label=\"%s\"><span class=\"pl\">▶</span></a><b>%s</b>%s</div>"
                     % (yid, yid, title, title, "<span class=\"m\">%s</span>" % desc if desc else ""))
    if not cards: return ""
    return VID_CSS + "<div class=\"c\" id=\"videos\"><h2>🎓 فيديوهات الشرح</h2><div class=\"vds\">%s</div></div><script src=\"/static/videos.js\" defer></script>" % "".join(cards)


def site_blocks(rev, csrf, logged):
    """شرح مختصر + آراء العملاء (يدخلها المالك فقط؛ ما في نموذج تقييم بالموقع). rev = {'summary': {...}, 'mine': {...}|None} أو None (فشل القراءة: ما ينعرض شي ويشتغل الموقع)."""
    about = "<div class=\"c\"><h2>شنو هو الموقع؟</h2><div class=\"about\">%s</div></div>" % "".join("<div><b>%s %s</b><span>%s</span></div>" % (i, esc(t), esc(d)) for i, t, d in ABOUT)
    vids = videos_block(rev.get("videos")) if isinstance(rev, dict) else ""            # v89: قبل قسم الآراء
    if not isinstance(rev, dict) or not isinstance(rev.get("summary"), dict): return about + vids
    s = rev["summary"]
    try: cnt = max(0, int(s.get("count") or 0))
    except Exception: cnt = 0
    body = ""
    items = [x for x in (s.get("items") or []) if isinstance(x, dict) and str(x.get("body") or "").strip()]
    if cnt:
        try: avg = float(s.get("avg") or 0)
        except Exception: avg = 0.0
        body += "<div class=\"avg\"><b>%.1f</b>%s<span class=\"m\">من 5 · %d تقييم</span></div>" % (avg, stars_html(avg), cnt)
    if items: body += "<div class=\"rvs\">%s</div>" % "".join("<div class=\"rv\">%s<p>%s</p><span class=\"m\">%s</span></div>" % (stars_html(x.get("stars")) if x.get("stars") else "", esc(str(x.get("body"))[:300]), esc(x.get("name") or "عميل")) for x in items[:6])      # بلا نجوم لو العميل ما ذكر تقييم (ما نخترع نجوم)
    if not body: return about + vids
    return about + vids + "<div class=\"c\" id=\"reviews\"><h2>آراء العملاء</h2>%s</div>" % body


SHARE_STAT = {"pending": "بالانتظار", "checking": "جاري التحقق", "awaiting": "بانتظار موافقة الإدارة", "approved": "تم التحقق، جاري الربط", "linking": "جاري الربط", "done": "تم الربط", "failed": "فشل", "rejected": "رفضته الإدارة", "expired": "انتهى"}


FB_NUM_HINT = ("<svg viewBox=\"0 0 330 112\" role=\"img\" aria-label=\"مكان رقم الحساب الإعلاني بمدير الإعلانات\" style=\"max-width:100%;height:auto\">"
               "<rect x=\"4\" y=\"4\" width=\"322\" height=\"40\" rx=\"10\" fill=\"#ffffff1f\" stroke=\"#ffffff66\"/>"
               "<rect x=\"14\" y=\"9\" width=\"176\" height=\"30\" rx=\"7\" fill=\"#ff3d8b55\" stroke=\"#ff7ab6\" stroke-width=\"2.5\"/><text x=\"102\" y=\"30\" text-anchor=\"middle\" fill=\"#fff\" font-size=\"14\" font-weight=\"700\">860476659645365</text>"
               "<path d=\"M102 46 L102 74\" stroke=\"#ff7ab6\" stroke-width=\"2.5\"/><path d=\"M96 68 L102 76 L108 68\" fill=\"none\" stroke=\"#ff7ab6\" stroke-width=\"2.5\"/>"
               "<text x=\"165\" y=\"98\" text-anchor=\"middle\" fill=\"#fff\" font-size=\"13\">هذا رقم حسابك، انسخه</text></svg>")


GUIDE_VIDEO_HTML = ("<div style=\"margin:.7rem 0\"><p class=\"m\" style=\"margin:0 0 .35rem\">🎬 فيديو شرح الربط (دقيقة ونص، بالصوت)</p>"
                    "<video controls preload=\"metadata\" playsinline style=\"width:100%;max-width:640px;border-radius:12px;background:#000\"><source src=\"/static/fb-guide.mp4\" type=\"video/mp4\"></video></div>")      # v133: الفيديو يُخدم من /static/fb-guide.mp4 (CSP: media-src 'self')


def fb_share_page(csrf, last, label, profile, note="", email="", video="", business_id="", step=0, mode="", prefill_page="", partners_url=""):
    """«ربط فيسبوك» بمسار الشريك على شاشة وحدة (v96): 1) انسخ رقم الشريك 2) افتح الشركاء وأضفه 3) اختر الحساب والصفحة بتحكم كامل 4) اكتب رقم حسابك واضغط تحقق. بعد الإرسال تنعرض بطاقة تقدّم الربط. step/mode محفوظان بالتوقيع للتوافق فقط (مسارات ?s= القديمة تعرض نفس الشاشة). بدون كلمة سر ولا صداقة ولا موافقة إدارة."""
    bid = str(business_id or "").strip(); bid = bid if re.fullmatch(r"[0-9]{5,25}", bid) else ""
    vid = str(video or "").strip(); vid = vid if re.fullmatch(r"https://[^\s\"'<>]{4,300}", vid) else ""
    pu = str(partners_url or "").strip(); pu = pu if re.fullmatch(r"https://(?:[a-z0-9-]+\.)*facebook\.com/[^\s\"'<>]{0,300}", pu) else "https://business.facebook.com/settings"
    pf = re.sub(r"\D", "", str(prefill_page or "")); pf = pf if re.fullmatch(r"[0-9]{5,25}", pf) else ""      # v80: صفحة معبّاة من بطاقة الخطأ (أرقام فقط)
    cp = lambda txt, what: "<button type=\"button\" class=\"g\" data-copy=\"%s\">نسخ %s</button>" % (esc(txt), esc(what))
    opn = lambda url, txt: "<a class=\"b\" href=\"%s\" target=\"_blank\" rel=\"noopener noreferrer\">%s ↗</a>" % (esc(url), esc(txt))
    last = last if isinstance(last, dict) else None; stt = (last or {}).get("status"); active = stt in ("pending", "checking", "awaiting", "approved", "linking")
    ad = re.sub(r"\D", "", str((last or {}).get("account") or "")); ad = ad if re.fullmatch(r"[0-9]{5,25}", ad) else ""
    idbox = ("<div class=\"cprow\"><span>رقم الشريك (Business ID):</span><b class=\"bidnum\" dir=\"ltr\" style=\"font-size:1.25rem;letter-spacing:.04em;user-select:all;color:#fff\">%s</b>%s</div>" % (esc(bid), cp(bid, "الرقم"))) if bid else ""   # ما نعرض مربع نسخ فاضي أبداً
    numbox = ("<div class=\"cprow\"><span>رقم حسابك:</span><code dir=\"ltr\">%s</code>%s</div>" % (esc(ad), cp(ad, "رقم حسابك"))) if ad else ""
    wa_msg = ("السلام عليكم، أرجو مشاركة حسابي الإعلاني وصفحتي على فيسبوك كشريك مع نظام الإعلانات.\nرقم الشريك (Business ID): %s\nالخطوات: إعدادات الأعمال ← المستخدمون ← الشركاء ← إضافة ← منح شريك حق الوصول إلى أصولك ← الصق الرقم ← اختر الحساب الإعلاني والصفحة وفعّل التحكم الكامل ← حفظ."
              "\n(لازم تكون أدمن/مسؤول على الحساب الإعلاني والصفحة)%s") % (bid, ("\nرقم الحساب الإعلاني: %s" % ad) if ad else "")
    wabtn = ("<div class=\"btns\"><a class=\"g\" href=\"https://wa.me/?text=%s\" target=\"_blank\" rel=\"noopener noreferrer\">📲 أرسل الخطوات لمدير حسابي (واتساب)</a></div>" % urllib.parse.quote(wa_msg, safe="")) if bid else ""     # v101: الزبون ما يملك صلاحية؟ يدز الخطوات جاهزة لمن يديرها
    stp = lambda n, title, body: "<div class=\"fs\" style=\"margin:.9rem 0\"><h3 style=\"margin:0 0 .35rem\"><span class=\"n\">%s</span> %s</h3>%s</div>" % (n, esc(title), body)
    pr = {"pending": 1, "checking": 1, "awaiting": 1, "approved": 2, "linking": 2, "done": 3}.get(stt, 0)
    item = lambda text, done, doing: "<li class=\"%s\">%s %s</li>" % ("ok" if done else "", "✅" if done else ("⏳" if doing else "⬜"), text)
    res = (last or {}).get("result") if isinstance((last or {}).get("result"), dict) else {}
    a = res.get("account") if isinstance(res.get("account"), dict) else {}
    pg = [x for x in (res.get("pages") or []) if isinstance(x, dict)]
    prog = ("<ul class=\"prog\">%s%s%s</ul>%s" % (item("طلبك وصلنا", pr >= 1, False), item("نتحقق إن الحساب مشارك معنا", pr >= 2, pr == 1), item("نربط الحساب والصفحات (جاهز للرفع خلال دقائق)", pr == 3, pr == 2),
                                                ("<p class=\"bad\">%s</p>" % esc("فشل الطلب: صحّح الملاحظة تحت وارجع للخطوات.")) if stt in ("failed", "rejected", "expired") else ""))
    if last:
        prog += ("<p>الحالة: <span class=\"t\">%s</span> · الحساب <span dir=\"ltr\">%s</span></p>%s%s%s%s" % (
            esc("بانتظار مشاركتك الحساب معنا" if (stt == "awaiting" and res.get("invite")) else SHARE_STAT.get(stt, stt)), esc(last.get("account") or ""), ("<p class=\"%s\">%s</p>" % ("o" if stt == "done" else "m", esc(last.get("message")))) if last.get("message") else "",
            ("<p class=\"m\">الحساب: %s (%s)</p>" % (esc(a.get("name")), esc(a.get("cur")))) if a else "", ("<p class=\"m\">الصفحات: %s</p>" % esc("، ".join(str(x.get("name") or x.get("id")) for x in pg))) if pg else (("<p class=\"bad\">%s</p>" % esc("⚠️ انربط الحساب بس بدون صفحة، ولازم صفحة حتى ترفع حملات فيسبوك. شارك صفحتك معنا (الخطوة 3: الصفحات ← التحكم الكامل) وأرسل الطلب من جديد، وإذا ما ظهرت اكتب رقمها بحقل «رقم صفحتك».")) if stt == "done" else ""),
            (("<form method=\"post\" action=\"/link/facebook-share/recheck\" style=\"display:inline\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button>🔄 تحقق الآن</button></form> " % esc(csrf)) if (stt == "awaiting" and res.get("invite")) else "")
            + (("<form method=\"post\" action=\"/link/facebook-share/cancel\" style=\"display:inline\"><input type=\"hidden\" name=\"csrf\" value=\"%s\"><button class=\"g\">إلغاء الطلب</button></form>" % esc(csrf)) if stt in ("pending", "awaiting") else "")))
        if stt in ("awaiting", "failed", "rejected", "expired") and wabtn: prog += "<p class=\"m\">الصلاحية ناقصة أو الحساب يديره شخص ثاني؟ أرسل له الخطوات جاهزة:</p>" + wabtn
    progcard = "<div class=\"c\"><h2>تقدّم الربط</h2>%s</div>" % prog if last else ""
    form = ("<form method=\"post\" action=\"/link/facebook-share\" autocomplete=\"off\"><input type=\"hidden\" name=\"csrf\" value=\"%s\">"
            "<p>اضغط الزر تحت يفتح <b>مدير الإعلانات</b>، انسخ الرقم الطويل اللي جنب اسم حسابك (إذا عندك أكثر من حساب اختر حسابك من صندوق الاسم فوق)، والصقه هنا (أو الصق رابط الصفحة كله، نستخرج الرقم).</p><p>%s</p>"
            "<div class=\"btns\">%s</div><label>رقم حسابك الإعلاني</label><input name=\"account\" dir=\"ltr\" maxlength=\"600\" required placeholder=\"860476659645365\">"
            "<details%s><summary class=\"m\">رقم صفحتك: إذا شاركتها بالخطوة 3 نلقى صفحاتك لحالنا، وإذا ما ظهرت اكتب رقمها هنا (لازم صفحة حتى ترفع فيسبوك)</summary><label>رقم الصفحة (إذا أكثر من صفحة افصل بفاصلة)</label><input name=\"pages\" dir=\"ltr\" maxlength=\"400\" placeholder=\"109876543210987\"%s>"
            "<p class=\"m\">رقم الصفحة: إعدادات الصفحة ← <b>شفافية الصفحة</b> ← معرّف الصفحة.</p></details><button>تحقق من الربط ←</button></form>" % (esc(csrf), FB_NUM_HINT, opn("https://adsmanager.facebook.com/adsmanager/manage/accounts", "افتح مدير الإعلانات"), " open" if pf else "", (" value=\"%s\"" % esc(pf)) if pf else ""))
    nob = "<div class=\"c\"><p class=\"e\">الربط بفيسبوك غير جاهز بعد: الإدارة ما ضبطت رقم الشريك (Business ID). دزّ لنا بزر «الدعم» ونجهّزه لك.</p></div>" if not bid else ""
    first3 = "" if not bid else (stp(1, "انسخ رقم الشريك", "<p>هذا رقمنا، تلصقه بميتا بالخطوة الجاية.</p>" + idbox)
                                + stp(2, "افتح الشركاء وأضفنا", "<div class=\"btns\">%s</div><p>اضغط <b>المستخدمون</b> ← <b>الشركاء</b> ← <b>إضافة</b> ← <b>منح شريك حق الوصول إلى أصولك</b> ← الصق الرقم ← <b>التالي</b>.</p>" % opn(pu, "افتح الشركاء"))
                                + stp(3, "اختر حسابك الإعلاني وصفحتك", "<p>من <b>الحسابات الإعلانية</b> اختر حسابك وفعّل <b>التحكم الكامل</b>، ومن <b>الصفحات</b> اختر صفحتك وفعّل <b>التحكم الكامل</b> (لازم صفحة حتى ترفع حملات فيسبوك) ← <b>حفظ التغييرات</b>.</p>"))
    nobiz = ("<details style=\"margin-top:.8rem\"><summary class=\"m\">ما عندي إدارة أعمال (Business) بفيسبوك؟</summary>"
             "<p>مجانية وتخلصها بدقيقتين: <b>1)</b> اضغط <b>إنشاء حساب</b> بالزر تحت واكتب اسم نشاطك وإيميلك ← إرسال. <b>2)</b> <b>إعدادات الأعمال</b> ← <b>الحسابات</b> ← <b>الحسابات الإعلانية</b> ← <b>إضافة</b> ← <b>إضافة حساب إعلاني</b> ← الصق رقم حسابك. <b>3)</b> <b>الحسابات</b> ← <b>الصفحات</b> ← <b>إضافة</b> ← اختر صفحتك. بعدها كمّل الخطوات فوق.</p>%s<div class=\"btns\">%s%s</div></details>"
             % (numbox, opn("https://business.facebook.com/overview", "أنشئ إدارة أعمال"), opn("https://business.facebook.com/settings", "إعدادات الأعمال")))
    help_ = "<p class=\"m\">إذا ميتا عرضت لك شاشة مختلفة شوي (تغيّر واجهتها أحياناً)، دزّ لنا لقطة شاشة بزر «الدعم» وندلّك.</p>"
    mgr = ("<p class=\"m\">الحساب أو الصفحة يديرهم شخص ثاني (مو أنت)؟ دز له الخطوات وهو يسويها:</p>" + wabtn) if wabtn else ""
    stepscard = "" if active else "<div class=\"c stp\"><h2>%s</h2>%s%s%s%s%s</div>" % ("اربط حساب فيسبوك ثاني (4 خطوات)" if last else "اربط حسابك الإعلاني (4 خطوات)", first3, stp(4 if bid else 1, "اكتب رقم حسابك الإعلاني وتحقق", form), nobiz, help_, mgr)
    refresh = "<meta http-equiv=\"refresh\" content=\"%d\">" % (30 if stt == "awaiting" else 3) if active else ""
    head = ("<div class=\"c\">%s<h1>اربط فيسبوك بـ4 خطوات</h1><p class=\"m\">بدون كلمة سر ولا صداقة ولا موافقة من أحد: تشاركنا حسابك كـ«شريك»، والنظام يربطه لحاله.</p>%s%s</div>" % (msg("e", note) if note else "", ("<p>%s</p>" % opn(vid, "▶ شاهد شرح الربط (دقيقة)")) if vid else "", GUIDE_VIDEO_HTML))
    return page("ربط فيسبوك بالمشاركة", head + progcard + ("" if active else nob) + stepscard + "<p><a href=\"/\">رجوع للوحة</a></p><script src=\"/static/fb.js\" defer></script>").replace("<title>", refresh + "<title>", 1)


# ---------- صفحات قانونية عامة (بلا تسجيل دخول): مطلوبة بإعدادات تطبيق فيسبوك (سياسة الخصوصية، الشروط، تعليمات حذف البيانات) وقبل مراجعة التطبيق ----------
LEGAL = {
    "privacy": ("سياسة الخصوصية", "Privacy Policy", [
        ("من نحن", "هذا الموقع (app.mohammedai.tech) تشغّله «شركة تواصل للدعاية والاعلان محدودة المسؤولية» (شركة مسجّلة في العراق)، وهو أداة تساعد أصحاب الأعمال على ربط حساباتهم الإعلانية (تيك توك، فيسبوك/إنستغرام، سناب شات) ومتابعة حملاتهم ورفعها بإذنهم. للتواصل: واتساب 07738222489."),
        ("شنو نقرأ من حساباتك", "عند ربط فيسبوك/إنستغرام بموافقتك فقط: أسماء وأرقام حساباتك الإعلانية وعملتها وحالتها، وأسماء وأرقام الصفحات المرتبطة، وإحصاءات الحملات (الصرف، النتائج، التكلفة). نستعمل أذونات ads_management وads_read وbusiness_management وpages_show_list وpages_read_engagement لهذا الغرض فقط. ما نقرأ رسائلك الشخصية ولا أصدقاءك ولا منشوراتك الخاصة."),
        ("كيف نستعمل البيانات", "لعرض حساباتك وحملاتك لك، ولرفع أو إيقاف الحملات فقط بطلبك وتأكيدك، ولتنبيهك بحالة الصرف والنتائج. ما نبيع بياناتك ولا نشاركها مع أي طرف ثالث غير المنصات الإعلانية نفسها."),
        ("التخزين والأمان", "رمز الوصول الذي تمنحه المنصة يُحفظ على خوادمنا في مخزن أسرار مقيّد، ولا يظهر بالموقع ولا بالمحادثات. الوصول للموقع بكلمة سر خاصة بك."),
        ("مدة الاحتفاظ والحذف", "نحتفظ بالبيانات ما دام الربط فعّالاً. تقدر تفصل الربط وتطلب حذف بياناتك بأي وقت؛ التفاصيل بصفحة تعليمات حذف البيانات: /data-deletion."),
        ("Summary (English)", "This site lets business owners connect their own advertising accounts (TikTok, Facebook/Instagram, Snapchat) with their consent, view campaign statistics, and create or pause campaigns only on their explicit request. We read ad account and page identifiers, names, currency, status and campaign metrics using the permissions ads_management, ads_read, business_management, pages_show_list and pages_read_engagement. We do not sell or share data with third parties. Access tokens are stored server-side in a restricted secret store. To request deletion, see /data-deletion or contact us on WhatsApp +964 781 131 7191."),
    ]),
    "terms": ("شروط الاستخدام", "Terms of Service", [
        ("الخدمة", "الموقع يساعدك على إدارة ومتابعة حملاتك الإعلانية بحساباتك أنت. أنت المسؤول عن حساباتك الإعلانية وميزانياتك وما تنشره، وعن الالتزام بسياسات المنصات (تيك توك، ميتا، سناب)."),
        ("الميزانيات والحملات", "أي حملة تُرفع من الموقع تتم بطلبك وتأكيدك. المنصة الإعلانية هي من تصرف وتفوتر، ولا نضمن نتائج أو مبيعات أو سعر معين للنتيجة. نحاول إيقاف الحملات تلقائياً عند حدود الحماية المعلنة لكن ذلك لا يغني عن مراقبتك."),
        ("التجربة المجانية والاشتراك", "الحساب المجاني يتيح ربط حساباتك وتصفح الموقع ورفع أول 3 حملات (على كل المنصات) وإنشاء أول صفحة هبوط. بعدها لرفع حملات إضافية تحتاج اشتراك عبر واتساب الدعم 07738222489؛ حملاتك الحالية تبقى شغالة ومراقبة."),
        ("إنهاء الخدمة", "تقدر تفصل ربط حساباتك وتطلب حذف بياناتك بأي وقت (/data-deletion). نحتفظ بحق إيقاف الحسابات التي تسيء استعمال الخدمة."),
        ("Summary (English)", "You are responsible for your advertising accounts, budgets and content and for complying with each platform's policies. Campaigns are created only on your request and confirmation; the ad platforms spend and bill, and we guarantee no results. The free trial lasts 3 days (connect, view, assistant; no campaign launching). You may disconnect and request deletion at any time. Contact: WhatsApp +964 781 131 7191."),
    ]),
    "about": ("من نحن", "About Us", [
        ("الشركة", "هذا الموقع (app.mohammedai.tech) تشغّله «شركة تواصل للدعاية والاعلان محدودة المسؤولية»، شركة مسجّلة في جمهورية العراق لدى وزارة التجارة (دائرة تسجيل الشركات)، رقم التسجيل (م.م.ا.): 996286. المقر: أربيل، العراق."),
        ("شنو نقدّم", "منصة تساعد أصحاب الأعمال على ربط حساباتهم الإعلانية بتيك توك وفيسبوك/إنستغرام وسناب شات، ورفع حملاتهم ومتابعتها وإيقافها من مكان واحد، مع موظف ذكي وحارس صرف يوقف الحملة تلقائياً، وصفحات هبوط وقوائم (منيو) للمحلات."),
        ("التواصل", "واتساب الدعم: 07738222489 (+964 781 131 7191). سياسة الخصوصية: /privacy · الشروط: /terms · حذف البيانات: /data-deletion."),
        ("Summary (English)", "This website (app.mohammedai.tech) is operated by شركة تواصل للدعاية والاعلان محدودة المسؤولية (Twasul Advertising and Promotion Company, LLC), a limited liability company registered in the Republic of Iraq with the Ministry of Trade, Registrar of Companies (registration no. 996286). Location: Erbil, Iraq. We help business owners connect their own advertising accounts (TikTok, Facebook/Instagram, Snapchat) and launch, monitor and pause campaigns. Contact: WhatsApp +964 781 131 7191."),
    ]),
    "data-deletion": ("تعليمات حذف البيانات", "Data Deletion Instructions", [
        ("الطريقة الأولى: من فيسبوك مباشرة", "ادخل فيسبوك ← الإعدادات والخصوصية ← الإعدادات ← «التطبيقات والمواقع» (Apps and Websites)، اختر التطبيق (mnh09) واضغط «إزالة». هذا يلغي صلاحية الوصول فوراً."),
        ("الطريقة الثانية: اطلب حذف بياناتك عندنا", "راسلنا على واتساب 07738222489 من رقمك أو من حسابك المسجّل بالموقع واكتب «حذف بياناتي» مع اسم حسابك بالموقع. نفصل ربط حساباتك ونحذف رموز الوصول المحفوظة وبيانات حسابك بمدة معقولة لا تتجاوز 30 يوماً، ونؤكد لك بالواتساب."),
        ("شنو ينحذف", "رموز الوصول، قائمة حساباتك وصفحاتك المربوطة، سجل المحادثة مع الموظف الذكي، وحساب الدخول. قد نحتفظ بسجلات مالية/أمان ضرورية قانونياً بدون رموز وصول."),
        ("Summary (English)", "To remove access immediately: Facebook → Settings → Apps and Websites → remove the app (mnh09). To delete your data from our systems: message us on WhatsApp +964 781 131 7191 with the text \"delete my data\" and your account name; we disconnect your accounts and delete stored access tokens, linked account lists, chat history and your login within 30 days and confirm to you."),
    ]),
}


def legal_page(kind):
    t = LEGAL.get(kind)
    if not t: return message_page("غير موجود", "الصفحة غير موجودة.")
    ar, en, secs = t
    body = "<div class=\"c\"><h1>%s</h1><p class=\"m\" dir=\"ltr\">%s</p>%s<p class=\"m\"><a href=\"/about\">من نحن</a> · <a href=\"/privacy\">الخصوصية</a> · <a href=\"/terms\">الشروط</a> · <a href=\"/data-deletion\">حذف البيانات</a> · <a href=\"/login\">الدخول</a></p></div>" % (
        esc(ar), esc(en), "".join("<h2>%s</h2><p%s>%s</p>" % (esc(h), " dir=\"ltr\"" if "English" in h else "", esc(x)) for h, x in secs))
    return page(ar, body, public=True)
