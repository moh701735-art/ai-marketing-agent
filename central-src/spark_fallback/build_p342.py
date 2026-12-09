import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P342_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p342' in s: print('APPLY342_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
ra = re.compile(r'(?m)^([ \t]*)async def _prepare_video\(self, ctx: str, ad_account: str, p: dict, step, made: dict, idem: str\):[^\n]*\n')
rb = re.compile(r'(?m)^([ \t]*)if f:[ \t]*\n\1    return f[ \t]*\n\1made\["ad_ids"\] = \[str\(x\) for x in \(a\.get\("ad_ids"\) or \[\]\)\]\[:10\][^\n]*\n\1if smart_budget:')
ma, mb = list(ra.finditer(s)), list(rb.finditer(s))
if len(ma) != 1: fail('_prepare_video anchor count=%d; lines: %s' % (len(ma), ' | '.join(ascii(l.strip()[:160]) for l in s.split('\n') if 'def _prepare_video' in l)[:400] or 'none'))
if len(mb) != 1: fail('ad-stage anchor count=%d; lines: %s' % (len(mb), ' | '.join(ascii(l.strip()[:160]) for l in s.split('\n') if 'made["ad_ids"] =' in l)[:600] or 'none'))
METHODS = """    @staticmethod
    def _p341_is_addon(f):   # p342
        try:
            env = f[1] if isinstance(f, tuple) and len(f) > 1 else f
            m = str(((env or {}).get("error") or {}).get("message") or "")
        except Exception:
            return False
        return bool(__import__("re").search(r"interactive[\\s_-]*add[\\s_-]*ons?", m, __import__("re").I))

    async def _p341_video_fallback(self, ctx, ad_account, p, step, made, idem, text, wa, page, gname):   # p342: تيك توك رفض منشور Spark (Interactive add-ons) => نرفع نفس الفيديو كملف عادي على نفس المجموعة. يرجّع (نتيجة الإعلان, None) أو (None, None) إذا ما قدرنا (يبقى الفشل الأصلي).
        codes = [str(c) for c in (p.get("spark_codes") or p.get("codes") or [])][:3]
        if not codes:
            return None, None
        xs = []
        for i, code in enumerate(codes, 1):
            info, fi = await step("fb_info", "tiktok.read_video_info", {"auth_code": code})
            if fi:
                return None, None
            d = info if isinstance(info, dict) else {}
            vi = d.get("video_info") or (d.get("data") or {}).get("video_info") or {}
            url = str(vi.get("preview_url") or "")
            if url.startswith("http://"):
                url = "https://" + url[7:]
            elif url.startswith("//"):
                url = "https:" + url
            if not url.startswith("https://"):
                return None, None
            pv = dict(p)
            pv["video_url"] = url
            vp, fp = await self._prepare_video(ctx, ad_account, pv, step, made, f"{idem}-fb{i}")
            if fp or not vp:
                return None, None
            x = {"ad_name": f"{gname}-{i}"[:200], "ad_format": "SINGLE_VIDEO", "video_id": vp["video_id"], "identity_type": vp["identity_type"], "identity_id": vp["identity_id"], "ad_text": text,
                 "call_to_action": "SEND_MESSAGE" if (wa or p["objective"] == "tiktok_dm") else (p.get("call_to_action") or "CONTACT_US")}
            if vp.get("identity_bc") and vp["identity_type"] == "BC_AUTH_TT":
                x["identity_authorized_bc_id"] = vp["identity_bc"]
            if vp.get("image_id"):
                x["image_ids"] = [vp["image_id"]]
            if page:
                x["page_id"] = str(page["page_id"])
            xs.append(x)
        a, f = await step("ad", "tiktok.create_ad_video", {"adgroup_id": made["adgroup_id"], "creatives": xs}, f"{idem}-dfb")
        return (None, f) if f else (a, None)

"""
def ind(block, I): return ''.join((I + l[4:] if l.startswith('    ') else l) + '\n' for l in block.rstrip('\n').split('\n')) if I != '    ' else block
I1 = ma[0].group(1)
Ib = mb[0].group(1)
FLOW = (Ib + 'if f and not vid and not dm_id and self._p341_is_addon(f):   # p342: add-ons => فيديو عادي بدل منشور Spark (نفس المجموعة، بدون إعادة إنشاء الحملة)\n' +
        Ib + '    try: _fa, _ff = await self._p341_video_fallback(ctx, ad_account, p, step, made, idem, text, wa, page, gname)\n' +
        Ib + '    except Exception as _e342: _fa, _ff = None, None; made["fallback_error"] = type(_e342).__name__\n' +
        Ib + '    if _fa is not None and not _ff:\n' +
        Ib + '        a, f = _fa, None; made["ad_source"] = "video_fallback"; made["spark_addons"] = True\n')
MET = ind(METHODS, I1) if I1 != '    ' else METHODS
ins = sorted([(ma[0].start(), MET), (mb[0].start(), FLOW)], reverse=True)       # من الأخير للأول حتى ما تتزحزح المواضع
new = s
for pos, txt in ins: new = new[:pos] + txt + new[pos:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre342'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY342_OK Spark ads rejected for interactive add-ons now retry as a plain video ad on the same ad group')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p342-tt-spark-addons-fallback.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p342=$(grep -c p342 broker/app/service.py) (expect 3)"'
open(os.path.join(H, "..", "..", "out", "p342s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
