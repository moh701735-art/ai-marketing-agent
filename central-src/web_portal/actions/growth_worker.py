#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عامل منظومة النمو (v84a): مثبّت كـ ops/web-growth.py وخدمة systemd مستقلة (انهياره ما يمس الموظف الذكي ولا رفع الحملات).
وظيفتان فقط: (1) سردية الذكاء الاصطناعي فوق التقرير الحتمي عبر Broker llm.assist (القائمة البيضاء = هذي العملية فقط؛ ما في أي عملية على منصات الإعلانات)، من ملخص بدون مبالغ؛
والنص يُقبل فقط لو ما فيه رقم جديد ولا ادعاء تنفيذ (growth_analyze.ai_ok) وإلا يبقى التقرير الحتمي. (2) رسم بطاقة PNG للنسخة الآمنة.
الحدود (سقف يومي/ساعي للذكاء الاصطناعي) تُفرض عند التقديم بالقاعدة؛ هنا خنق إضافي بين الاستدعاءات حتى ما نزاحم عملاءك على نفس سقف Broker."""
import json, os, secrets, sys, threading, time

ROOT = os.environ.get("WEB_ACTIONS_ROOT", "/opt/central")
sys.path.insert(0, os.path.join(ROOT, "web_portal"))
from actions import growth_card, web_actions as wa      # noqa: E402
from service import growth_analyze as ga                # noqa: E402

AI_GAP = float(os.environ.get("GROWTH_AI_GAP", "4"))      # ثواني بين استدعاءين للـBroker
HOST = os.environ.get("GROWTH_HOST", "app.mohammedai.tech")
FONT = os.environ.get("GROWTH_FONT") or None
FONT_BOLD = os.environ.get("GROWTH_FONT_BOLD") or None
_last = [0.0]

AI_SWEEP_SQL = ("UPDATE web.growth_analyses SET ai_status = 'failed', updated_at = now() WHERE ai_status = 'processing' AND updated_at < now() - interval '5 minutes';\n"
                "UPDATE web.growth_analyses SET ai_status = 'failed', updated_at = now() WHERE ai_status = 'pending' AND created_at < now() - interval '30 minutes';\n"
                "UPDATE web.growth_analyses SET ai_status = 'none', updated_at = now() WHERE ai_status = 'pending' AND NOT (SELECT ai_on AND analyzer_on FROM web.growth_cfg WHERE id);\n"
                "UPDATE web.growth_analyses SET png_status = 'failed', updated_at = now() WHERE png_status = 'pending' AND created_at < now() - interval '30 minutes';\n")
AI_CLAIM_SQL = ("UPDATE web.growth_analyses a SET ai_status = 'processing', updated_at = now() WHERE a.an_id = (SELECT q.an_id FROM web.growth_analyses q, web.growth_cfg c WHERE c.id AND c.analyzer_on AND c.ai_on AND q.ai_status = 'pending' "
                "ORDER BY q.created_at LIMIT 1 FOR UPDATE OF q SKIP LOCKED) RETURNING jsonb_build_object('an_id', a.an_id, 'pub', a.result_pub)::text;")
AI_DONE_SQL = "UPDATE web.growth_analyses SET ai_status = :'st', ai_text = nullif(:'txt', ''), ai_at = now(), updated_at = now() WHERE an_id = :'id'::uuid AND ai_status = 'processing';"
PNG_CLAIM_SQL = ("SELECT jsonb_build_object('an_id', a.an_id, 'pub', a.result_pub, 'day', to_char(a.created_at AT TIME ZONE 'Asia/Baghdad', 'YYYY-MM-DD'))::text FROM web.growth_analyses a, web.growth_cfg c "
                 "WHERE c.id AND c.analyzer_on AND c.reports_on AND a.png_status = 'pending' AND a.png_tries < 3 ORDER BY a.created_at LIMIT 1;")
PNG_TRY_SQL = "UPDATE web.growth_analyses SET png_tries = png_tries + 1, updated_at = now() WHERE an_id = :'id'::uuid;"
PNG_DONE_SQL = "UPDATE web.growth_analyses SET png = decode(:'b64', 'base64'), png_status = 'done', updated_at = now() WHERE an_id = :'id'::uuid AND png_status = 'pending';"
PNG_FAIL_SQL = "UPDATE web.growth_analyses SET png_status = 'failed', updated_at = now() WHERE an_id = :'id'::uuid AND png_status = 'pending' AND png_tries >= 3;"


# ---- الإحالات (v84b): رصد بالـpolling (بدون triggers). التأهل = المُحال صار مشتركاً مدفوعاً (free=false وsub_ends_at ساري، يعني المالك فعّل اشتراكه) ومرّت فترة الانتظار. لا مكافأة بدون موافقة المالك.
REF_RESOLVE_SQL = ("WITH r AS (UPDATE web.growth_ref_attr a SET referred_user_id = s.user_id FROM web.signup_requests s WHERE s.token_hash = a.token_hash AND s.status = 'done' AND s.user_id IS NOT NULL AND a.referred_user_id IS NULL AND a.status = 'registered' RETURNING a.gv) "
                   "INSERT INTO web.growth_events (ev, gv) SELECT 'signup', gv FROM r WHERE gv IS NOT NULL;\n"
                   "UPDATE web.growth_ref_attr a SET status = 'rejected', reject_reason = CASE WHEN a.referrer_id = a.referred_user_id THEN 'self' WHEN ur.tenant_id = rf.tenant_id THEN 'same_tenant' ELSE 'same_phone' END "
                   "FROM web.users ur, web.users rf WHERE a.status = 'registered' AND ur.user_id = a.referred_user_id AND rf.user_id = a.referrer_id AND (a.referrer_id = a.referred_user_id OR ur.tenant_id = rf.tenant_id OR (ur.phone IS NOT NULL AND ur.phone = rf.phone));\n"
                   "UPDATE web.growth_ref_attr a SET flags = array_append(a.flags, 'same_ip') WHERE a.status = 'registered' AND a.referred_user_id IS NOT NULL AND NOT ('same_ip' = ANY(a.flags)) "
                   "AND EXISTS (SELECT 1 FROM web.signup_requests s WHERE s.user_id = a.referrer_id AND s.ip_hash = a.ip_hash);")
REF_QUALIFY_SQL = ("UPDATE web.growth_ref_attr a SET paid_seen_at = NULL FROM web.users u WHERE a.status = 'registered' AND a.paid_seen_at IS NOT NULL AND u.user_id = a.referred_user_id AND NOT (NOT u.free AND u.sub_ends_at > now());\n"
                   "WITH p AS (UPDATE web.growth_ref_attr a SET paid_seen_at = now() FROM web.users u, web.growth_cfg c WHERE c.id AND c.referrals_on AND a.status = 'registered' AND a.paid_seen_at IS NULL AND u.user_id = a.referred_user_id AND NOT u.free AND u.sub_ends_at > now() RETURNING a.gv) "
                   "INSERT INTO web.growth_events (ev, gv) SELECT 'paid', gv FROM p WHERE gv IS NOT NULL;\n"
                   "WITH q AS (UPDATE web.growth_ref_attr a SET status = 'qualified', qualified_at = now() FROM web.users u, web.growth_cfg c WHERE c.id AND c.referrals_on AND a.status = 'registered' AND a.paid_seen_at IS NOT NULL "
                   "AND a.paid_seen_at + make_interval(days => c.ref_hold_days) <= now() AND u.user_id = a.referred_user_id AND NOT u.free AND u.sub_ends_at > now() RETURNING a.attr_id, a.referrer_id), "
                   "r AS (INSERT INTO web.growth_rewards (attr_id, referrer_id, days, credit_usd, discount_pct) SELECT q.attr_id, q.referrer_id, c.ref_days, c.ref_credit_usd, c.ref_discount_pct FROM q, web.growth_cfg c "
                   "WHERE c.id AND (c.ref_days > 0 OR c.ref_credit_usd > 0 OR c.ref_discount_pct > 0) ON CONFLICT (attr_id) DO NOTHING RETURNING reward_id) "
                   "INSERT INTO web.growth_audit (actor, action, detail) SELECT 'worker', 'ref_qualified', jsonb_build_object('attr', q.attr_id, 'rewards', (SELECT count(*) FROM r)) FROM q;")
REF_APPLY_CLAIM_SQL = ("SELECT jsonb_build_object('rid', r.reward_id, 'tid', u.tenant_id)::text FROM web.growth_rewards r JOIN web.users u ON u.user_id = r.referrer_id "
                       "WHERE r.status = 'approved' AND r.days > 0 AND r.days_applied_at IS NULL ORDER BY r.decided_at LIMIT 1;")
# نفس منطق ADMIN_RENEW_SQL لكن بعدد أيام المكافأة؛ جملة وحدة ذرّية، والحارس days_applied_at IS NULL يمنع التطبيق مرتين حتى لو انقطع العامل
REF_APPLY_SQL = ("WITH c AS (UPDATE web.growth_rewards SET days_applied_at = now() WHERE reward_id = :'rid'::uuid AND status = 'approved' AND days > 0 AND days_applied_at IS NULL RETURNING days), "
                 "n AS (SELECT greatest(coalesce(max(u.sub_ends_at), now()), now()) + make_interval(days => max(c.days)) AS e FROM web.users u, c WHERE u.tenant_id = :'tid'::uuid HAVING count(c.days) > 0), "
                 "s AS (SELECT api_admin.set_subscription(:'tid'::uuid, 'standard', 'active', n.e, 3, '{}'::jsonb) FROM n), "
                 "u AS (UPDATE web.users SET trial_ends_at = NULL, free = false, sub_ends_at = (SELECT e FROM n) WHERE tenant_id = :'tid'::uuid AND EXISTS (SELECT 1 FROM n) RETURNING 1), "
                 "f AS (UPDATE core.tenants SET features = (coalesce(features, '{}'::jsonb) - 'trial') || jsonb_build_object('web_chat', true, 'web_launch', true) WHERE tenant_id = :'tid'::uuid AND EXISTS (SELECT 1 FROM n) RETURNING 1), "
                 "a AS (INSERT INTO web.growth_audit (actor, action, detail) SELECT 'worker', 'reward_days_applied', jsonb_build_object('reward', :'rid'::uuid, 'days', c.days) FROM c RETURNING 1) "
                 "SELECT coalesce(to_char((SELECT e FROM n) AT TIME ZONE 'Asia/Baghdad', 'YYYY-MM-DD'), '') || '|' || (SELECT count(*) FROM s) || '|' || (SELECT count(*) FROM u) || '|' || (SELECT count(*) FROM f);")
REF_FINAL_SQL = ("WITH g AS (UPDATE web.growth_rewards SET status = 'granted', granted_at = now() WHERE status = 'approved' AND (days = 0 OR days_applied_at IS NOT NULL) "
                 "AND ((credit_usd = 0 AND discount_pct = 0) OR manual_done_at IS NOT NULL) RETURNING reward_id) INSERT INTO web.growth_audit (actor, action, detail) SELECT 'worker', 'reward_granted', jsonb_build_object('reward', reward_id) FROM g;")


# ---- القياس (v84c): يربط التسجيل بحسابه ويرصد أول اشتراك مدفوع (أنت فعّلته) للمصدر
SU_SQL = ("UPDATE web.growth_signups g SET user_id = s.user_id FROM web.signup_requests s WHERE s.token_hash = g.token_hash AND s.status = 'done' AND s.user_id IS NOT NULL AND g.user_id IS NULL;\n"
          "UPDATE web.growth_signups g SET paid_at = now() FROM web.users u WHERE g.paid_at IS NULL AND u.user_id = g.user_id AND NOT u.free AND u.sub_ends_at > now();")


class GDeps(wa.Deps):
    """Deps عامل الرفع لكن Broker مقيّد بعملية واحدة: llm.assist (الباقي مرفوض بالكود)."""
    def broker(self, job):
        if job.get("op") != "llm.assist" or job.get("platform") != "llm": raise RuntimeError("op not allowed (growth: llm.assist only)")
        return super().broker(job)


def process_ai(deps, say):
    deps.psql(AI_SWEEP_SQL)
    gap = AI_GAP - (time.monotonic() - _last[0])
    if gap > 0: time.sleep(min(gap, AI_GAP))
    o = deps.psql(AI_CLAIM_SQL)
    if not o: return False
    job = json.loads(o); aid, pub = job["an_id"], job["pub"]; facts = ga.facts_text(pub); st, txt = "failed", ""
    try:
        resp = deps.broker({"ctx": wa.service_ctx(deps), "host": wa.HOST, "acct": "", "params": {"text": ga.AI_ASK[:800], "context": facts[:1800]}, "idem": "gr-" + secrets.token_hex(15), "platform": "llm", "op": "llm.assist"})
        rep = ((resp or {}).get("data") or {}).get("reply") if isinstance(resp, dict) and resp.get("ok") is True else None
        ok = ga.ai_ok(rep, facts) if isinstance(rep, str) else None
        if ok: st, txt = "done", ok
        else: say("growth ai: %s" % ("reply rejected (number/claim/length)" if rep else "no reply: %s" % wa.scrub(((resp or {}).get("error") or {}).get("class") if isinstance(resp, dict) else "bad resp", 40)))
    except Exception as e: say("growth ai error: %s" % wa.scrub(e, 120))
    _last[0] = time.monotonic()
    deps.psql(AI_DONE_SQL, {"st": st, "txt": txt, "id": aid}); return True


def process_png(deps, say):
    o = deps.psql(PNG_CLAIM_SQL)
    if not o: return False
    job = json.loads(o); aid = job["an_id"]; deps.psql(PNG_TRY_SQL, {"id": aid})
    try:
        import base64
        png = growth_card.render(job["pub"], job.get("day") or "", HOST, FONT, FONT_BOLD)
        deps.psql(PNG_DONE_SQL, {"b64": base64.b64encode(png).decode(), "id": aid})
    except Exception as e:
        say("growth png: %s" % wa.scrub(e, 160)); deps.psql(PNG_FAIL_SQL, {"id": aid})      # يعيد المحاولة حتى 3 مرات ثم failed (التقرير والرابط يشتغلون بدون صورة)
    return True


def process_ref(deps, say):
    """يحلّ المُحالين الجدد، يرصد التأهل، ويطبّق أيام المكافآت الموافَق عليها (مرة وحدة لكل مكافأة)، ثم يختم اللي اكتملت."""
    deps.psql(REF_RESOLVE_SQL); deps.psql(REF_QUALIFY_SQL); busy = False
    try: deps.psql(SU_SQL)      # القياس: جدول 121 ممكن ما ينوجد قبل install (ما يوقف الإحالات)
    except Exception as e: say("growth su: %s" % wa.scrub(e, 100))
    o = deps.psql(REF_APPLY_CLAIM_SQL)
    if o:
        job = json.loads(o); r = deps.psql(REF_APPLY_SQL, {"rid": job["rid"], "tid": job["tid"]}); say("growth ref: days applied (%s)" % wa.scrub(r, 60)); busy = True
    deps.psql(REF_FINAL_SQL); return busy


def main():
    deps = GDeps(); say = lambda m: print(m, flush=True); print("web-growth started", flush=True)
    try: growth_card._imports(); growth_card.find_font(False, FONT); growth_card.find_font(True, FONT_BOLD); print("growth card: ready", flush=True)
    except growth_card.CardError as e: print("growth card: UNAVAILABLE (%s) — الصورة ما راح تُرسم والباقي يشتغل" % e, flush=True)

    def loop(step, name, idle, hot):
        warm = 0.0
        while True:
            try: busy = step(deps, say)
            except Exception as e: print("%s loop error: %s" % (name, wa.scrub(e, 200)), flush=True); busy = False
            if busy: warm = time.monotonic()
            time.sleep(hot if busy or time.monotonic() - warm < 60 else idle)
    threading.Thread(target=loop, args=(process_png, "png", 6, 1), daemon=True).start()
    threading.Thread(target=loop, args=(process_ref, "ref", 60, 5), daemon=True).start()      # الإحالات (v84b)
    loop(process_ai, "ai", 6, 0.5)


if __name__ == "__main__": main()
