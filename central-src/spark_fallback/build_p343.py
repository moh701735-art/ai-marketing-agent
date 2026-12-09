import os, base64, lzma
H = os.path.dirname(os.path.abspath(__file__))
T = r'''import os, re, shutil, sys
BASE = os.environ.get('P343_BASE', '/opt/central/')
P = 'broker/app/service.py'
s = open(BASE + P, encoding='utf-8').read()
if 'p343' in s: print('APPLY343_OK changed=0 (already applied)'); sys.exit(0)
def fail(m): sys.exit('PATCH FAIL (nothing written): ' + m)
if 'p342' not in s or '_p341_video_fallback' not in s: fail('p342 is not applied (apply p342 first)')
rm = re.compile(r'(?ms)^([ \t]*)async def _p341_video_fallback\(self, ctx[^\n]*\n.*?^\1    return \(None, f\) if f else \(a, None\)\n')
rf = re.compile(r'(?m)^([ \t]*)a, f = _fa, None; made\["ad_source"\] = "video_fallback"; made\["spark_addons"\] = True\n')
mm, mf = list(rm.finditer(s)), list(rf.finditer(s))
if len(mm) != 1: fail('p342 fallback method anchor count=%d' % len(mm))
if len(mf) != 1: fail('p342 flow anchor count=%d' % len(mf))
old = mm[0].group(0)
if 'tiktok.create_ad_video' not in old or 'p342' not in old: fail('p342 fallback method text is not the expected one')
g1 = mm[0].group(1)
gf = mf[0].group(1)
if not gf.endswith('    '): fail('flow indentation unexpected')
METHODS = """    @staticmethod
    def _p343_names(d, vi):   # p343: اسم حساب صاحب منشور Spark (نختار هويته بالاسم)
        out = []
        for src in (vi.get("user_info"), d.get("user_info"), (d.get("data") or {}).get("user_info")):
            if isinstance(src, dict):
                for k in ("tiktok_name", "display_name", "username", "tiktok_unique_id", "unique_id"):
                    v = str(src.get(k) or "").strip()
                    if v and v not in out:
                        out.append(v)
        return out[:2]

    @staticmethod
    def _p343_why(ff, made):   # p343: سبب فشل رفع الفيديو العادي (بلا أسرار)
        try:
            env = ff[1] if isinstance(ff, tuple) and len(ff) > 1 else ff
            e = (env.get("error") or {}) if isinstance(env, dict) else {}
            msg = str(e.get("message") or e.get("class") or "").strip()
        except Exception:
            msg = ""
        stage = str(made.get("fallback_why") or made.get("fallback_error") or "").strip()
        out = ((stage + ": ") if (stage and msg) else "") + (msg or stage or "unknown")
        want = str(made.get("identity_wanted") or "").strip()[:40]
        names = []
        for it in list(made.get("identities") or [])[:6]:
            n = (it.get("display_name") or it.get("username") or it.get("name") or "") if isinstance(it, dict) else it
            n = str(n).strip()
            if n:
                names.append(n[:30])
        out = out[:220]
        if want:
            out += " | wanted=" + want
        if names:
            out += " | available=" + ", ".join(names)
        return out

    def _p343_note(self, f, made, ff):   # p343: نبقي خطأ تيك توك الأصلي ونضيف له سبب فشل المحاولة الثانية
        try:
            why = self._p343_why(ff, made)
            made["fallback_why"] = why
            env = f[1] if isinstance(f, tuple) and len(f) > 1 else f
            if not isinstance(env, dict):
                return f
            e2 = dict(env.get("error") or {})
            e2["message"] = (str(e2.get("message") or "") + " [video-fallback: " + why + "]")[:900]
            env2 = dict(env)
            env2["error"] = e2
            return (f[0], env2) if (isinstance(f, tuple) and len(f) > 1) else env2
        except Exception:
            return f

    async def _p341_video_fallback(self, ctx, ad_account, p, step, made, idem, text, wa, page, gname):   # p343 (p342): منشور Spark عليه Interactive add-ons => نرفع نفس الفيديو كملف عادي على نفس المجموعة بهوية صاحب المنشور. يرجّع (نتيجة الإعلان, None) أو (None, الفشل|None) وسببه بـmade.
        codes = [str(c) for c in (p.get("spark_codes") or p.get("codes") or [])][:3]
        if not codes:
            made["fallback_why"] = "no_spark_codes"
            return None, None
        xs = []
        for i, code in enumerate(codes, 1):
            info, fi = await step("fb_info", "tiktok.read_video_info", {"auth_code": code})
            if fi:
                made["fallback_why"] = "read_video_info_failed"
                return None, fi
            d = info if isinstance(info, dict) else {}
            vi = d.get("video_info") or (d.get("data") or {}).get("video_info") or {}
            url = str(vi.get("preview_url") or "")
            if url.startswith("http://"):
                url = "https://" + url[7:]
            elif url.startswith("//"):
                url = "https:" + url
            if not url.startswith("https://"):
                made["fallback_why"] = "no_video_url"
                return None, None
            pv = dict(p)
            pv["video_url"] = url
            vp = fp = None
            for k, nm in enumerate(self._p343_names(d, vi) or [""]):
                if nm:
                    pv["identity_name"] = nm
                vp, fp = await self._prepare_video(ctx, ad_account, pv, step, made, f"{idem}-fb{i}" if k == 0 else f"{idem}-fb{i}n{k}")
                if vp and not fp:
                    break
                if "identity" not in str(fp).lower():
                    break
            if fp or not vp:
                made["fallback_why"] = "prepare_video_failed"
                return None, fp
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
MET = ind(METHODS, g1)
ELSE = gf[:-4] + 'else: f = self._p343_note(f, made, _ff)   # p343: نظهر سبب فشل الفيديو العادي بدل ما نخفيه\n'
ins = sorted([(mm[0].start(), mm[0].end(), MET), (mf[0].end(), mf[0].end(), ELSE)], reverse=True)
new = s
for a0, b0, txt in ins: new = new[:a0] + txt + new[b0:]
try: compile(new, P, 'exec')
except SyntaxError as e: fail('syntax %s' % e)
shutil.copy(BASE + P, BASE + P + '.pre343'); open(BASE + P, 'w', encoding='utf-8').write(new)
print('APPLY343_OK video fallback now picks the post owner identity by name and shows why it failed')
'''
os.makedirs(os.path.join(H, "..", "ops"), exist_ok=True)
open(os.path.join(H, "..", "ops", "p343-tt-spark-fallback-identity.py.txt"), "w", encoding="utf-8").write(T)
b = base64.b64encode(lzma.compress(T.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)).decode()
MARK = 'echo "markers: service p343=$(grep -c p343 broker/app/service.py) (expect 7)"'
open(os.path.join(H, "..", "..", "out", "p343s.txt"), "w").write("echo '%s' | base64 -d | xz -d | python3 && cd /opt/central && bash deploy/update.sh && %s\n" % (b, MARK))
print(len(T))
