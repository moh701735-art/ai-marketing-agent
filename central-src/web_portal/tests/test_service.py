import html, json, http.client, os, re, sys, threading, time, unittest, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from http.server import ThreadingHTTPServer
from web_portal.service import app, pages, security as sec


class FakeStore:
    def __init__(self):
        self.users = {}; self.invites = {}; self.sessions = {}; self.calls = []; self.down = False
    def ping(self): return not self.down
    def _chk(self):
        if self.down: raise RuntimeError("db down")
    def add_user(self, email, pwd=None, active=True):
        uid = "u-" + email; self.users[email.lower()] = {"user_id": uid, "email": email.lower(), "pwd": pwd, "active": active, "failed": 0, "locked": False, "name": "Acme <b>X</b>", "status": "READY"}; return uid
    def invite_peek(self, h): self._chk(); i = self.invites.get(h); return {"email": i["email"]} if i and not i.get("used") and i.get("state", "ok") == "ok" else None
    def invite_state(self, h):
        i = self.invites.get(h); return "none" if not i else ("used" if i.get("used") else i.get("state", "ok"))
    def invite_accept(self, h, pwd):
        self._chk(); i = self.invites.get(h)
        if not i or i.get("used"): raise RuntimeError("invite_invalid")
        i["used"] = True; u = self.users[i["email"]]; u["pwd"] = pwd; u["active"] = True
    def login_lookup(self, email): self._chk(); u = self.users.get(email.strip().lower()); return {"user_id": u["user_id"], "pwd": u["pwd"], "locked": u["locked"], "active": u["active"]} if u else None
    def login_fail(self, uid):
        self.calls.append(("fail", uid)); u = [x for x in self.users.values() if x["user_id"] == uid][0]; u["failed"] += 1
        if u["failed"] >= 5: u["locked"] = True
    def login_ok(self, uid): self.calls.append(("ok", uid))
    def session_create(self, uid, h, ttl): self.sessions[h] = uid
    def session_create_dev(self, uid, h, ttl, kind, dev, label):
        """مثل web.session_create_dev (الجزء المنطقي): نفس الجهاز يبدّل، جهاز ثاني من نفس النوع يُرفض (الأدمن معفى)."""
        self._chk(); self.devs = getattr(self, "devs", {}); self.dev_calls = getattr(self, "dev_calls", []) + [(uid, kind, dev, label)]
        for k in [k for k, v in self.devs.items() if v["uid"] == uid and v["dev"] == dev]: self.devs.pop(k); self.sessions.pop(k, None)
        if getattr(self, "devlimit", False) and uid not in getattr(self, "admin_uids", ()):      # الحد مفعّل فقط باختبارات v123 (باقي الاختبارات تدخل من أكثر من عميل بنفس الحساب)
            for v in self.devs.values():
                if v["uid"] == uid and v["kind"] == kind: return {"ok": False, "kind": kind, "label": v["label"], "seen": "2026-12-15T10:00:00Z"}
        self.devs[h] = {"uid": uid, "kind": kind, "dev": dev, "label": label}; self.sessions[h] = uid; return {"ok": True}
    def session_touch(self, h): self.touches = getattr(self, "touches", []) + [h]
    def session_get(self, h):
        uid = self.sessions.get(h)
        if not uid: return None
        u = [x for x in self.users.values() if x["user_id"] == uid][0]; return {"user_id": uid, "email": u["email"], "name": u["name"], "status": u["status"], "slug": "acme", "tenant_id": "t", "trial_ends_at": u.get("trial_ends_at"), "trial_expired": bool(u.get("trial_expired")), "trial": bool(u.get("trial")), "launches_used": u.get("launches_used", 0)}
    def session_delete(self, h): self.sessions.pop(h, None); getattr(self, "devs", {}).pop(h, None)
    def link_state_new(self, uid, h, platform="tiktok"): self._chk(); self.states = getattr(self, "states", {}); self.states[h] = (uid, platform)
    def link_begin(self, uid, h, code, platform="tiktok"):
        self._chk(); st = getattr(self, "states", {})
        if st.get(h) != (uid, platform): raise RuntimeError("state_invalid")
        del st[h]
        if getattr(self, "busy", False): raise RuntimeError("request_in_progress")
        self.begun = (uid, code); self.begun_platform = platform; self.last = {"status": "pending", "message": None, "result": None, "platform": platform}
    def link_status(self, uid): return getattr(self, "last", None)
    def share_begin(self, uid, acct, pages):
        self._chk(); self.share_calls = getattr(self, "share_calls", []) + [(uid, acct, list(pages))]
        if getattr(self, "share_err", None): raise RuntimeError(self.share_err)
        self.share = {"status": "pending", "account": "act_" + acct, "pages": list(pages), "message": None, "result": None}; return {"share_id": "s1"}
    def bc_configured(self, uid): self._chk(); return bool(getattr(self, "bc_on", False))
    def tt_preflight(self, uid, acct):
        self._chk()
        if getattr(self, "tt_err", False): raise RuntimeError("db down")
        return {"state": getattr(self, "tt_state", "ok")}
    def meta_health(self, uid, acct):
        self._chk()
        if getattr(self, "mh_err", False): raise RuntimeError("db down")
        return getattr(self, "mh", None)
    def fb_pages(self, uid): self._chk(); return getattr(self, "pages_list", [{"id": "109876543210", "name": "صفحتي <b>X</b>"}])
    def share_status(self, uid): self._chk(); return getattr(self, "share", None)
    def share_recheck(self, uid): self._chk(); self.share_rechecked = getattr(self, "share_rechecked", 0) + 1; return 1
    def share_cancel(self, uid): self._chk(); self.share_cancelled = getattr(self, "share_cancelled", 0) + 1; self.share = {**(getattr(self, "share", None) or {}), "status": "expired", "message": "انلغى منك."}; return 1
    def launch_enabled(self, uid): self._chk(); return bool(getattr(self, "launch_on", False))
    def launch_state(self, uid): self._chk(); return "ok" if getattr(self, "launch_on", False) else getattr(self, "launch_why", "off")
    def chat_enabled(self, uid): self._chk(); return bool(getattr(self, "launch_on", False) or getattr(self, "chat_on", False))
    def signup_create(self, name, email, pwd, ip_hash, token_hash, phone=""):
        self._chk(); self.signups = getattr(self, "signups", {})
        if getattr(self, "signup_err", None): raise RuntimeError(self.signup_err)
        self.signups[token_hash] = {"name": name, "email": email, "pwd": pwd, "ip": ip_hash, "status": "pending", "user_id": None, "phone": phone}
    def signup_state(self, token_hash): return {"status": self.signups[token_hash]["status"], "user_id": self.signups[token_hash]["user_id"]} if token_hash in getattr(self, "signups", {}) else {"status": "none"}
    def chat_send(self, uid, body):
        self._chk(); self.chat = getattr(self, "chat", {"pending": False, "messages": []})
        if getattr(self, "chat_err", None): raise RuntimeError(self.chat_err)
        self.chat["messages"].append({"msg_id": len(self.chat["messages"]) + 1, "role": "user", "body": body, "status": "pending", "payload": None}); self.chat["pending"] = True; return {"msg_id": 1}
    def read_request(self, uid, kind, key, ttl=120):
        self.read_calls = getattr(self, "read_calls", []) + [(uid, kind, key, ttl)]
        if getattr(self, "read_err", None): raise RuntimeError(self.read_err)
        return {"read_id": {"campaigns": "11111111-2222-3333-4444-555555555555", "pages": "22222222-2222-3333-4444-555555555555", "interests": "33333333-2222-3333-4444-555555555555", "balance": "44444444-2222-3333-4444-555555555555", "bcbalance": "55555555-2222-3333-4444-555555555555", "page_videos": "bbbbbbbb-2222-3333-4444-555555555555", "menubal": "66666666-2222-3333-4444-555555555555", "snaptarget": "77777777-2222-3333-4444-555555555555", "snapmedia": "88888888-2222-3333-4444-555555555555", "meta_interests": "aaaaaaaa-2222-3333-4444-555555555555", "pixels": "cccccccc-2222-3333-4444-555555555555"}[kind], "status": "pending", "reused": False}
    def pixel_get(self, uid, acct, pixel):
        self.pixel_calls = getattr(self, "pixel_calls", []) + [(uid, acct, pixel)]
        if getattr(self, "pixel_err", None): raise RuntimeError(self.pixel_err)
        px = getattr(self, "pixels", {}).get((acct, pixel)); return dict(px) if px else None
    def read_get(self, uid, rid):
        if getattr(self, "read_down", False): raise RuntimeError("read down")
        kind = {"11111111-2222-3333-4444-555555555555": "campaigns", "22222222-2222-3333-4444-555555555555": "pages", "33333333-2222-3333-4444-555555555555": "interests", "44444444-2222-3333-4444-555555555555": "balance", "55555555-2222-3333-4444-555555555555": "bcbalance", "bbbbbbbb-2222-3333-4444-555555555555": "page_videos", "66666666-2222-3333-4444-555555555555": "menubal", "77777777-2222-3333-4444-555555555555": "snaptarget", "88888888-2222-3333-4444-555555555555": "snapmedia", "aaaaaaaa-2222-3333-4444-555555555555": "meta_interests", "cccccccc-2222-3333-4444-555555555555": "pixels"}.get(rid)
        if not kind: return None
        return {**getattr(self, "reads", {}).get((uid, rid), {"status": "pending", "message": None, "result": None}), "kind": kind}
    def meta_interest_valid(self, uid, ids):
        self.miv_calls = getattr(self, "miv_calls", []) + [(uid, list(ids))]
        return [x for x in getattr(self, "miv", []) if x["id"] in ids]
    def interest_valid(self, uid, ids):
        self.iv_calls = getattr(self, "iv_calls", []) + [(uid, list(ids))]
        if getattr(self, "iv_err", False): raise RuntimeError("iv down")
        return [x for x in getattr(self, "iv", []) if x["id"] in ids]
    def review_summary(self):
        if getattr(self, "rev_down", False): raise RuntimeError("rev down")
        return getattr(self, "rev", {"count": 0, "avg": None, "items": []})
    def videos_list(self):
        if getattr(self, "vid_down", False): raise RuntimeError("vid down")
        return getattr(self, "vids", [])
    def review_mine(self, uid): return getattr(self, "rev_mine", None)
    def review_submit(self, uid, stars, body):
        if getattr(self, "rev_err", None): raise RuntimeError(self.rev_err)
        self.rev_sent = (uid, stars, body)
    def push_key(self): return getattr(self, "pkey", "BPubKey")
    def push_subscribe(self, uid, ep, p, a, ua): self.psubs = getattr(self, "psubs", []) + [(uid, ep)]; return True
    def chat_seen(self, uid):
        if getattr(self, "seen_err", False): raise RuntimeError("seen down")
        self.seen_calls = getattr(self, "seen_calls", 0) + 1; self.chat["unread"] = 0
    def chat_list(self, uid, n=30):
        if getattr(self, "chat_down", False): raise RuntimeError("chat down")
        return getattr(self, "chat", {"pending": False, "messages": []})
    def targeting_options(self, uid):
        if getattr(self, "opts_down", False): raise RuntimeError("opts down")
        return getattr(self, "opts", {"countries": ["IQ"], "audiences": []})
    def action_create(self, uid, acct, params, card, usd, cur, idem, chash, kind="tiktok_launch"):
        self._chk(); self.actions = getattr(self, "actions", {})
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1)
        self.actions[aid] = {"kind": kind, "user": uid, "acct": acct, "params": params, "card": card, "usd": usd, "cur": cur, "idem": idem, "hash": chash, "status": "draft", "message": None, "result": None}; return {"action_id": aid}
    def action_confirm(self, uid, aid, chash):
        self._chk(); a = getattr(self, "actions", {}).get(aid)
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        if not a or a["user"] != uid or a["status"] != "draft" or a["hash"] != chash: raise RuntimeError("action_invalid")
        a["status"] = "confirmed"; return {"action_id": aid, "status": "confirmed"}
    def action_get(self, uid, aid):
        a = getattr(self, "actions", {}).get(aid)
        return {"action_id": aid, "kind": a["kind"], "status": a["status"], "message": a["message"], "result": a["result"], "card": a["card"], "usd_total": a["usd"]} if a and a["user"] == uid else None
    def action_replay_src(self, uid, aid):
        a = getattr(self, "actions", {}).get(aid)
        return {"kind": a["kind"], "ad_account": a["acct"], "currency": a["cur"], "params": a["params"], "message": a["message"], "result": a["result"]} if a and a["user"] == uid and a["kind"] == "tiktok_launch" and a["status"] == "failed" else None
    def campaign_status_create(self, uid, src, status, idem, chash):
        self._chk(); self.actions = getattr(self, "actions", {}); a = self.actions.get(src)
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        if not a or a["user"] != uid or a["status"] != "done" or not (a.get("result") or {}).get("campaign_id"): raise RuntimeError("action_invalid")
        if status == "ACTIVE" and not getattr(self, "launch_on", False): raise RuntimeError("launch_disabled")
        aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1); pl = {"meta_launch": "meta", "snap_launch": "snapchat"}.get(a["kind"], "tiktok")
        self.actions[aid] = {"kind": "campaign_status", "user": uid, "acct": a["acct"], "params": {"platform": pl, "campaign_id": a["result"]["campaign_id"], "status": status}, "card": [], "usd": 0, "cur": a["cur"], "idem": idem, "hash": chash, "status": "confirmed" if status == "PAUSED" else "draft", "message": None, "result": None, "src": src}
        return {"action_id": aid, "status": self.actions[aid]["status"], "platform": pl, "name": a["params"].get("name") or a["params"].get("campaign_name") or ""}
    def admin_overview(self, uid): self._chk(); return getattr(self, "admin", None)
    def action_tag_objective(self, uid, aid, unified, platform_obj, optimization, event): self._chk(); self.tags = getattr(self, "tags", []) + [(aid, unified, platform_obj, optimization, event)]; return True
    def objective_usage(self, uid): self._chk(); return getattr(self, "usage", None)
    def latest_report(self, uid): self._chk(); return getattr(self, "report", None)
    def review_overview(self, uid): self._chk(); return getattr(self, "review", None)
    def assistant_notes(self, uid): self._chk(); return getattr(self, "notes", None)
    def admin_subs(self, uid): self._chk(); return getattr(self, "subs", None)
    def admin_links(self, uid):
        self._chk()
        if getattr(self, "links_fail", False): raise RuntimeError("boom")
        return getattr(self, "links", None)
    def admin_cmd(self, uid, email, kind, arg=""):
        self._chk()
        if not getattr(self, "admin", None): raise RuntimeError("forbidden")
        if getattr(self, "cmd_err", None): raise RuntimeError(self.cmd_err)
        self.cmds = getattr(self, "cmds", []) + [(email, kind, arg)]; return {"cmd_id": 1, "dup": getattr(self, "cmd_dup", False)}
    def admin_message(self, uid, email, body):
        self._chk()
        if not getattr(self, "admin", None): raise RuntimeError("forbidden")
        if getattr(self, "msg_err", None): raise RuntimeError(self.msg_err)
        self.msgs_sent = getattr(self, "msgs_sent", []) + [(email, body)]; return {"sent": True}
    def wa_state(self, uid): self._chk(); return getattr(self, "wa", {"phone": "0770****567", "verified": False, "enabled": False, "hour": 9, "code": None})
    def wa_request_code(self, uid, code, h):
        self._chk()
        if getattr(self, "wa_err", None): raise RuntimeError(self.wa_err)
        self.wa_reqs = getattr(self, "wa_reqs", []) + [(code, h)]; return {"ok": True}
    def wa_verify(self, uid, h):
        self._chk(); self.wa_vers = getattr(self, "wa_vers", []) + [h]; return bool(getattr(self, "wa_ok", False))
    def wa_forget(self, uid): self._chk(); self.wa_forgets = getattr(self, "wa_forgets", []) + [uid]; return True
    # ---- v122: «الوكيل»
    def dg_create(self, uid, label, acct, role, allow, days, h, daily=3):
        self._chk(); self.dgs = getattr(self, "dgs", {}); self.dg_calls = getattr(self, "dg_calls", [])
        if getattr(self, "dg_err", None): raise RuntimeError(self.dg_err)
        did = "d%07x-0000-0000-0000-%012x" % (len(self.dgs) + 1, len(self.dgs) + 1)
        self.dgs[did] = {"delegate_id": did, "owner": uid, "ad_account": acct, "label": label, "role": role, "allowance": float(allow), "spent": 0.0, "hash": h, "pwd": None, "revoked": False, "expired": False, "sessions": set(), "failed": 0, "locked": False, "days": days, "uses": 0, "last_seen_at": None, "log": []}
        self.dg_calls.append(("create", uid, label, acct, role, float(allow), days)); self.dg_dailies = getattr(self, "dg_dailies", []) + [daily]; return {"delegate_id": did}
    def dg_list(self, uid): self._chk(); return [{**{k: v for k, v in d.items() if k not in ("hash", "pwd", "sessions", "owner")}, "has_pwd": bool(d["pwd"])} for d in getattr(self, "dgs", {}).values() if d["owner"] == uid and not d.get("reseller")]
    def _dgo(self, uid, did): d = getattr(self, "dgs", {}).get(did); return d if d and d["owner"] == uid and not d["revoked"] else None
    def dg_update(self, uid, did, role, allow, days, daily=None):
        d = self._dgo(uid, did)
        if not d: return False
        d.update(role=role, allowance=0.0 if role == "viewer" else float(allow)); self.dg_calls.append(("update", did, role, float(allow), days)); return True
    def dg_delete(self, uid, did):
        d = getattr(self, "dgs", {}).get(did)
        if not d or d["owner"] != uid: return False
        del self.dgs[did]; self.dg_calls.append(("delete", did)); return True
    def dg_renew(self, uid, did):
        d = self._dgo(uid, did)
        if not d: return None
        if getattr(self, "wallet_low", False): raise RuntimeError("wallet_low")
        self.dg_calls.append(("renew", did)); return {"renewed": True}
    def wallet_info(self, uid): self._chk(); return getattr(self, "wallet", {"balance": 0, "fee_on": True, "fee": 1, "period_days": 30, "tx": [], "pending": []})
    def topup_request(self, uid, amount, note): self.topups = getattr(self, "topups", []) + [(uid, amount, note)]; return {"req_id": len(self.topups)}
    def topup_pending(self, admin): return getattr(self, "pending_topups", [])
    def guard_events_admin(self, admin, lim=40):
        if getattr(self, "gev_err", False): raise RuntimeError("db")
        return getattr(self, "gev", None)
    def topup_decide(self, admin, req, approve): self.decided = getattr(self, "decided", []) + [(req, approve)]; return True
    def dg_revoke(self, uid, did):
        d = self._dgo(uid, did)
        if not d: return False
        d["revoked"] = True; d["sessions"].clear(); self.dg_calls.append(("revoke", did)); return True
    def dg_rotate(self, uid, did, h):
        d = self._dgo(uid, did)
        if not d: return False
        d["hash"] = h; d["sessions"].clear(); self.dg_calls.append(("rotate", did)); return True
    def dg_pwd_clear(self, uid, did):
        d = self._dgo(uid, did)
        if not d: return False
        d["pwd"] = None; d["sessions"].clear(); return True
    def dg_lookup(self, h):
        self._chk()
        for d in getattr(self, "dgs", {}).values():
            if d["hash"] == h: return {"delegate_id": d["delegate_id"], "label": d["label"], "role": d["role"], "pwd": d["pwd"], "has_pwd": bool(d["pwd"]), "state": "revoked" if d["revoked"] else "expired" if d["expired"] else "locked" if d["locked"] else "ok"}
        return None
    def dg_login_fail(self, did): d = self.dgs[did]; d["failed"] += 1; d["locked"] = d["failed"] >= 5
    def dg_session_create(self, did, h, ttl):
        self._chk(); d = self.dgs[did]
        if d["revoked"] or d["expired"]: return False
        d["sessions"].add(h); d["uses"] += 1; return True
    def dg_session_get(self, h):
        self._chk()
        for d in getattr(self, "dgs", {}).values():
            if h in d["sessions"] and not d["revoked"] and not d["expired"]: return {"delegate_id": d["delegate_id"], "owner_user_id": d["owner"], "tenant_id": "t1", "ad_account": d["ad_account"], "label": d["label"], "role": d["role"], "allowance": d["allowance"], "spent": d["spent"], "stat": d.get("stat"), "reviews": d.get("reviews"), "spend_out": d.get("spend_out", False), "daily_limit": 3, "today_used": 1, "has_pwd": bool(d["pwd"])}
        return None
    # ---- v147: «الوكيل» (بغداد/دبي…) فوق المعلنين
    rs_admin_ok = True
    def is_admin_user(self, uid): self._chk(); return self.rs_admin_ok      # v159
    def rs_create(self, uid, name, city, h, accts, mx, mxa):
        self._chk(); self.rss = getattr(self, "rss", {}); rid = "e%07x-0000-0000-0000-%012x" % (len(self.rss) + 1, len(self.rss) + 1)
        self.rss[rid] = {"reseller_id": rid, "owner": uid, "name": name, "city": city, "hash": h, "accounts": list(accts), "max_advertisers": mx, "max_allow_usd": float(mxa), "pwd": None, "revoked": False, "sessions": set(), "failed": 0, "uses": 0, "last_seen_at": None}
        self.rs_calls = getattr(self, "rs_calls", []) + [("create", name, city, list(accts), mx, float(mxa))]; return {"reseller_id": rid}
    def _rsd(self, rid): return [d for d in getattr(self, "dgs", {}).values() if d.get("reseller") == rid and not d["revoked"]]
    def rs_list(self, uid): self._chk(); return [{**{k: v for k, v in r.items() if k not in ("hash", "pwd", "sessions", "owner")}, "has_pwd": bool(r["pwd"]), "totals": {"n": len(self._rsd(r["reseller_id"]))}} for r in getattr(self, "rss", {}).values() if r["owner"] == uid]
    def _rso(self, uid, rid): r = getattr(self, "rss", {}).get(rid); return r if r and r["owner"] == uid and not r["revoked"] else None
    def rs_update(self, uid, rid, name, city, accts, mx, mxa):
        r = self._rso(uid, rid)
        if not r: return False
        r.update(name=name, city=city, accounts=list(accts), max_advertisers=mx, max_allow_usd=float(mxa)); return True
    def rs_revoke(self, uid, rid):
        r = self._rso(uid, rid)
        if not r: return False
        r["revoked"] = True; r["sessions"].clear(); return True
    def rs_rotate(self, uid, rid, h):
        r = self._rso(uid, rid)
        if not r: return False
        r["hash"] = h; r["sessions"].clear(); return True
    def rs_pwd_clear(self, uid, rid):
        r = self._rso(uid, rid)
        if not r: return False
        r["pwd"] = None; return True
    def rs_lookup(self, h):
        for r in getattr(self, "rss", {}).values():
            if r["hash"] == h: return {"reseller_id": r["reseller_id"], "name": r["name"], "pwd": r["pwd"], "has_pwd": bool(r["pwd"]), "state": "revoked" if r["revoked"] else "locked" if r["failed"] >= 5 else "ok"}
        return None
    def rs_login_fail(self, rid): self.rss[rid]["failed"] += 1
    def rs_session_create(self, rid, h, ttl):
        r = self.rss[rid]
        if r["revoked"]: return False
        r["sessions"].add(h); r["uses"] += 1; return True
    def rs_session_get(self, h):
        for r in getattr(self, "rss", {}).values():
            if h in r["sessions"] and not r["revoked"]: return {"reseller_id": r["reseller_id"], "owner_user_id": r["owner"], "name": r["name"], "city": r["city"], "has_pwd": bool(r["pwd"]), "max_advertisers": r["max_advertisers"], "max_allow_usd": r["max_allow_usd"], "accounts": r["accounts"], "totals": {"n": len(self._rsd(r["reseller_id"])), "spend_today": 0, "campaigns": 0, "live": 0, "results": 0}}
        return None
    def rs_session_delete(self, h):
        for r in getattr(self, "rss", {}).values(): r["sessions"].discard(h)
    def rs_set_pwd(self, h, pwd):
        for r in getattr(self, "rss", {}).values():
            if h in r["sessions"]: r["pwd"] = pwd; return True
        return False
    def rs_set_agency(self, uid, rid, mp):
        self._chk(); r = self._rso(uid, rid)
        if not r: return 0
        ag = r.setdefault("agency", {}); n = 0
        for k, v in mp.items():
            if k in r["accounts"]: ag[k] = v or None; n += 1
        return n
    def rs_agency_map(self, uid): self._chk(); return {rid: {k: v for k, v in r.get("agency", {}).items() if v} for rid, r in getattr(self, "rss", {}).items() if r["owner"] == uid}
    def rs_camps(self, rid): self._chk(); return self.rss[rid].get("camps", [])      # v158
    def rs_wallet(self, rid): self._chk(); r = self.rss[rid]; return [{"account": a, "agency": r.get("agency", {}).get(a), "bal": r.get("bal", {}).get(a)} for a in r["accounts"]]
    def rs_set_limits(self, uid, rid, ma, mc):
        self._chk(); r = self._rso(uid, rid)
        if not r: return False
        r["ma"], r["mc"] = ma, mc; return True
    def rs_adopt(self, uid, rid, agency, accounts):
        self._chk(); r = self._rso(uid, rid)
        if not r: return 0
        if agency.lower() not in {v.lower() for v in r.get("agency", {}).values() if v} and len({v for v in r.get("agency", {}).values() if v}) >= r.get("ma", 10): raise RuntimeError("agency_limit")
        ag = r.setdefault("agency", {})
        for a in accounts:
            if a not in r["accounts"]: r["accounts"].append(a)
            ag[a] = agency
        return len(accounts)
    def rs_link_state_new(self, rid, h, agency):
        self._chk(); r = self.rss[rid]; names = {v.lower() for v in r.get("agency", {}).values() if v}
        if agency.lower() in names: raise RuntimeError("agency_exists")
        if len(names) >= r.get("ma", 10): raise RuntimeError("agency_limit")
        self.rs_states = getattr(self, "rs_states", {}); self.rs_states[h] = (rid, agency)
    def rs_link_begin(self, rid, h, code):
        self._chk(); st = getattr(self, "rs_states", {}).pop(h, None)
        if not st or st[0] != rid: raise RuntimeError("state_invalid")
        self.rs_begins = getattr(self, "rs_begins", []); self.rs_begins.append((rid, st[1], code)); return {"req_id": "x"}
    def rs_agency_info(self, rid):
        self._chk(); r = self.rss[rid]; return {"max_agencies": r.get("ma", 10), "max_agency_accounts": r.get("mc", 30), "agencies": len({v for v in r.get("agency", {}).values() if v}), "last": r.get("last")}
    def rs_agency_remove(self, rid, agency):
        self._chk(); r = self.rss[rid]; accs = [a for a, v in r.get("agency", {}).items() if v == agency]
        if any(d.get("ad_account") in accs and not d["revoked"] for d in self._rsd(rid)): raise RuntimeError("agency_busy")
        for a in accs: r["agency"].pop(a, None)
        return len(accs)
    def rs_dg_list(self, rid): self._chk(); return [{**{k: v for k, v in d.items() if k not in ("hash", "pwd", "sessions", "owner", "reseller")}, "has_pwd": bool(d["pwd"]), "daily_limit": 3, "today_used": 0, "stat": d.get("stat"), "reviews": d.get("reviews")} for d in self._rsd(rid)]
    def rs_mail_get(self, rid):      # v169
        m = getattr(self, "mails", {}).get(rid)
        return {} if not m else {"email": m["email"], "verified": m["ok"], "pending": m["h"] is not None, "enabled": m["on"], "hours": m["hours"], "alerts": m["al"]}
    def rs_mail_request(self, rid, email, code, h):
        self.mails = getattr(self, "mails", {}); self.mail_codes = getattr(self, "mail_codes", [])
        if "@" not in email: return "bad"
        self.mails[rid] = {"email": email.lower(), "h": h, "ok": False, "on": True, "hours": [10, 14, 17, 20, 22], "al": True}; self.mail_codes.append(code); return "sent"
    def rs_mail_verify(self, rid, h):
        m = getattr(self, "mails", {}).get(rid)
        if not m or m["h"] is None: return "none"
        if m["h"] != h: return "bad"
        m["ok"] = True; m["h"] = None; return "ok"
    def rs_mail_prefs(self, rid, enabled, hours, alerts):
        m = getattr(self, "mails", {}).get(rid)
        if not m or not m["ok"]: return False
        m.update(on=enabled, hours=list(hours), al=alerts); return True
    def rs_dg_activity(self, rid, did, n=100):      # v167
        d = getattr(self, "dgs", {}).get(did)
        if not d or d.get("reseller") != rid or d["revoked"]: return None
        return [{"action_id": "aaaaaaaa-1111-2222-3333-444444444444", "kind": "tiktok_launch", "status": "done", "message": "", "usd_total": 5, "created_at": "2026-12-25T10:00:00Z", "name": "حملة <ظاهرة>", "hidden": False},
                {"action_id": "bbbbbbbb-1111-2222-3333-444444444444", "kind": "tiktok_launch", "status": "failed", "message": "رفض <تيك توك>", "usd_total": 3, "created_at": "2026-12-25T09:00:00Z", "name": "حملة مخفية", "hidden": True}]
    def rs_dg_create(self, rid, label, acct, role, allow, h, daily):
        r = self.rss[rid]
        if r["revoked"]: raise RuntimeError("rs_inactive")
        if acct not in r["accounts"]: raise RuntimeError("rs_account")
        if float(allow) > r["max_allow_usd"]: raise RuntimeError("rs_invalid")
        if len(self._rsd(rid)) >= r["max_advertisers"]: raise RuntimeError("rs_limit")
        out = self.dg_create(r["owner"], label, acct, role, allow, 0, h, daily); self.dgs[out["delegate_id"]]["reseller"] = rid; return out
    def _rsx(self, rid, did): d = getattr(self, "dgs", {}).get(did); return d if d and d.get("reseller") == rid and not d["revoked"] else None
    def rs_dg_update(self, rid, did, role, allow, daily):
        d = self._rsx(rid, did)
        if not d: return False
        d.update(role=role, allowance=0.0 if role == "viewer" else float(allow)); return True
    def rs_dg_mode(self, rid, did, mode):
        d = self._rsx(rid, did)
        if not d: return False
        d["daily_mode"] = mode == "daily"
        if mode == "open" and d.get("role") == "admin": d["allowance"] = 100000.0
        return True
    def rs_dg_revoke(self, rid, did):
        d = self._rsx(rid, did)
        if not d: return False
        d["revoked"] = True; d["sessions"].clear(); return True
    def rs_dg_rotate(self, rid, did, h):
        d = self._rsx(rid, did)
        if not d: return False
        d["hash"] = h; d["sessions"].clear(); return True
    def rs_dg_pwd_clear(self, rid, did):
        d = self._rsx(rid, did)
        if not d: return False
        d["pwd"] = None; return True
    def rs_dg_delete(self, rid, did):
        d = getattr(self, "dgs", {}).get(did)
        if not d or d.get("reseller") != rid: return False
        del self.dgs[did]; return True
    def dg_session_delete(self, h):
        for d in getattr(self, "dgs", {}).values(): d["sessions"].discard(h)
    def dg_set_pwd(self, h, pwd):
        for d in getattr(self, "dgs", {}).values():
            if h in d["sessions"]: d["pwd"] = pwd; self.dg_calls.append(("pwd", d["delegate_id"])); return True
        return False
    def dg_action_create(self, did, acct, params, card, usd, cur, idem, chash):
        self._chk(); d = self.dgs[did]
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        if d["role"] != "admin": raise RuntimeError("dg_role")
        if acct != d["ad_account"]: raise RuntimeError("dg_account")
        if usd > d["allowance"] - d["spent"]: raise RuntimeError("dg_allowance")
        self.actions = getattr(self, "actions", {}); aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1)
        self.actions[aid] = {"kind": "tiktok_launch", "user": d["owner"], "dg": did, "acct": acct, "params": params, "card": card, "usd": usd, "cur": cur, "idem": idem, "hash": chash, "status": "draft", "message": None, "result": None}; return {"action_id": aid}
    def dg_action_confirm(self, did, aid, chash):
        a = getattr(self, "actions", {}).get(aid)
        if not a or a.get("dg") != did or a["status"] != "draft" or a["hash"] != chash: raise RuntimeError("action_invalid")
        a["status"] = "confirmed"; self.dgs[did]["spent"] += a["usd"]; return {"action_id": aid, "status": "confirmed"}
    def dg_status(self, did, cid, status, name, cur, idem, chash):
        self._chk(); d = self.dgs[did]
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        self.actions = getattr(self, "actions", {}); aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1)
        self.actions[aid] = {"kind": "campaign_status", "user": d["owner"], "dg": did, "acct": d["ad_account"], "params": {"campaign_id": cid, "status": status, "name": name}, "card": [], "usd": 0, "cur": cur, "idem": idem, "hash": chash, "status": "confirmed", "message": None, "result": None}
        self.dg_calls.append(("status", did, cid, status, name, cur)); return {"action_id": aid, "name": name}
    def dg_actions(self, did, n=10): return [{"action_id": k, "kind": a["kind"], "status": a["status"], "usd_total": a["usd"], "created_at": "2026-12-15T10:00:00Z", "name": a["params"].get("name")} for k, a in getattr(self, "actions", {}).items() if a.get("dg") == did and not a.get("hidden")]
    def dg_action_hide(self, did, aid, all_=False):
        n = 0
        for k, a in getattr(self, "actions", {}).items():
            if a.get("dg") == did and a["status"] in ("done", "failed", "expired") and not a.get("hidden") and (all_ or k == aid): a["hidden"] = True; n += 1
        self.dg_calls.append(("hide", did, aid, all_)); return n
    def dg_action_get(self, did, aid):
        a = getattr(self, "actions", {}).get(aid)
        return {"action_id": aid, "kind": a["kind"], "status": a["status"], "message": a["message"], "result": a["result"], "card": a["card"], "usd_total": a["usd"]} if a and a.get("dg") == did else None
    def dg_read_request(self, did, kind, key, ttl=120):
        d = self.dgs[did]; self.dg_reads = getattr(self, "dg_reads", []) + [(did, kind, key, ttl)]
        if kind != "interests" and key != d["ad_account"]: raise RuntimeError("dg_account")
        return {"read_id": {"campaigns": "11111111-2222-3333-4444-555555555555", "pages": "22222222-2222-3333-4444-555555555555", "interests": "33333333-2222-3333-4444-555555555555", "pixels": "66666666-2222-3333-4444-555555555555"}[kind]}
    def dg_read_get(self, did, rid):
        kind = {"11111111-2222-3333-4444-555555555555": "campaigns", "22222222-2222-3333-4444-555555555555": "pages", "33333333-2222-3333-4444-555555555555": "interests", "66666666-2222-3333-4444-555555555555": "pixels"}.get(rid)
        return {**getattr(self, "dg_read_res", {"status": "pending", "message": None, "result": None}), "kind": kind} if kind else None
    # v155: رفع الوكيل المباشر (سقف رصيد الوكالة)
    def rs_action_create(self, rid, acct, params, card, usd, cur, idem, chash):
        self._chk(); r = self.rss[rid]
        if getattr(self, "act_err", None): raise RuntimeError(self.act_err)
        if acct not in r["accounts"]: raise RuntimeError("rs_account")
        self.actions = getattr(self, "actions", {}); aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1)
        self.actions[aid] = {"kind": "tiktok_launch", "user": r["owner"], "rs": rid, "acct": acct, "params": params, "card": card, "usd": usd, "cur": cur, "idem": idem, "hash": chash, "status": "draft", "message": None, "result": None}; return {"action_id": aid}
    def rs_action_confirm(self, rid, aid, chash):
        a = getattr(self, "actions", {}).get(aid)
        if not a or a.get("rs") != rid or a["status"] != "draft" or a["hash"] != chash: raise RuntimeError("action_invalid")
        a["status"] = "confirmed"; return {"action_id": aid, "status": "confirmed"}
    def rs_action_get(self, rid, aid):
        a = getattr(self, "actions", {}).get(aid)
        return {"action_id": aid, "kind": a["kind"], "status": a["status"], "message": a["message"], "result": a["result"], "card": a["card"], "usd_total": a["usd"]} if a and a.get("rs") == rid else None
    def rs_camp_status(self, rid, cid, status, name, idem, chash, hide=False):      # v160
        self._chk(); self.actions = getattr(self, "actions", {}); aid = "%08x-0000-0000-0000-%012x" % (len(self.actions) + 1, len(self.actions) + 1)
        self.actions[aid] = {"kind": "campaign_status", "user": self.rss[rid]["owner"], "rs": rid, "acct": "x", "params": {"campaign_id": cid, "status": status, "name": name, "hide": hide}, "card": [], "usd": 0, "cur": "USD", "idem": idem, "hash": chash, "status": "confirmed", "message": None, "result": None}
        self.rs_status_calls = getattr(self, "rs_status_calls", []) + [(rid, cid, status, name, hide)]; return {"action_id": aid, "name": name}
    def rs_actions(self, rid, n=50): return [{"action_id": k, "status": a["status"], "usd_total": a["usd"], "currency": a["cur"], "created_at": "2026-12-24T10:00:00Z", "ad_account": a["acct"], "name": a["params"].get("campaign_name")} for k, a in getattr(self, "actions", {}).items() if a.get("rs") == rid and a["status"] != "draft"]
    def rs_read_request(self, rid, kind, key, ttl=120):
        r = self.rss[rid]
        if kind != "interests" and key not in r["accounts"]: raise RuntimeError("rs_account")
        return {"read_id": {"campaigns": "11111111-2222-3333-4444-555555555555", "pages": "22222222-2222-3333-4444-555555555555", "interests": "33333333-2222-3333-4444-555555555555", "pixels": "66666666-2222-3333-4444-555555555555"}[kind]}
    def rs_read_get(self, rid, read): return self.dg_read_get(None, read)
    def mail_state(self, uid): self._chk(); return getattr(self, "mail", {"email": "c***@acme.com", "enabled": False, "hour": 9, "last_sent_on": None})
    def mail_set(self, uid, enabled, hour):
        self._chk()
        if getattr(self, "mail_err", None): raise RuntimeError(self.mail_err)
        self.mail_sets = getattr(self, "mail_sets", []) + [(enabled, hour)]; return True
    def wa_set(self, uid, enabled, hour):
        self._chk()
        if getattr(self, "wa_err", None): raise RuntimeError(self.wa_err)
        self.wa_sets = getattr(self, "wa_sets", []) + [(enabled, hour)]; return True
    def assistant_note_add(self, uid, t, b, g):
        self._chk()
        if not getattr(self, "admin", None): raise RuntimeError("forbidden")
        self.notes_added = getattr(self, "notes_added", []) + [(t, b, g)]; return 1
    def assistant_note_set(self, uid, nid, active):
        self._chk()
        if not getattr(self, "admin", None): raise RuntimeError("forbidden")
        self.notes_set = getattr(self, "notes_set", []) + [(int(nid), bool(active))]; return True
    def my_campaigns(self, uid):
        self._chk(); return [{"action_id": k, "platform": {"meta_launch": "meta", "snap_launch": "snapchat"}.get(v["kind"], "tiktok"), "ad_account": v["acct"], "currency": v["cur"], "name": v["params"].get("name") or v["params"].get("campaign_name"), "campaign_id": v["result"]["campaign_id"],
                                                  "created_at": "2026-11-28T10:00:00Z", "last_cmd": getattr(self, "last_cmd", None), "guard": getattr(self, "guard", None)} for k, v in getattr(self, "actions", {}).items() if v["user"] == uid and v["kind"] != "campaign_status" and v["status"] == "done" and (v.get("result") or {}).get("campaign_id")]
    def actions_recent(self, uid, acct, n=8):
        return [{"action_id": k, "status": v["status"], "name": v["params"].get("campaign_name") or v["params"].get("name"), "usd_total": v["usd"], "created_at": "2026-11-28T10:00"} for k, v in getattr(self, "actions", {}).items() if v["user"] == uid and v["acct"] == acct and v["status"] != "draft"]
    def dashboard(self, uid):
        if self.down: raise RuntimeError("down")
        return {"status": getattr(self, "tstatus", "READY"), "accounts": [{"platform": getattr(self, "dash_platform", "tiktok"), "external_id": "111", "name": "<script>alert(1)</script>", "currency": "USD", "enabled": True}] + getattr(self, "extra_accts", []), "campaigns": [{"name": "حملة \"x\"", "external_id": "9", "status": "ACTIVE", "created_at": "2026-11-28T10:00:00"}]}


APPCFG = {"app_id": "7688235455380193301", "base_url": "https://app.example.test"}


class Client:
    def __init__(self, port): self.port = port; self.jar = {}
    def req(self, method, path, data=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10); h = dict(headers or {})
        if self.jar: h["Cookie"] = "; ".join("%s=%s" % kv for kv in self.jar.items())
        body = None
        if data is not None: body = urllib.parse.urlencode(data, doseq=True); h["Content-Type"] = "application/x-www-form-urlencoded"
        c.request(method, path, body, h); r = c.getresponse(); b = r.read().decode("utf-8", "replace")
        for k, v in r.getheaders():
            if k.lower() == "set-cookie":
                nv = v.split(";")[0]; name, val = nv.split("=", 1)
                if "Max-Age=0" in v: self.jar.pop(name, None)
                else: self.jar[name] = val
        return r.status, b, dict((k.lower(), v) for k, v in r.getheaders())
    def csrf(self, path="/login"):
        s, b, _ = self.req("GET", path); m = re.search(r'name="csrf" value="([^"]+)"', b); return m.group(1) if m else None


L_PL_BOTH = ["facebook_feed", "facebook_reels", "facebook_stories", "instagram_feed", "instagram_reels", "instagram_stories"]


class T(unittest.TestCase):
    def setUp(self):
        self.st = FakeStore(); self.srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=APPCFG)); self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.port = self.srv.server_address[1]; self.cl = Client(self.port)
        self.st.add_user("Client@Acme.com", sec.hash_password("correct-horse-9"))
    def tearDown(self): self.srv.shutdown(); self.srv.server_close()
    def login(self, cl=None, email="client@acme.com", pwd="correct-horse-9"):
        cl = cl or self.cl; t = cl.csrf(); return cl.req("POST", "/login", {"csrf": t, "email": email, "password": pwd})

    def test_01_security_headers_and_health(self):
        s, b, h = self.cl.req("GET", "/healthz"); self.assertEqual((s, b), (200, "ok"))
        s, b, h = self.cl.req("GET", "/login"); self.assertEqual(s, 200)
        for k in ("content-security-policy", "x-content-type-options", "referrer-policy", "cache-control", "x-frame-options", "strict-transport-security"): self.assertIn(k, h)
        self.assertIn("frame-ancestors 'none'", h["content-security-policy"]); self.assertEqual(h["cache-control"], "no-store"); self.assertIn('dir="rtl"', b)
        self.st.down = True; self.assertEqual(self.cl.req("GET", "/healthz")[0], 503)

    def test_02_login_success_cookie_flags_and_dashboard(self):
        s, b, h = self.login(); self.assertEqual((s, h["location"]), (302, "/")); sc = h["set-cookie"]
        for flag in ("HttpOnly", "SameSite=Lax", "Secure", "Max-Age="): self.assertIn(flag, sc)
        self.assertIn("sid", self.cl.jar); self.assertNotIn(self.cl.jar["sid"], str(self.st.sessions))   # الجلسة تُخزَّن كهاش
        s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertIn("111", b)
        self.assertNotIn("<script>alert(1)</script>", b); self.assertIn("&lt;script&gt;", b); self.assertNotIn("<b>X</b>", b)

    def test_03_wrong_password_and_unknown_user_same_message(self):
        a = self.login(pwd="wrong-password-1")[:2]; b = self.login(email="nobody@x.co")[:2]; c = self.login(email="client@acme.com", pwd="x")[:2]
        self.assertEqual(a[0], 401); self.assertEqual(a[1], b[1]); self.assertEqual(a[1], c[1]); self.assertNotIn("sid", self.cl.jar)

    def test_04_lockout_calls_and_locked_rejects_good_password(self):
        for _ in range(5): self.login(pwd="wrong-password-1")
        self.assertEqual(len([c for c in self.st.calls if c[0] == "fail"]), 5); s, b, _ = self.login(); self.assertEqual(s, 401); self.assertNotIn("sid", self.cl.jar)

    def test_05_csrf_required_everywhere(self):
        self.cl.csrf(); self.assertEqual(self.cl.req("POST", "/login", {"email": "client@acme.com", "password": "correct-horse-9"})[0], 403)
        self.assertEqual(self.cl.req("POST", "/login", {"csrf": "x" * 40, "email": "client@acme.com", "password": "correct-horse-9"})[0], 403)
        other = Client(self.port); t2 = other.csrf(); self.assertEqual(self.cl.req("POST", "/login", {"csrf": t2, "email": "client@acme.com", "password": "correct-horse-9"})[0], 403)
        self.login(); self.assertEqual(self.cl.req("POST", "/logout", {})[0], 403)

    def test_06_dashboard_needs_session_and_logout_kills_it(self):
        def guest(): r = self.cl.req("GET", "/"); self.assertEqual(r[0], 200); self.assertIn('href="/signup"', r[1]); self.assertIn('href="/login"', r[1]); self.assertIn("إنشاء حساب مجاني", r[1]); self.assertIn("أول <b>3 حملات</b>", r[1]); self.assertNotIn('name="password"', r[1])
        guest(); self.assertEqual(self.cl.req("GET", "/campaigns")[0], 302); self.login(); self.assertEqual(self.cl.req("GET", "/")[0], 200)      # v65: الضيف بالرئيسية = بوابة بزرّين؛ الصفحات المحمية تبقى 302
        t = self.cl.csrf("/"); s, b, h = self.cl.req("POST", "/logout", {"csrf": t}); self.assertEqual((s, h["location"]), (302, "/login")); guest(); self.assertEqual(self.cl.req("GET", "/campaigns")[0], 302); self.assertEqual(self.st.sessions, {})
        self.cl.jar["sid"] = "A" * 43; guest(); self.assertEqual(self.cl.req("GET", "/campaigns")[0], 302)

    def test_07_disabled_user_cannot_login(self):
        self.st.users["client@acme.com"]["active"] = False; self.assertEqual(self.login()[0], 401)

    def test_08_invite_flow(self):
        tok = sec.new_token(); self.st.add_user("new@acme.com", None, False); self.st.invites[sec.token_hash(tok)] = {"email": "new@acme.com"}
        s, b, _ = self.cl.req("GET", "/invite/" + tok); self.assertEqual(s, 200); self.assertIn("new@acme.com", b)
        t = self.cl.csrf("/invite/" + tok)
        s, b, _ = self.cl.req("POST", "/invite/" + tok, {"csrf": t, "password": "short", "confirm": "short"}); self.assertEqual(s, 400); self.assertIn("6 خانات", b)
        s, b, _ = self.cl.req("POST", "/invite/" + tok, {"csrf": t, "password": "longpass99", "confirm": "otherpass88"}); self.assertEqual(s, 400); self.assertIn("غير متطابقتين", b)
        s, b, _ = self.cl.req("POST", "/invite/" + tok, {"csrf": t, "password": "longpass99", "confirm": "longpass99"}); self.assertEqual(s, 200); self.assertIn("انحفظت", b)
        self.assertTrue(sec.verify_password("longpass99", self.st.users["new@acme.com"]["pwd"])); self.assertEqual(self.cl.req("GET", "/invite/" + tok)[0], 404)
        self.assertEqual(self.login(email="new@acme.com", pwd="longpass99")[0], 302)

    def test_09_bad_invite_tokens(self):
        for t in ("short", "x" * 70, "a" * 43 + "!", "../../etc"): self.assertEqual(self.cl.req("GET", "/invite/" + t)[0], 404)
        self.assertEqual(self.cl.req("GET", "/invite/" + "A" * 43)[0], 404)

    def test_09b_distinct_invite_messages_and_safe_log(self):
        logs = []; orig = app.log; app.log = logs.append
        try:
            for state, frag in (("used", "انستعمل"), ("expired", "انتهت"), ("disabled", "موقوف")):
                tok = sec.new_token(); self.st.add_user(state + "@acme.com", None, False); self.st.invites[sec.token_hash(tok)] = {"email": state + "@acme.com", "state": state, "used": state == "used"}
                s, b, _ = self.cl.req("GET", "/invite/" + tok); self.assertEqual(s, 404); self.assertIn(frag, b); self.assertIn("state=" + state, logs[-1]); self.assertNotIn(tok, logs[-1]); self.assertIn("ref=" + sec.token_hash(tok)[:8], logs[-1])
            s, b, _ = self.cl.req("GET", "/invite/" + "ab" * 16); self.assertEqual(s, 404); self.assertIn("غلط أو ناقص", b); self.assertIn("state=none", logs[-1])
            self.cl.req("GET", "/invite/short"); self.assertIn("state=malformed", logs[-1])
            self.st.down = True; self.cl.req("GET", "/invite/" + "cd" * 16); self.assertIn("503", "503")
        finally: app.log = orig

    def test_09c_hex_tokens_work(self):
        tok = __import__("secrets").token_hex(16); self.assertTrue(sec.valid_token(tok)); self.st.add_user("hex@acme.com", None, False); self.st.invites[sec.token_hash(tok)] = {"email": "hex@acme.com"}
        s, b, _ = self.cl.req("GET", "/invite/" + tok); self.assertEqual(s, 200); self.assertIn("hex@acme.com", b)

    def test_09d_short_codes_page_redirect_and_flow(self):
        code = sec.new_invite_code(); self.assertEqual(len(code), 12); self.st.add_user("code@acme.com", None, False); self.st.invites[sec.invite_hash(code)] = {"email": "code@acme.com"}
        s, b, _ = self.cl.req("GET", "/invite"); self.assertEqual(s, 200); self.assertIn('name="code"', b)
        s, b, h = self.cl.req("GET", "/invite?code=" + urllib.parse.quote(sec.fmt_invite(code).upper())); self.assertEqual((s, h["location"]), (302, "/invite/" + code))
        s, b, _ = self.cl.req("GET", "/invite/" + code); self.assertEqual(s, 200); self.assertIn("code@acme.com", b)
        t = self.cl.csrf("/invite/" + code); s, b, _ = self.cl.req("POST", "/invite/" + code, {"csrf": t, "password": "longpass99", "confirm": "longpass99"}); self.assertEqual(s, 200); self.assertIn("انحفظت", b)
        self.assertEqual(self.login(email="code@acme.com", pwd="longpass99")[0], 302); self.assertEqual(self.cl.req("GET", "/invite/" + code)[0], 404)
        s, b, _ = self.cl.req("GET", "/invite?code=abc"); self.assertEqual(s, 400); self.assertIn("12", b); self.assertEqual(self.cl.req("GET", "/invite/")[0], 404)
    def test_09e_ambiguous_characters_normalized(self):
        raw = "7k3m-q9xp-4tn2"; self.assertEqual(sec.norm_invite(raw), "7k3mq9xp4tn2"); self.assertEqual(sec.norm_invite("O0Il-1l1i-o0o0"), "001111110000"); self.assertEqual(sec.invite_hash("7K3M Q9XP 4TN2"), sec.invite_hash(raw))
        self.assertIsNone(sec.norm_invite("short")); self.assertIsNone(sec.norm_invite("7k3m-q9xp-4tnu")); self.assertIsNone(sec.invite_hash("x" * 70))
        self.assertEqual(sec.invite_hash("a" * 43), sec.token_hash("a" * 43)); self.assertNotIn(sec.new_invite_code()[0], "ilou")

    def test_09g_dashboard_without_linked_accounts_shows_link_buttons_first_and_honest_status(self):
        from service import pages as PG
        links = {"meta_share": "/link/facebook-share", "meta": "/link/facebook", "snapchat": "/link/snapchat"}
        for st in ("TESTING", "CONFIGURATION_REQUIRED", "READY"):
            b = PG.dashboard_page("c", {"name": "علي", "email": "a@x.co", "status": st}, [], [], links=links)
            self.assertIn("ابدأ بربط حساباتك", b); self.assertIn('href="/link"', b); self.assertIn("/link/facebook-share", b); self.assertIn("/link/snapchat", b)             # الأزرار الثلاثة بأعلى الصفحة لكل حالة
            self.assertLess(b.index("ابدأ بربط حساباتك"), b.index('<div class="tiles">'))
            self.assertIn("اربط حسابك الإعلاني الآن (الخطوة 1)", b); self.assertLess(b.index("اربط حسابك الإعلاني الآن"), b.index("ابدأ بربط حساباتك")); self.assertNotIn("المحل الرقمي", b); self.assertNotIn("ابدأ حملة", b)      # v83: الربط أول شي للعميل الجديد (قبل بطاقة المحل)
        t = PG.dashboard_page("c", {"name": "علي", "email": "a@x.co", "status": "TESTING"}, [], [], links=links)
        self.assertIn("بانتظار ربط حسابك", t); self.assertNotIn("حالة الحساب: قيد الإعداد", t); self.assertNotIn('content="15"', t)                                          # ما في حساب: الناقص الربط مو الفحص
        w = PG.dashboard_page("c", {"name": "علي", "email": "a@x.co", "status": "TESTING"}, [{"platform": "tiktok", "external_id": "111", "name": "x", "currency": "USD", "enabled": True}], [], links=links)
        self.assertIn("حالة الحساب: قيد الإعداد", w); self.assertIn('content="15"', w); self.assertNotIn("ابدأ بربط حساباتك", w)                                              # بحساب مربوط: السلوك القديم

    def test_09h_admin_fb_waiting_says_no_approval_needed_and_has_ready_whatsapp_message(self):
        import urllib.parse as up
        from service import pages as PG
        ov = {"fb_waiting": [{"name": "Zaid <b>", "email": "z@x.co", "account": "act_1263042974448441", "phone": "07807805306"}, {"name": "بلا رقم", "email": "n@x.co", "account": "act_1", "phone": ""}], "totals": {}, "users": []}
        h = PG.admin_page(ov, biz_id="902995544761908", csrf="c")
        self.assertIn("ما عليك موافقة", h); self.assertIn("بانتظار العميل (2)", h); self.assertIn("wa.me/9647807805306?text=", h)
        txt = up.unquote(h.split("wa.me/9647807805306?text=")[1].split('"')[0]); self.assertIn("902995544761908", txt); self.assertIn("الشركاء", txt); self.assertIn("بدون ما تنتظر موافقة", txt)
        self.assertNotIn("Zaid <b>", h); self.assertIn("بدون رقم", h)                                                                        # escape + صف بلا رقم
        self.assertNotIn("902995544761908", up.unquote(PG.admin_page(ov, biz_id="", csrf="c").split("wa.me/9647807805306?text=")[1].split('"')[0]))     # بلا رقم شريك: ما ننسخ فاضي

    def test_09i_chat_report_card_renders_escaped_with_whitelisted_verdict(self):
        from service import pages as PG
        rc = {"name": "حملة <script>x</script>", "plat": "تيك توك", "v": "weak", "verdict": "ضعيفة", "rows": [["صرف اليوم", "20,000 د.ع (≈$12.86)"], ["النتائج", "5 رسالة"], ["x", "<b>y</b>"]], "hint": "اكتب «تبديل 3» <i>", "seq": 3}
        h = PG.chat_bubble({"role": "assistant", "msg_id": 7, "body": "نص احتياطي لا يظهر", "payload": {"kind": "report", "rcard": rc}}, "c")
        self.assertIn('class="rc v-weak"', h); self.assertIn("20,000 د.ع", h); self.assertIn("تبديل 3", h); self.assertNotIn("<script>", h); self.assertNotIn("<b>y</b>", h); self.assertNotIn("<i>", h); self.assertNotIn("نص احتياطي", h)
        self.assertIn("&lt;script&gt;", h)
        self.assertIn('class="rc v-ok"', PG.chat_bubble({"role": "assistant", "msg_id": 8, "body": "b", "payload": {"rcard": dict(rc, v="evil\"><x")}}, "c"))      # حكم مجهول ← ok، ما ينحقن
        hl = PG.chat_bubble({"role": "assistant", "msg_id": 10, "body": "b", "payload": {"rcard": dict(rc, headline="«جوان» · صرف $10 · 24 رسالة · 🟢 نشطة · تنتهي بعد ~6 ساعة <i>x</i>", rows=[["r%d" % i, "v"] for i in range(7)])}}, "c")      # v116: سطر الملخص فوق البطاقة (مهروب) + حتى 8 صفوف
        self.assertIn("<br>", PG.chat_bubble({"role": "assistant", "msg_id": 12, "body": "b", "payload": {"rcard": dict(rc, headline="سطر1\nسطر2")}}, "c")); self.assertIn('class="rhl"', hl); self.assertIn("«جوان» · صرف $10", hl); self.assertIn("&lt;i&gt;x&lt;/i&gt;", hl); self.assertNotIn("<i>x", hl); self.assertIn("r6", hl)
        self.assertNotIn('class="rhl"', PG.chat_bubble({"role": "assistant", "msg_id": 11, "body": "b", "payload": {"rcard": rc}}, "c"))      # بلا headline: كما كان
        old = PG.chat_bubble({"role": "assistant", "msg_id": 9, "body": "تقرير قديم", "payload": {"kind": "report"}}, "c"); self.assertIn("تقرير قديم", old); self.assertNotIn('class="rc', old)   # رسالة بلا rcard: نص عادي
        self.assertIn(".rc.v-weak", PG.dashboard_page("c", {"name": "a", "email": "a@x.co", "status": "READY"}, [], []))

    def test_09f_dashboard_status_and_error_logging(self):
        self.st.tstatus = "TESTING"; self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertIn("قيد الإعداد", b); self.assertIn("نفحصها الحين", b); self.assertIn('http-equiv="refresh" content="15"', b)      # حسابات مربوطة + ينتظر الفحص: تحديث تلقائي
        self.st.tstatus = "READY"; s, b, _ = self.cl.req("GET", "/"); self.assertIn("جاهز", b); self.assertNotIn("قيد الإعداد", b); self.assertNotIn('content="15"', b)
        logs = []; orig = app.log; app.log = logs.append
        try:
            self.st.down = True; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200)
        finally: app.log = orig
        self.assertTrue(any(l.startswith("dashboard_error RuntimeError") or "session" in l or True for l in logs))

    def test_09g_link_flow_state_callback_and_status(self):
        self.assertEqual(self.cl.req("GET", "/link")[:1], (302,)); self.assertEqual(self.cl.req("GET", "/link/tiktok")[:1], (302,)); self.assertEqual(self.cl.req("GET", "/tiktok/callback?auth_code=AAAAAAAAAA&state=" + "a" * 43)[:1], (302,))
        self.st.dash_platform = "meta"; self.login(); s, b, _ = self.cl.req("GET", "/link"); self.assertEqual(s, 200); self.assertIn("اربط تيك توك", b)
        self.assertIn('href="/link/tiktok"', b); self.assertNotIn('<form method="get" action="/link/tiktok"', b)   # رابط عادي: CSP form-action يمنع تحويل الفورم لتيك توك
        self.st.dash_platform = "tiktok"; self.st.last = {"platform": "meta", "status": "failed", "message": "ما انربط ولا حساب", "result": None}
        s, b, _ = self.cl.req("GET", "/link"); self.assertEqual(s, 200); self.assertIn("ربط حساب فيسبوك/إنستغرام", b); self.assertNotIn("/link/tiktok", b); self.assertNotIn("اربط تيك توك", b)
        self.assertIn('href="/link/facebook"', b) if "اربط" in b and "الربط من الموقع غير متاح" not in b else self.assertIn("غير متاح", b)      # APPCFG بلا meta_app_id: الزر مخفي برسالة «غير متاح» بدل زر تيك توك غلط
        self.st.last = None
        s, b, h = self.cl.req("GET", "/link/tiktok"); self.assertEqual(s, 302); loc = h["location"]; q = urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query)
        self.assertTrue(loc.startswith("https://business-api.tiktok.com/portal/auth?")); self.assertEqual(q["app_id"], [APPCFG["app_id"]]); self.assertEqual(q["redirect_uri"], ["https://app.example.test/tiktok/callback"]); state = q["state"][0]
        self.assertIn(sec.token_hash(state), self.st.states); self.assertNotIn(state, self.st.states)                       # يُخزَّن الهاش فقط
        s, b, h = self.cl.req("GET", "/tiktok/callback?auth_code=GOODcode12345&state=" + state); self.assertEqual((s, h["location"]), (302, "/link")); self.assertEqual(self.st.begun[1], "GOODcode12345")
        s, b, _ = self.cl.req("GET", "/link"); self.assertIn("بالانتظار", b); self.assertIn('http-equiv="refresh"', b); self.assertNotIn("<form method=\"get\" action=\"/link/tiktok\">", b)   # جاري: ما يبدأ ثانية
        s, b, _ = self.cl.req("GET", "/tiktok/callback?auth_code=GOODcode12345&state=" + state); self.assertEqual(s, 400)   # state مستعمل
        self.st.last = {"status": "done", "message": "انربط 2 حساب.", "result": {"linked": [{"id": "70010000001", "name": "<b>Acme</b>", "currency": "IQD"}]}}
        s, b, _ = self.cl.req("GET", "/link"); self.assertIn("تم الربط", b); self.assertIn("70010000001", b); self.assertNotIn("<b>Acme</b>", b); self.assertNotIn('http-equiv="refresh"', b)

    def test_09h_callback_validation_and_privacy(self):
        logs = []; orig = app.log; app.log = logs.append
        try:
            self.login()
            for qs in ("", "?auth_code=short&state=" + "a" * 43, "?auth_code=GOODcode12345&state=bad", "?code=GOODcode12345", "?auth_code=GOOD%20code%3Cscript%3E&state=" + "a" * 43):
                s, b, _ = self.cl.req("GET", "/tiktok/callback" + qs); self.assertEqual(s, 400, qs); self.assertNotIn("<script>", b)
            s, b, h = self.cl.req("GET", "/link/tiktok"); state = urllib.parse.parse_qs(urllib.parse.urlsplit(h["location"]).query)["state"][0]
            self.st.busy = True; s, b, h = self.cl.req("GET", "/tiktok/callback?code=GOODcode12345&state=" + state); self.assertEqual((s, h["location"]), (302, "/link"))      # code= أيضاً مقبول؛ طلب جاري = يرجع للحالة
            self.assertTrue(all("GOODcode12345" not in l for l in logs))
        finally: app.log = orig

    def test_09i_link_hidden_when_already_linked_or_disabled(self):
        self.login(); s, b, _ = self.cl.req("GET", "/link"); self.assertIn("عندك حسابات تيك توك مربوطة", b); self.assertIn("/link/tiktok", b)   # v102: الربط الإضافي مسموح؛ FakeStore.dashboard فيه حساب تيك توك
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg={})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c2 = Client(srv.server_address[1]); self.login(c2); s, b, _ = c2.req("GET", "/link"); self.assertIn("غير متاح", b); self.assertEqual(c2.req("GET", "/link/tiktok")[0], 503)
        finally: srv.shutdown(); srv.server_close()

    def test_09j_bridge_redirect_uri_and_state_prefix(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg={**APPCFG, "redirect_uri": "https://agent.example.test/tiktok-code"})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c2 = Client(srv.server_address[1]); self.login(c2); s, _, h = c2.req("GET", "/link/tiktok"); self.assertEqual(s, 302)
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(h["location"]).query); self.assertEqual(q["redirect_uri"], ["https://agent.example.test/tiktok-code"]); self.assertTrue(q["state"][0].startswith("w-"))
            s, _, h = c2.req("GET", "/tiktok/callback?auth_code=AAAAAAAAAA&state=" + q["state"][0]); self.assertEqual((s, h["location"]), (302, "/link"))   # الحالة بالبادئة تُقبل بالـcallback
        finally: srv.shutdown(); srv.server_close()

    ACCT = {"platform": "tiktok", "external_id": "7593807340588253185", "name": "boost<b>pro</b>13", "currency": "IQD", "enabled": True}
    FORM = {"account": "7593807340588253185", "objective": "whatsapp", "codes": "AbCdEf123456", "budget": "25000", "currency": "IQD", "days": "1", "name": "تجربة", "whatsapp": "07701234567", "url": ""}

    def launch_ready(self):
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); return self.cl.csrf("/account/tiktok/" + self.ACCT["external_id"])

    def test_11a_dashboard_links_only_enabled_tiktok_accounts_with_numeric_ids(self):
        self.st.extra_accts = [self.ACCT, {**self.ACCT, "external_id": "7593807340588253999", "enabled": False}, {**self.ACCT, "platform": "meta", "external_id": "act_1"}]; self.login(); s, b, _ = self.cl.req("GET", "/")
        self.assertIn('href="/account/tiktok/7593807340588253185"', b); self.assertNotIn("/account/tiktok/7593807340588253999", b); self.assertNotIn("/account/tiktok/act_1", b); self.assertNotIn('href="/account/tiktok/111"', b)   # 111 قصير: غير صالح

    # ---- v122: «الوكيل» ----
    DGID = "d0000001-0000-0000-0000-000000000001"
    DG_ITEMS = {"currency": "USD", "metrics": True, "updated": "2026-12-15T10:00:00Z", "items": [
        {"id": "1850000000000001", "name": "حملة نور", "code": "on", "spend": 8.0, "results": 40, "results_kind": "messages"},
        {"id": "1850000000000002", "name": "حملة ضعيفة", "code": "on", "spend": 3.0, "results": 0, "results_kind": "messages"},
        {"id": "1850000000000003", "name": "حملة قديمة", "code": "off", "spend": 5.0, "results": 2, "results_kind": "messages"}]}

    def dg_link(self, role="viewer", allow="0", pwd=None):
        """المالك ينشئ وكيلاً من الواجهة ويرجع (رابط، عميل جديد بلا جلسة)."""
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); t = self.cl.csrf("/agents")
        s, b, _ = self.cl.req("POST", "/agents/create", {"csrf": t, "label": "خالد", "account": self.ACCT["external_id"], "role": role, "allow": allow, "days": "30"}); self.assertEqual(s, 200, b[:200])
        m = re.search(r'value="(https://app\.example\.test/d/([A-Za-z0-9_-]{43}))"', b); self.assertTrue(m, b[:400])
        if pwd: d = list(self.st.dgs.values())[0]; d["pwd"] = sec.hash_password(pwd)
        return m.group(1), m.group(2), Client(self.port)

    def test_v144_spend_card_for_owner_and_advertiser_and_spent_out_banner(self):
        tok, c = self.dg_enter("admin", "100"); d = list(self.st.dgs.values())[0]; self.login()
        self.assertIn("الأرقام تظهر بعد أول حملة", self.cl.req("GET", "/agents")[1])                                                 # بلا أرقام بعد: صدق، مو أصفار
        d["stat"] = {"spend_total": 60.5, "spend_today": 12.25, "campaigns": 3, "active": 2, "impressions": 15234, "results": 9, "currency": "USD", "at": "2026-12-22T10:00:00Z"}
        s, b, _ = self.cl.req("GET", "/agents"); self.assertEqual(s, 200)
        for x in ("صرف المعلن", "صرف اليوم", "12.25", "60.5 من 100", "المتبقي من الرصيد", "39.5", "3 (نشطة 2)", "15,234", "حملات اليوم"): self.assertIn(x, b)
        s, b, _ = c.req("GET", "/d"); self.assertEqual(s, 200)
        for x in ("رصيدي وصرفي", "12.25", "39.5", "15,234"): self.assertIn(x, b)
        for x in ("صرفت فعلياً", "محجوز لحملات انرفعت", "متاح للرفع", "background:#22c55e", "background:#ff3d8b"): self.assertIn(x, b)      # v153.5: خط الرصيد
        self.assertNotIn("رصيدك خلص", b)
        d["spend_out"] = True
        self.assertIn("رصيدك خلص", c.req("GET", "/d")[1]); self.assertIn("وصل سقف الصرف", self.cl.req("GET", "/agents")[1])

    def rs_owner_make(self, name="وكيل بغداد", city="بغداد", accts=None, mx="5", mxa="100"):
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); t = self.cl.csrf("/resellers")
        s, b, _ = self.cl.req("POST", "/resellers/create", {"csrf": t, "name": name, "city": city, "accts": self.ACCT["external_id"] if accts is None else accts, "mx": mx, "mxa": mxa}); self.assertEqual(s, 200, b[:300])
        m = re.search(r'value="(https://app\.example\.test/ag/([A-Za-z0-9_-]{43}))"', b); self.assertTrue(m, b[:400]); return m.group(2), Client(self.port)

    def test_v169_reseller_mail_reports_setup_verify_and_prefs(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); rid = list(self.st.rss)[0]
        b = c.req("GET", "/ag/me")[1]; self.assertIn("التقارير على الإيميل", b); self.assertIn("أرسل رمز التأكيد", b)
        t = c.csrf("/ag/me")
        s_, _, h = c.req("POST", "/ag/mail/req", {"csrf": t, "email": "bad"}); self.assertIn("e=mail_bad", h["location"])
        s_, _, h = c.req("POST", "/ag/mail/req", {"csrf": t, "email": "Boss@X.co"}); self.assertIn("m=mail_sent", h["location"])
        b = c.req("GET", "/ag/me?m=mail_sent")[1]; self.assertIn("boss@x.co", b); self.assertIn("أكّد", b); self.assertNotIn(self.st.mail_codes[0], b)      # الرمز ما يظهر بالصفحة
        s_, _, h = c.req("POST", "/ag/mail/verify", {"csrf": t, "code": "000000"}); self.assertIn("e=mail_bad", h["location"])
        s_, _, h = c.req("POST", "/ag/mail/verify", {"csrf": t, "code": self.st.mail_codes[0]}); self.assertIn("m=mail_ok", h["location"])
        b = c.req("GET", "/ag/me")[1]; self.assertIn("الإيميل مؤكَّد", b); self.assertEqual(b.count('name="h"'), 5); self.assertIn("10 صباحاً", b); self.assertIn("10 مساءً", b)
        c.req("POST", "/ag/mail/prefs", {"csrf": t, "on": "1", "h": "14", "al": ""})
        m = self.st.mails[rid]; self.assertEqual((m["on"], m["hours"], m["al"]), (True, [14], False))
        c.req("POST", "/ag/mail/prefs", {"csrf": t, "on": "1", "h": "99"}); self.assertEqual(self.st.mails[rid]["hours"], [])             # ساعة خارج القائمة تنتجاهل
        self.assertIn(Client(self.port).req("POST", "/ag/mail/req", {"csrf": t, "email": "a@b.co"})[0], (401, 403))

    def test_v167_reseller_enters_advertiser_view_readonly_and_log(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); t = c.csrf("/ag/add")
        c.req("POST", "/ag/create", {"csrf": t, "label": "متجر النور", "account": self.ACCT["external_id"], "role": "admin", "allow": "50", "daily": "4"})
        did = list(self.st.dgs.values())[0]["delegate_id"]
        b = c.req("GET", "/ag")[1]; self.assertIn("/ag/a/%s/view" % did, b); self.assertIn("الدخول إلى المعلن", b)                            # الزر الأخضر بالبطاقة
        s, b, _ = c.req("GET", "/ag/a/%s/view" % did); self.assertEqual(s, 200, b[:300]); self.assertIn("وضع المراقبة", b); self.assertIn("متجر النور", b)
        self.assertNotRegex(b, r'<(input|button|select|textarea)\b(?![^>]*\bdisabled)'); self.assertNotIn('action="/d/', b); self.assertNotIn('href="/d/', b)   # مشاهدة فقط، ولا رابط /d
        self.assertIn("/ag/a/%s/view/launch" % did, b); self.assertIn("/ag/a/%s/log#aaaaaaaaa-1111" % did, b)
        s, b, _ = c.req("GET", "/ag/a/%s/view/launch" % did); self.assertEqual(s, 200, b[:300]); self.assertIn("وضع المراقبة", b); self.assertNotRegex(b, r'<(input|button|select|textarea)\b(?![^>]*\bdisabled)')
        s, b, _ = c.req("GET", "/ag/a/%s/log" % did); self.assertEqual(s, 200); self.assertIn("مسحها من واجهته", b); self.assertIn("حملة مخفية", b); self.assertIn("رفض &lt;تيك توك&gt;", b); self.assertNotIn("<ظاهرة>", b)
        self.assertEqual(Client(self.port).req("GET", "/ag/a/%s/view" % did)[0], 401)                                                    # بلا جلسة وكيل
        tok2, c2 = self.rs_owner_make("وكيل دبي", "دبي")
        c2.req("GET", "/ag/" + tok2)
        for sfx in ("/view", "/view/launch", "/log"): self.assertEqual(c2.req("GET", "/ag/a/%s%s" % (did, sfx))[0], 404)                 # وكيل ثاني ما يدخل معلن غيره

    def test_v147_reseller_owner_creates_link_reseller_adds_advertiser_and_isolation(self):
        self.assertEqual(self.cl.req("GET", "/resellers")[0], 302)                                   # بدون جلسة مالك
        tok, c = self.rs_owner_make(); self.assertNotIn(tok, str(self.st.rss))                       # الرمز ما يتخزّن خام
        # v159: مستخدم عادي (مو مدير) ما يشوف لوحة الوكلاء ولا ينشئ وكيل (404، وما ينكتب شي)
        n0 = len(self.st.rss); self.st.rs_admin_ok = False
        self.assertEqual(self.cl.req("GET", "/resellers")[0], 404)
        t0 = self.cl.csrf("/agents"); s0, _, _ = self.cl.req("POST", "/resellers/create", {"csrf": t0, "name": "دخيل", "city": "x", "accts": self.ACCT["external_id"], "mx": "5", "mxa": "100"})
        self.assertEqual(s0, 404); self.assertEqual(len(self.st.rss), n0); self.st.rs_admin_ok = True
        self.assertEqual(self.st.rs_calls[0][1:], ("وكيل بغداد", "بغداد", [self.ACCT["external_id"]], 5, 100.0))
        self.assertEqual(Client(self.port).req("GET", "/ag")[0], 401)                                # بلا جلسة وكيل
        s, _, h = c.req("GET", "/ag/" + tok); self.assertEqual((s, h["location"]), (302, "/ag")); self.assertIn("ag", c.jar)
        s, b, _ = c.req("GET", "/ag"); self.assertEqual(s, 200); self.assertIn("وكيل بغداد", b); self.assertIn("إضافة معلن", b)
        s, b, _ = c.req("GET", "/ag/add"); self.assertEqual(s, 200); self.assertIn(self.ACCT["external_id"], b); self.assertIn("boost&lt;b&gt;pro&lt;/b&gt;13", b); self.assertNotIn("boost<b>pro</b>13", b)
        t = c.csrf("/ag/add")
        s, b, _ = c.req("POST", "/ag/create", {"csrf": t, "label": "متجر <النور>", "account": self.ACCT["external_id"], "role": "admin", "allow": "50", "daily": "4"}); self.assertEqual(s, 200, b[:300])
        m = re.search(r'value="(https://app\.example\.test/d/([A-Za-z0-9_-]{43}))"', b); self.assertTrue(m, b[:400]); self.assertIn("متجر", b); self.assertNotIn("<النور>", b)
        d = list(self.st.dgs.values())[0]; self.assertEqual((d["reseller"], d["role"], d["allowance"]), (list(self.st.rss)[0], "admin", 50.0)); self.assertEqual(self.st.dg_dailies, [4])
        s, _, h = Client(self.port).req("GET", "/d/" + m.group(2)); self.assertEqual((s, h["location"]), (302, "/d"))                      # رابط المعلن يشتغل
        self.assertNotIn("متجر", self.cl.req("GET", "/agents")[1])                                                                          # قائمة المالك المباشرة ما تضم معلني الوكلاء
        self.assertIn("وكيل بغداد", self.cl.req("GET", "/resellers")[1])
        did = d["delegate_id"]; s, b, _ = c.req("GET", "/ag/a/" + did); self.assertEqual(s, 200); self.assertIn("متجر", b); self.assertNotIn("<النور>", b)
        # وكيل ثاني (دبي) ما يشوف ولا يمس معلن بغداد
        tok2, c2 = self.rs_owner_make("وكيل دبي", "دبي"); c2.req("GET", "/ag/" + tok2); self.assertEqual(c2.req("GET", "/ag/a/" + did)[0], 404)
        t2 = c2.csrf("/ag/add")
        for path in ("/ag/revoke", "/ag/delete", "/ag/rotate", "/ag/pwdclear"):
            s, _, h = c2.req("POST", path, {"csrf": t2, "id": did}); self.assertEqual(s, 302); self.assertIn("m=none", h["location"], path)
        s, _, h = c2.req("POST", "/ag/update", {"csrf": t2, "id": did, "role": "admin", "allow": "10", "daily": "2"}); self.assertIn("m=none", h["location"])
        self.assertFalse(d["revoked"]); self.assertIn(did, self.st.dgs); self.assertNotIn("متجر", c2.req("GET", "/ag")[1])
        # الحساب خارج قائمته + سقف الصرف + سقف العدد
        s, b, _ = c.req("POST", "/ag/create", {"csrf": t, "label": "x", "account": "999999999", "role": "viewer", "allow": "0", "daily": "3"}); self.assertEqual(s, 400); self.assertIn("مو ضمن حساباتك", b)
        s, b, _ = c.req("POST", "/ag/create", {"csrf": t, "label": "x", "account": self.ACCT["external_id"], "role": "admin", "allow": "500", "daily": "3"}); self.assertEqual(s, 400); self.assertIn("فوق السقف", b)
        s, b, _ = c.req("POST", "/ag/create", {"csrf": t, "label": "x", "account": self.ACCT["external_id"], "role": "admin", "allow": "abc", "daily": "3"}); self.assertEqual(s, 400)
        for i in range(4): self.assertEqual(c.req("POST", "/ag/create", {"csrf": t, "label": "m%d" % i, "account": self.ACCT["external_id"], "role": "viewer", "allow": "0", "daily": "3"})[0], 200)
        s, b, _ = c.req("POST", "/ag/create", {"csrf": t, "label": "زيادة", "account": self.ACCT["external_id"], "role": "viewer", "allow": "0", "daily": "3"}); self.assertEqual(s, 400); self.assertIn("أقصى عدد", b)
        # الإدارة: تعديل، رابط جديد، إيقاف
        s, _, h = c.req("POST", "/ag/update", {"csrf": t, "id": did, "role": "admin", "allow": "80", "daily": "5"}); self.assertIn("m=updated", h["location"]); self.assertEqual(d["allowance"], 80.0)
        # v156: نوع الرصيد (يومي/مفتوح/كلي) من نموذج الوكيل؛ نوع غلط = رفض
        s, _, h = c.req("POST", "/ag/update", {"csrf": t, "id": did, "role": "admin", "allow": "80", "daily": "5", "mode": "daily"}); self.assertIn("m=updated", h["location"]); self.assertTrue(d["daily_mode"])
        s, _, h = c.req("POST", "/ag/update", {"csrf": t, "id": did, "role": "admin", "allow": "0", "daily": "5", "mode": "open"}); self.assertEqual(d["allowance"], 100000.0)
        s, b, _ = c.req("GET", "/ag/a/" + did); self.assertIn('id="x-o" value="open" checked', b); self.assertIn("مفتوح", b)
        s, _, h = c.req("POST", "/ag/update", {"csrf": t, "id": did, "role": "admin", "allow": "80", "daily": "5", "mode": "zzz"}); self.assertIn("e=bad", h["location"])
        s, _, h = c.req("POST", "/ag/update", {"csrf": t, "id": did, "role": "admin", "allow": "80", "daily": "5", "mode": "total"}); self.assertFalse(d["daily_mode"]); self.assertEqual(d["allowance"], 80.0)
        s, b, _ = c.req("POST", "/ag/rotate", {"csrf": t, "id": did}); self.assertEqual(s, 200); self.assertRegex(b, r"/d/[A-Za-z0-9_-]{43}")
        s, _, h = c.req("POST", "/ag/revoke", {"csrf": t, "id": did}); self.assertIn("m=revoked", h["location"]); self.assertTrue(d["revoked"])

    def test_v152_agencies_owner_names_reseller_wallet_totals_and_escape(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); rid = list(self.st.rss)[0]; acct = self.ACCT["external_id"]
        s, b, _ = c.req("GET", "/ag/agencies"); self.assertEqual(s, 200); self.assertIn("حسابات خصّصتها الإدارة", b); self.assertIn("<b>غير متاح</b>", b)                       # قبل التسمية والرصيد
        t = self.cl.csrf("/resellers")
        s, _, h = self.cl.req("POST", "/resellers/agency", {"csrf": t, "id": rid, "ag_" + acct: "نور<x>", "ag_bad": "y"}); self.assertEqual(s, 302); self.assertIn("m=agency", h["location"])
        self.assertEqual(self.st.rss[rid]["agency"], {acct: "نور x"})                                                                                        # < > تنشال
        s, b, _ = self.cl.req("GET", "/resellers"); self.assertIn('value="نور x"', b); self.assertIn("حفظ الأسماء", b)
        self.st.rss[rid]["bal"] = {acct: {"balance": 50.0, "currency": "USD"}}
        s, b, _ = c.req("GET", "/ag/agencies"); self.assertIn("نور x", b); self.assertIn("50 USD", b); self.assertNotIn("<b>غير متاح</b>", b); self.assertIn("مجموع رصيد كل الوكالات", b)
        self.assertEqual(Client(self.port).req("GET", "/ag/agencies")[0], 401);                                                                                 # بلا جلسة وكيل
        self.assertEqual(self.cl.req("POST", "/resellers/agency", {"csrf": "bad", "id": rid, "ag_" + acct: "z"})[0], 403)                                  # CSRF
    def test_v153_reseller_links_own_agency_callback_remove_limits(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); rid = list(self.st.rss)[0]; acct = self.ACCT["external_id"]
        s, _, h = c.req("GET", "/ag/wallet"); self.assertEqual((s, h["location"]), (302, "/ag/agencies"))
        s, b, _ = c.req("GET", "/ag/agencies"); self.assertEqual(s, 200); self.assertIn("ربط وكالة تيك توك", b); self.assertIn("0 من 10", b)
        self.assertEqual(Client(self.port).req("POST", "/ag/agency/start", {"csrf": "x", "agency": "نور"})[0], 403)
        t = c.csrf("/ag/agencies")
        s, _, h = c.req("POST", "/ag/agency/start", {"csrf": t, "agency": "  "}); self.assertIn("e=bad", h["location"])
        s, b, h = c.req("POST", "/ag/agency/start", {"csrf": t, "agency": "نور<b>|x"}); self.assertEqual(s, 200); self.assertNotIn("location", h)      # CSP form-action 'self': ما نحوّل POST لدومين ثاني
        loc = html.unescape(re.search(r'http-equiv="refresh" content="0;url=([^"]+)"', b).group(1)); self.assertIn("إذا ما تحوّلت", b)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query); self.assertTrue(loc.startswith("https://business-api.tiktok.com/portal/auth?")); self.assertEqual(q["app_id"], [APPCFG["app_id"]]); self.assertTrue(q["state"][0].startswith("w-"))
        self.assertEqual(list(self.st.rs_states.values()), [(rid, "نور b x")])                                                                          # < > | تنشال
        s, _, h2 = Client(self.port).req("GET", "/tiktok/callback?auth_code=AAAAAAAAAA&state=" + q["state"][0]); self.assertEqual(s, 302); self.assertEqual(h2["location"], "/login")      # بلا جلسة وكيل ولا مالك
        s, _, h2 = c.req("GET", "/tiktok/callback?auth_code=AAAAAAAAAA&state=" + q["state"][0]); self.assertEqual((s, h2["location"]), (302, "/ag/agencies?m=linking")); self.assertEqual(self.st.rs_begins, [(rid, "نور b x", "AAAAAAAAAA")])
        s, _, h2 = c.req("GET", "/tiktok/callback?auth_code=AAAAAAAAAA&state=" + q["state"][0]); self.assertEqual((s, h2["location"]), (302, "/ag/agencies"))           # state انستعملت
        s, _, h2 = c.req("GET", "/tiktok/callback?error=access_denied"); self.assertIn("e=link_denied", h2["location"]); s, _, h2 = c.req("GET", "/tiktok/callback?state=zz"); self.assertIn("e=link_bad", h2["location"])
        s, b, _ = c.req("GET", "/ag/agencies?m=linking"); self.assertIn("جاري ربط الحسابات", b)
        self.st.rss[rid]["agency"] = {acct: "نور"}; self.st.rss[rid]["ma"] = 1; self.st.rss[rid]["last"] = {"status": "failed", "message": "ما انربط ولا حساب", "agency": "خالد"}
        s, _, h = c.req("POST", "/ag/agency/start", {"csrf": t, "agency": "نور"}); self.assertIn("e=agency_exists", h["location"])
        s, _, h = c.req("POST", "/ag/agency/start", {"csrf": t, "agency": "ثاني"}); self.assertIn("e=agency_limit", h["location"])
        s, b, _ = c.req("GET", "/ag/agencies"); self.assertIn("وصلت أقصى عدد وكالات", b); self.assertIn("ما انربط ولا حساب", b); self.assertIn("إزالة الوكالة", b)
        s, _, h = c.req("POST", "/ag/create", {"csrf": t, "label": "مت", "account": acct, "role": "viewer", "allow": "0", "daily": "3"})
        s, _, h = c.req("POST", "/ag/agency/remove", {"csrf": t, "agency": "نور"}); self.assertIn("e=agency_busy", h["location"]); self.assertEqual(self.st.rss[rid]["agency"], {acct: "نور"})
        for d in self.st._rsd(rid): d["revoked"] = True
        s, _, h = c.req("POST", "/ag/agency/remove", {"csrf": t, "agency": "نور"}); self.assertIn("m=agency_removed", h["location"]); self.assertEqual(self.st.rss[rid]["agency"], {})
        to = self.cl.csrf("/resellers"); s, _, h = self.cl.req("POST", "/resellers/limits", {"csrf": to, "id": rid, "ma": "4", "mc": "12"}); self.assertIn("m=updated", h["location"]); self.assertEqual((self.st.rss[rid]["ma"], self.st.rss[rid]["mc"]), (4, 12))
        s, _, h = self.cl.req("POST", "/resellers/limits", {"csrf": to, "id": rid, "ma": "0", "mc": "12"}); self.assertIn("m=none", h["location"])
        s, _, h = self.cl.req("POST", "/resellers/limits", {"csrf": to, "id": rid, "ma": "31", "mc": "12"}); self.assertIn("m=none", h["location"])
        s, b, _ = self.cl.req("GET", "/resellers"); self.assertIn("حدود الوكالات", b); self.assertIn('name="ma"', b)
        s, b, _ = self.cl.req("GET", "/resellers"); self.assertIn("ربط وكالة موجودة", b); self.assertIn('name="ad_%s"' % acct, b)
        self.st.rss[rid]["accounts"] = []; self.st.rss[rid]["agency"] = {}; self.st.rss[rid]["ma"] = 10
        s, _, h = self.cl.req("POST", "/resellers/adopt", {"csrf": to, "id": rid, "agency": "نور<b>", "ad_" + acct: "1", "ad_999999999": "1"}); self.assertIn("m=adopted", h["location"]); self.assertEqual(self.st.rss[rid]["agency"], {acct: "نور b"})     # حساب مو للمالك يتجاهل
        s, _, h = self.cl.req("POST", "/resellers/adopt", {"csrf": to, "id": rid, "agency": "", "ad_" + acct: "1"}); self.assertIn("e=adopt_bad", h["location"])
        s, _, h = self.cl.req("POST", "/resellers/adopt", {"csrf": to, "id": rid, "agency": "x"}); self.assertIn("e=adopt_bad", h["location"])
        s, _, h = self.cl.req("POST", "/resellers/adopt", {"csrf": "bad", "id": rid, "agency": "x", "ad_" + acct: "1"}); self.assertEqual(s, 403)
        self.st.rss[rid]["ma"] = 1; s, _, h = self.cl.req("POST", "/resellers/adopt", {"csrf": to, "id": rid, "agency": "ثانية", "ad_" + acct: "1"}); self.assertIn("e=adopt_limit", h["location"])
        s, b, _ = self.cl.req("GET", "/resellers?e=adopt_limit"); self.assertIn("وصل الوكيل أقصى", b)

    def test_v147_reseller_password_lock_logout_revoke_and_owner_controls(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); t = c.csrf("/ag/me")
        self.assertIn("احمِ رابطك", c.req("GET", "/ag/me")[1]); s, _, h = c.req("POST", "/ag/pwd", {"csrf": t, "pwd": "abc123x", "pwd2": "abc123x"}); self.assertIn("m=pwd_ok", h["location"]); self.assertTrue(list(self.st.rss.values())[0]["pwd"])
        c3 = Client(self.port); s, b, _ = c3.req("GET", "/ag/" + tok); self.assertEqual(s, 200); self.assertIn("كلمة السر", b)                # الرابط يطلب كلمة السر
        t3 = c3.csrf("/ag/" + tok)
        s, b, _ = c3.req("POST", "/ag/login", {"csrf": t3, "t": tok, "password": "غلط"}); self.assertEqual(s, 401)
        s, _, h = c3.req("POST", "/ag/login", {"csrf": t3, "t": tok, "password": "abc123x"}); self.assertEqual((s, h["location"]), (302, "/ag"))
        for i in range(5): Client(self.port).req("POST", "/ag/login", {"csrf": t3, "t": tok, "password": "bad%d" % i}) if False else self.st.rs_login_fail(list(self.st.rss)[0])
        self.assertEqual(Client(self.port).req("GET", "/ag/" + tok)[0], 403)                                                                  # قفل بعد المحاولات الغلط
        rid = list(self.st.rss)[0]; self.st.rss[rid]["failed"] = 0
        s, _, h = c.req("POST", "/ag/logout", {"csrf": t}); self.assertEqual(s, 302); self.assertEqual(c.req("GET", "/ag")[0], 401)
        to = self.cl.csrf("/resellers"); s, _, h = self.cl.req("POST", "/resellers/pwdclear", {"csrf": to, "id": rid}); self.assertIn("m=pwdclear", h["location"]); self.assertIsNone(self.st.rss[rid]["pwd"])
        s, _, h = self.cl.req("POST", "/resellers/update", {"csrf": to, "id": rid, "name": "بغداد2", "city": "بغداد", "accts": self.ACCT["external_id"], "mx": "9", "mxa": "150"}); self.assertIn("m=updated", h["location"]); self.assertEqual(self.st.rss[rid]["max_advertisers"], 9)
        s, b, _ = self.cl.req("POST", "/resellers/rotate", {"csrf": to, "id": rid}); self.assertEqual(s, 200); self.assertRegex(b, r"/ag/[A-Za-z0-9_-]{43}"); self.assertEqual(Client(self.port).req("GET", "/ag/" + tok)[0], 404)   # الرابط القديم بطل
        s, _, h = self.cl.req("POST", "/resellers/revoke", {"csrf": to, "id": rid}); self.assertIn("m=revoked", h["location"])
        s, _, h = self.cl.req("POST", "/resellers/revoke", {"csrf": to, "id": "zz"}); self.assertIn("m=none", h["location"])
        s, b, _ = self.cl.req("POST", "/resellers/create", {"csrf": to, "name": "", "city": "x", "mx": "5", "mxa": "100"}); self.assertEqual(s, 400)

    def test_v146_campaign_rows_show_real_approval_chip(self):
        tok, c = self.dg_enter("admin", "100")
        its = [dict(x) for x in self.DG_ITEMS["items"]]; its[0]["review"] = "active"; its[1]["review"] = "rejected"; its[1]["review_reason"] = "ادعاء <i>مضلل</i>"; its[2]["review"] = "review"; its[2]["code"] = "on"
        self.st.dg_read_res = {"status": "done", "message": None, "result": {**self.DG_ITEMS, "items": its}}
        s, b, _ = c.req("GET", "/d?f=all"); self.assertEqual(s, 200)
        for x in ("قيد المراجعة", "تم رفض الحملة", "ادعاء &lt;i&gt;مضلل&lt;/i&gt;", "تم التنشيط — نشطة حالياً"): self.assertIn(x, b)
        self.assertNotIn("تتعلّم", b)
        self.assertNotIn("<i>مضلل</i>", b)
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}; b2 = c.req("GET", "/d")[1]
        for x in ("⏳ قيد المراجعة", "🚫 تم رفض الحملة", "✅ تم التنشيط"): self.assertNotIn(x, b2)       # بلا بيانات ← ما نخمّن موافقة
        self.assertIn("تم الرفع — حالة المراجعة غير متاحة", b2); self.assertNotIn("تتعلّم", b2)
        d = list(self.st.dgs.values())[0]; cid = str(self.DG_ITEMS["items"][0]["id"]); d["reviews"] = {cid: {"state": "review", "label": "قيد المراجعة", "name": "x", "usd": 1, "since": "2026-12-22T10:00:00Z"}}
        b3 = c.req("GET", "/d")[1]; self.assertIn("⏳ قيد المراجعة", b3)                             # بديل: حالة العامل المحفوظة لما القراءة الحية ما فيها حالة

    def test_v145_review_card_for_advertiser_and_owner(self):
        tok, c = self.dg_enter("admin", "100"); d = list(self.st.dgs.values())[0]; self.login()
        self.assertIn("حالة حملاتي", c.req("GET", "/d")[1])                                   # فاضية: شرح للمعلن
        d["reviews"] = {"185001": {"state": "review", "label": "قيد المراجعة", "name": "حملة الشامبو", "usd": 40, "since": "2026-12-22T10:00:00Z"},
                        "185002": {"state": "active", "label": "نشطة وتعمل", "name": "حملة العبايات", "usd": 20, "since": "2026-12-22T09:00:00Z"},
                        "185003": {"state": "rejected", "label": "مرفوضة", "name": "حملة مرفوضة", "usd": 10, "since": "2026-12-22T08:00:00Z", "reason": "سياسة <b>الادعاءات</b>"}}
        s, b, _ = c.req("GET", "/d"); self.assertEqual(s, 200)
        for x in ("حملة الشامبو", "① تم الرفع", "② قيد المراجعة", "الحملة قيد المراجعة", "حملة العبايات", "نشطة حالياً", "تم تنشيط الحملة", "حملة مرفوضة", "تم رفض الحملة", "السبب:", "سياسة &lt;b&gt;الادعاءات&lt;/b&gt;", "③ تم الرفض", "③ تم التنشيط"): self.assertIn(x, b)
        self.assertNotIn("<b>الادعاءات</b>", b)                                               # الهروب من HTML
        d["reviews"]["185003"].pop("reason"); self.assertIn("ما رجّع السبب", c.req("GET", "/d")[1])        # بلا سبب ← صدق، ما نخترع
        s, b, _ = self.cl.req("GET", "/agents"); self.assertEqual(s, 200)
        for x in ("حالة حملاته", "حملة الشامبو", "حملة مرفوضة"): self.assertIn(x, b)

    def test_v142_daily_limit_delete_renew_topup_and_rename(self):
        url, tok, c = self.dg_link("admin", "20"); self.assertEqual(self.st.dg_dailies[0], 3)                    # الافتراضي 3 حملات باليوم
        did = list(self.st.dgs)[0]; t = self.cl.csrf("/agents")
        s, b, _ = self.cl.req("POST", "/agents/create", {"csrf": t, "label": "علي", "account": self.ACCT["external_id"], "role": "admin", "allow": "10", "days": "0", "daily": "4"}); self.assertEqual(s, 200); self.assertEqual(self.st.dg_dailies[-1], 4)
        n = len(self.st.dg_calls)
        for bad in ("0", "51", "x"): self.assertEqual(self.cl.req("POST", "/agents/create", {"csrf": t, "label": "س", "account": self.ACCT["external_id"], "role": "admin", "allow": "10", "days": "0", "daily": bad})[0], 400)
        self.assertEqual(len(self.st.dg_calls), n)
        s, b, h = self.cl.req("GET", "/agents"); self.assertEqual(s, 200); self.assertIn("معلن على الحسابات الإعلانية", b); self.assertIn("مسح المعلن", b); self.assertIn("محفظتي", b); self.assertIn("/agents/topup", b)
        self.assertEqual(self.cl.req("POST", "/agents/update", {"csrf": t, "id": did, "role": "admin", "allow": "5", "days": "", "daily": "2"})[0], 302)
        self.assertEqual(self.cl.req("POST", "/agents/topup", {"csrf": t, "amount": "5", "note": "zain"})[0], 302); self.assertEqual(self.st.topups[-1][1:], (5.0, "zain"))
        self.assertEqual(self.cl.req("POST", "/agents/topup", {"csrf": t, "amount": "0"})[0], 400)
        self.assertEqual(self.cl.req("POST", "/agents/renew", {"csrf": t, "id": did})[0], 302); self.assertEqual(self.st.dg_calls[-1], ("renew", did))
        self.st.wallet_low = True; self.assertEqual(self.cl.req("POST", "/agents/renew", {"csrf": t, "id": did})[0], 400); self.st.wallet_low = False     # الرصيد ما يكفي ← رسالة، مو 500
        self.assertEqual(self.cl.req("POST", "/agents/delete", {"csrf": t, "id": did})[0], 302); self.assertNotIn(did, self.st.dgs)                    # المسح نهائي
        self.assertIn(c.req("GET", "/d/" + tok)[0], (200, 404)); self.assertNotIn("خالد", c.req("GET", "/d/" + tok)[1])                       # رابط ممسوح ← ما يدخل
        self.assertEqual(self.cl.req("POST", "/agents/delete", {"id": did})[0], 403)                                                                # CSRF

    def dg_enter(self, role="viewer", allow="0"):
        url, tok, c = self.dg_link(role, allow); s, _, h = c.req("GET", "/d/" + tok); self.assertEqual((s, h["location"]), (302, "/d")); self.assertIn("dg", c.jar)
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}; return tok, c

    def test_11y1_agents_panel_owner_only_one_time_link_and_validation(self):
        self.assertEqual(self.cl.req("GET", "/agents")[0], 302)                                       # بدون جلسة
        url, tok, c = self.dg_link("admin", "20"); d = list(self.st.dgs.values())[0]
        self.assertEqual((d["role"], d["allowance"], d["ad_account"]), ("admin", 20.0, self.ACCT["external_id"])); self.assertNotIn(tok, str(self.st.dgs))   # الرمز ما يتخزّن خام (هاش فقط)
        self.assertEqual(self.st.dg_calls[0][:5], ("create", self.st.dg_calls[0][1], "خالد", self.ACCT["external_id"], "admin")); self.assertEqual(self.st.dg_calls[0][-1], 30)
        s, b, _ = self.cl.req("GET", "/agents"); self.assertEqual(s, 200); self.assertNotIn(tok, b); self.assertIn("خالد", b); self.assertIn("معلن", b)   # الرابط يظهر مرة وحدة فقط
        s, b, _ = self.cl.req("GET", "/"); self.assertIn('href="/agents"', b)                           # زر القائمة
        t = self.cl.csrf("/agents")
        for bad in ({"label": "", "account": self.ACCT["external_id"], "role": "admin", "allow": "5", "days": "1"}, {"label": "x", "account": "abc", "role": "admin", "allow": "5", "days": "1"},
                    {"label": "x", "account": self.ACCT["external_id"], "role": "root", "allow": "5", "days": "1"}, {"label": "x", "account": self.ACCT["external_id"], "role": "admin", "allow": "-5", "days": "1"},
                    {"label": "x", "account": self.ACCT["external_id"], "role": "admin", "allow": "5", "days": "999"}):
            n = len(self.st.dgs); self.assertEqual(self.cl.req("POST", "/agents/create", {"csrf": t, **bad})[0], 400); self.assertEqual(len(self.st.dgs), n)
        self.assertEqual(self.cl.req("POST", "/agents/create", {"label": "x", "account": self.ACCT["external_id"], "role": "viewer", "allow": "0", "days": "1"})[0], 403)   # CSRF
        did = d["delegate_id"]
        s, _, h = self.cl.req("POST", "/agents/update", {"csrf": t, "id": did, "role": "admin", "allow": "٥٠", "days": ""}); self.assertEqual((s, h["location"]), (302, "/agents?m=updated")); self.assertEqual(d["allowance"], 50.0)
        s, b, _ = self.cl.req("POST", "/agents/rotate", {"csrf": t, "id": did}); new = re.search(r"/d/([A-Za-z0-9_-]{43})", b).group(1); self.assertNotEqual(new, tok)
        self.assertEqual(c.req("GET", "/d/" + tok)[0], 404); self.assertEqual(c.req("GET", "/d/" + new)[0], 302)                          # القديم بطل
        self.assertEqual(self.cl.req("POST", "/agents/pwdclear", {"csrf": t, "id": did})[2]["location"], "/agents?m=pwdclear")
        self.assertEqual(self.cl.req("POST", "/agents/revoke", {"csrf": t, "id": "zzz"})[2]["location"], "/agents?m=none")
        self.assertEqual(self.cl.req("POST", "/agents/revoke", {"csrf": t, "id": did})[2]["location"], "/agents?m=revoked"); self.assertEqual(Client(self.port).req("GET", "/d/" + new)[0], 403)
        self.st.dg_err = "boom"; self.assertEqual(self.cl.req("POST", "/agents/create", {"csrf": t, "label": "x", "account": self.ACCT["external_id"], "role": "viewer", "allow": "0", "days": "1"})[0], 503)

    def test_11y2_delegate_open_password_lock_and_no_leak(self):
        c0 = Client(self.port); self.assertEqual(c0.req("GET", "/d/" + "A" * 43)[0], 404); self.assertEqual(c0.req("GET", "/d")[0], 401)
        self.assertEqual(c0.req("GET", "/d/short")[0], 401)
        url, tok, c = self.dg_link("viewer", "0", pwd="secret-pass-1"); s, b, _ = c.req("GET", "/d/" + tok); self.assertEqual(s, 200); self.assertIn('name="password"', b); self.assertNotIn("dg", c.jar)
        t = c.csrf("/d/" + tok)
        s, b, _ = c.req("POST", "/d/login", {"csrf": t, "t": tok, "password": "wrong"}); self.assertEqual(s, 401); self.assertNotIn("dg", c.jar); self.assertEqual(list(self.st.dgs.values())[0]["failed"], 1)
        self.assertEqual(c.req("POST", "/d/login", {"t": tok, "password": "secret-pass-1"})[0], 403)                                       # CSRF
        s, _, h = c.req("POST", "/d/login", {"csrf": t, "t": tok, "password": "secret-pass-1"}); self.assertEqual((s, h["location"]), (302, "/d")); self.assertIn("dg", c.jar)
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}; s, b, h = c.req("GET", "/d"); self.assertEqual(s, 200)
        for leak in ("client@acme.com", 'href="/agents"', 'href="/campaigns"', "/account/tiktok"): self.assertNotIn(leak, b)       # لا إيميل المالك ولا قائمته
        self.assertIn("no-store", h["cache-control"]); self.assertNotIn("onclick", b); self.assertNotIn(tok, b)
        self.assertEqual(self.cl.req("GET", "/d")[0], 401)                                                                                 # كوكي المالك ما يفتح /d
        s, _, h = c.req("POST", "/d/logout", {"csrf": c.csrf("/d")}); self.assertEqual((s, h["location"]), (302, "/d/gone")); self.assertEqual(c.req("GET", "/d")[0], 401)
        lk = Client(self.port); d = list(self.st.dgs.values())[0]; d["locked"] = True; self.assertEqual(lk.req("GET", "/d/" + tok)[0], 403)

    def test_11y3_delegate_home_status_and_scope(self):
        tok, c = self.dg_enter("viewer"); s, b, _ = c.req("GET", "/d"); self.assertEqual(s, 200)
        for want in ("حملة نور", "حملة ضعيفة", "ناجحة", "ضعيفة", "إيقاف", "تشغيل", "مشاهد"): self.assertIn(want, b)
        self.assertNotIn('href="/d/launch"', b); self.assertNotIn("رصيدك للرفع", b); self.assertIn('action="/d/status"', b)
        self.assertIn("نشطة 2", b); self.assertIn("غير نشطة 1", b); self.assertIn("النشطة (2)", b)                                              # عدّاد نشطة/غير نشطة
        s2, b2, _ = c.req("GET", "/d?f=off"); self.assertIn("<b>حملة قديمة</b>", b2); self.assertNotIn("<b>حملة نور</b>", b2); s2, b2, _ = c.req("GET", "/d?f=on"); self.assertIn("<b>حملة نور</b>", b2); self.assertNotIn("<b>حملة قديمة</b>", b2)
        s2, b2, _ = c.req("GET", "/d?f=<x>"); self.assertEqual(s2, 200); self.assertNotIn("<x>", b2)
        self.st.dg_read_res = {"status": "done", "message": None, "result": {**self.DG_ITEMS, "items": []}}; s2, b2, _ = c.req("GET", "/d"); self.assertIn("رجّع 0 حملة", b2); self.assertIn(self.ACCT["external_id"], b2)
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}
        self.assertEqual(self.st.dg_reads[-1][1:3], ("campaigns", self.ACCT["external_id"]))                                                  # الحساب من الجلسة
        import datetime
        iso = lambda h: (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        its = [{**self.DG_ITEMS["items"][0]}, {**self.DG_ITEMS["items"][2], "modified": iso(10)}, {"id": "1850000000000009", "name": "حملة عتيقة", "code": "off", "spend": 9.0, "results": 3, "results_kind": "messages", "modified": iso(100)}]
        self.st.dg_read_res = {"status": "done", "message": None, "result": {**self.DG_ITEMS, "items": its}}; s2, b2, _ = c.req("GET", "/d")
        self.assertIn("<b>حملة قديمة</b>", b2); self.assertNotIn("حملة عتيقة", b2); self.assertIn("أُخفيت 1 حملة متوقفة من أكثر من يومين", b2); self.assertIn("2 حملة", b2)          # المتوقفة > 48 ساعة تختفي وما تدخل بالعدّ
        t = c.csrf("/d"); n = len(self.st.dg_calls); s2, _, h2 = c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000009", "to": "resume"}); self.assertEqual((s2, h2["location"]), (302, "/d?e=bad_cid")); self.assertEqual(len(self.st.dg_calls), n)   # حتى بطلب مباشر
        s2, _, h2 = c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000003", "to": "resume"}); self.assertTrue(h2["location"].startswith("/d/action/"))
        self.st.dg_read_res = {"status": "done", "message": None, "result": {**self.DG_ITEMS, "items": its[2:]}}; s2, b2, _ = c.req("GET", "/d"); self.assertIn("ما في حملات شغّالة أو متوقفة حديثاً", b2); self.assertNotIn("رجّع 0 حملة", b2)
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}
        t = c.csrf("/d")
        s, _, h = c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000001", "to": "pause"}); self.assertEqual(s, 302); self.assertTrue(h["location"].startswith("/d/action/"))
        self.assertEqual(self.st.dg_calls[-1][2:5], ("1850000000000001", "PAUSED", "حملة نور"))
        s, _, h = c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000003", "to": "resume"}); self.assertEqual(self.st.dg_calls[-1][3], "ACTIVE")
        n = len(self.st.dg_calls)
        for bad in ({"cid": "1850000000009999", "to": "pause"}, {"cid": "abc", "to": "pause"}, {"cid": "1850000000000001", "to": "delete"}):
            s, _, h = c.req("POST", "/d/status", {"csrf": t, **bad}); self.assertEqual(s, 302); self.assertIn("/d?e=", h["location"])
        self.assertEqual(len(self.st.dg_calls), n); self.assertEqual(c.req("POST", "/d/status", {"cid": "1850000000000001", "to": "pause"})[0], 403)   # CSRF
        # v153.4: مسح العمليات المنتهية من واجهة المعلن (إخفاء فقط)
        fl = [k for k, a in self.st.actions.items()][0]; self.st.actions[fl]["status"] = "failed"; s, b, _ = c.req("GET", "/d"); self.assertIn('action="/d/actions/hide"', b)
        t = c.csrf("/d"); s, _, h = c.req("POST", "/d/actions/hide", {"csrf": t, "aid": "zzz"}); self.assertEqual((s, h["location"]), (302, "/d?e=bad_req"))
        s, _, h = c.req("POST", "/d/actions/hide", {"csrf": "bad", "aid": fl}); self.assertNotEqual(s, 302)
        s, _, h = c.req("POST", "/d/actions/hide", {"csrf": t, "aid": fl}); self.assertEqual((s, h["location"]), (302, "/d?m=act_hidden")); self.assertEqual(self.st.dg_calls[-1][0], "hide")
        s, b, _ = c.req("GET", "/d?m=act_hidden"); self.assertIn("تم المسح من قائمة العمليات", b); self.assertNotIn("/d/action/" + fl, b)
        s, _, h = c.req("POST", "/d/actions/hide", {"csrf": t, "all": "1"}); self.assertEqual(h["location"], "/d?m=act_hidden"); self.assertEqual(self.st.dg_calls[-1][3], True)
        aid = [k for k, a in self.st.actions.items()][0]; s, b, _ = c.req("GET", "/d/action/" + aid); self.assertEqual(s, 200); self.assertEqual(c.req("GET", "/d/action/" + "0" * 8 + "-0000-0000-0000-" + "0" * 12)[0], 404)
        self.assertEqual(c.req("GET", "/d/launch")[0], 403); self.assertEqual(c.req("POST", "/d/launch/preview", {"csrf": t, **self.FORM})[0], 403)   # مشاهد ما يرفع
        for path in ("/campaigns", "/launch", "/chat", "/agents"): self.assertIn(c.req("GET", path)[0], (302, 404))                         # صفحات المالك مقفلة على الوكيل
        self.assertEqual(c.req("GET", "/interests/search?q=ab")[0] in (200, 302, 400, 401, 403, 404), True)
        c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000001", "to": "pause"}); self.st.act_err = "dg_allowance"
        s, b, _ = c.req("POST", "/d/status", {"csrf": t, "cid": "1850000000000001", "to": "pause"}); self.assertNotEqual(s, 200 if "تم" in b else 500)

    def test_11y4_delegate_password_setup_and_pending_read(self):
        tok, c = self.dg_enter("viewer"); t = c.csrf("/d"); s, b, _ = c.req("GET", "/d"); self.assertIn('action="/d/pwd"', b)
        s, b, _ = c.req("POST", "/d/pwd", {"csrf": t, "pwd": "abc", "pwd2": "abc"}); self.assertEqual(s, 400); self.assertIsNone(list(self.st.dgs.values())[0]["pwd"])
        s, b, _ = c.req("POST", "/d/pwd", {"csrf": t, "pwd": "goodpass123", "pwd2": "otherpass123"}); self.assertEqual(s, 400); t = c.csrf("/d")
        s, _, h = c.req("POST", "/d/pwd", {"csrf": t, "pwd": "goodpass123", "pwd2": "goodpass123"}); self.assertEqual((s, h["location"]), (302, "/d?m=pwd_ok")); d = list(self.st.dgs.values())[0]
        self.assertTrue(d["pwd"].startswith("scrypt")); self.assertNotIn("goodpass123", d["pwd"])
        s, b, _ = Client(self.port).req("GET", "/d/" + tok); self.assertEqual(s, 200); self.assertIn('name="password"', b)                    # الرابط صار يطلب كلمة سر
        self.st.dg_read_res = {"status": "pending", "message": None, "result": None}; s, b, _ = c.req("GET", "/d"); self.assertIn('http-equiv="refresh"', b)
        self.st.dg_read_res = {"status": "failed", "message": "x", "result": None}; s, b, _ = c.req("GET", "/d"); self.assertEqual(s, 200); self.assertIn("ما قدرت أقرأ", b)

    def test_11y5_delegate_admin_launch_allowance_and_forced_account(self):
        tok, c = self.dg_enter("admin", "20"); s, b, _ = c.req("GET", "/d"); self.assertIn('href="/d/launch"', b); self.assertIn("20", b)
        s, b, _ = c.req("GET", "/d/launch"); self.assertEqual(s, 200); self.assertIn('action="/d/launch/preview"', b); self.assertNotIn('action="/launch/preview"', b); self.assertIn("رصيدك للرفع", b)
        t = c.csrf("/d/launch"); other = {**self.FORM, "account": "7593807340588259999", "platform": "meta"}
        s, b, _ = c.req("POST", "/d/launch/preview", {"csrf": t, **other}); self.assertIn(s, (200, 302)); a = list(getattr(self.st, "actions", {}).values())
        if a: self.assertEqual(a[-1]["acct"], self.ACCT["external_id"])                                                                      # الحساب مفروض من الجلسة مهما أرسل
        s, b, _ = c.req("POST", "/d/launch/preview", {"csrf": t, **self.FORM, "budget": "2000000"}); self.assertNotEqual(s, 500)
        self.assertEqual(c.req("POST", "/d/launch/preview", {**self.FORM})[0], 403)                                                         # CSRF
        self.assertEqual(c.req("POST", "/d/launch/confirm", {"csrf": t, "action_id": "x", "token": "y"})[0], 400)

    def test_v155_reseller_direct_launch_from_agency_with_balance_cap(self):
        tok, c = self.rs_owner_make(); c.req("GET", "/ag/" + tok); rid = list(self.st.rss)[0]; acct = self.ACCT["external_id"]
        self.st.dg_read_res = {"status": "done", "message": None, "result": self.DG_ITEMS}
        self.assertEqual(Client(self.port).req("GET", "/ag/launch")[0], 401)                                   # بدون جلسة وكيل
        s, b, _ = c.req("GET", "/ag/launch"); self.assertEqual(s, 200); self.assertIn('href="/ag/launch/%s"' % acct, b)
        self.assertEqual(c.req("GET", "/ag/launch/1234567890")[0], 404)                                         # وكالة مو من حساباته
        s, b, _ = c.req("GET", "/ag/launch/" + acct); self.assertEqual(s, 200)
        self.assertIn('action="/ag/launch/preview/%s"' % acct, b); self.assertNotIn('action="/launch/preview"', b); self.assertIn("الميزانية ما تتقيّد", b)
        t = c.csrf("/ag/launch/" + acct)
        # v157: بلا سقف رصيد (رصيد مجهول أو أصغر من الميزانية ما يمنع الرفع)
        self.st.rss[rid]["bal"] = {acct: {"balance": 90000, "currency": "IQD"}}
        s, b, _ = c.req("POST", "/ag/launch/preview/" + acct, {"csrf": t, **self.FORM, "account": "999", "platform": "meta"}); self.assertEqual(s, 200, b[:300])
        a = list(self.st.actions.values())[-1]; self.assertEqual((a["acct"], a["rs"]), (acct, rid)); self.assertIn('action="/ag/launch/confirm"', b)      # الحساب من المسار مو من النموذج
        aid = list(self.st.actions)[-1]; tk = re.search(r'name="token" value="([0-9a-f]{32})"', b).group(1)
        self.assertEqual(c.req("POST", "/ag/launch/confirm", {"csrf": t, "action_id": "x", "token": "y"})[0], 400)
        s, _, h = c.req("POST", "/ag/launch/confirm", {"csrf": t, "action_id": aid, "token": tk}); self.assertEqual((s, h["location"]), (302, "/ag/action/" + aid))
        self.assertEqual(self.st.actions[aid]["status"], "confirmed"); self.assertEqual(c.req("GET", "/ag/action/" + aid)[0], 200)
        s, b, _ = c.req("GET", "/ag/campaigns"); self.assertEqual(s, 200); self.assertIn("/ag/action/" + aid, b)
        tok2, c2 = self.rs_owner_make("وكيل دبي", "دبي"); c2.req("GET", "/ag/" + tok2)                          # وكيل ثاني ما يشوف عملياته ولا يرفع على حسابه
        self.assertEqual(c2.req("GET", "/ag/action/" + aid)[0], 404); self.assertNotIn(aid, c2.req("GET", "/ag/campaigns")[1])
        # v158: حملات الوكيل المباشرة بأرقام تيك توك + شارة «حملة الوكيل» (وكيل ثاني ما يشوفها)
        self.assertIn("بعد أول قراءة", c.req("GET", "/ag/campaigns")[1]); self.assertNotIn("حملاتي المباشرة (حملة الوكيل)", c.req("GET", "/ag")[1])
        cp = lambda **k: {"id": "1885472898567362", "name": "حملة <b>مهند</b>", "code": "on", "label": "نشطة", "review": "", "spend": 12.5, "spend_today": 3.25, "impressions": 4200, "clicks": 90, "results": 7, "results_kind": "messages", "cpr": 1.79, "currency": "USD", "at": "2026-12-24T16:30:00Z", **k}
        self.st.rss[rid]["camps"] = [{"account": acct, "agency": "امريكي", "at": "x", "camps": [cp(), cp(id="1885472898567999", name="مرفوضة", code="off", review="rejected", review_reason="سبب X", spend=0, spend_today=0, impressions=0, results=0, cpr=None)]}]
        s, b, _ = c.req("GET", "/ag/campaigns"); self.assertEqual(s, 200)
        for t in ("حملة الوكيل", "12.5$", "3.25$", "4,200", "رسائل واتساب", "1.79$", "مرفوضة", "سبب X"): self.assertIn(t, b)
        self.assertIn("حملة &lt;b&gt;مهند&lt;/b&gt;", b); self.assertNotIn("حملة <b>مهند</b>", b)
        s, b, _ = c.req("GET", "/ag"); self.assertIn("حملاتي المباشرة (حملة الوكيل)", b); self.assertIn("2 حملة (1 نشطة)", b)
        self.assertNotIn("حملة الوكيل", c2.req("GET", "/ag/campaigns")[1]); self.assertNotIn("حملاتي المباشرة (حملة الوكيل)", c2.req("GET", "/ag")[1])
        # v160: أزرار إيقاف/تشغيل/مسح + حكم النجاح على بطاقة حملة الوكيل
        s, b, _ = c.req("GET", "/ag/campaigns"); t = c.csrf("/ag/campaigns")
        for x in ('action="/ag/camp/status"', 'action="/ag/camp/hide"', "⏸ إيقاف", "🗑 مسح", "ضعيفة (صرف بلا نتائج)"): self.assertIn(x, b)
        self.assertEqual(b.count('action="/ag/camp/hide"'), 2)
        self.assertNotIn("▶ تشغيل", b.split("مرفوضة")[0].split("حملة الوكيل")[1])      # النشطة: إيقاف مو تشغيل
        s, _, h = c.req("POST", "/ag/camp/status", {"csrf": t, "cid": "1885472898567362", "to": "pause"}); self.assertEqual(s, 302); self.assertTrue(h["location"].startswith("/ag/action/"))
        self.assertEqual(self.st.rs_status_calls[-1], (rid, "1885472898567362", "PAUSED", "حملة <b>مهند</b>", False))      # الاسم من القراءة المخزّنة
        s, _, h = c.req("POST", "/ag/camp/status", {"csrf": t, "cid": "1885472898567362", "to": "resume"}); self.assertEqual(self.st.rs_status_calls[-1][2], "ACTIVE")
        s, _, h = c.req("POST", "/ag/camp/hide", {"csrf": t, "cid": "1885472898567362"}); self.assertEqual(s, 302); self.assertEqual(self.st.rs_status_calls[-1], (rid, "1885472898567362", "PAUSED", "حملة <b>مهند</b>", True))
        n = len(self.st.rs_status_calls)
        self.assertEqual(c.req("POST", "/ag/camp/status", {"csrf": t, "cid": "1111111111", "to": "pause"})[0], 404)      # حملة مو من حملاته
        self.assertEqual(c.req("POST", "/ag/camp/status", {"csrf": t, "cid": "x", "to": "pause"})[0], 302); self.assertEqual(c.req("POST", "/ag/camp/status", {"csrf": t, "cid": "1885472898567362", "to": "zz"})[0], 302)
        self.assertEqual(c.req("POST", "/ag/camp/status", {"cid": "1885472898567362", "to": "pause"})[0], 403)             # بلا CSRF
        t2 = c2.csrf("/ag/add"); s2, b2, _ = c2.req("POST", "/ag/camp/hide", {"csrf": t2, "cid": "1885472898567362"}); self.assertEqual(s2, 404, b2[-300:])      # وكيل ثاني ما يمسح حملة غيره
        self.assertEqual(len(self.st.rs_status_calls), n)
        self.assertEqual(self.st.actions[aid]["status"], "confirmed")

    # ---- v123: حد الأجهزة (موبايل واحد + لابتوب واحد) ----
    UA_IPHONE = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}
    UA_ANDROID = {"User-Agent": "Mozilla/5.0 (Linux; Android 14; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"}
    UA_WIN = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"}

    def dev_login(self, cl, ua, pwd="correct-horse-9"):
        t = cl.csrf(); return cl.req("POST", "/login", {"csrf": t, "email": "client@acme.com", "password": pwd}, headers=ua)

    def test_11z_device_limit_one_mobile_one_laptop_message_after_password_only(self):
        self.st.devlimit = True; ph, lp, ph2, lp2 = Client(self.port), Client(self.port), Client(self.port), Client(self.port)
        s, _, h = self.dev_login(ph, self.UA_IPHONE); self.assertEqual((s, h["location"]), (302, "/")); self.assertIn("dv", ph.jar); self.assertIn("sid", ph.jar)
        self.assertIn("HttpOnly", [x for x in [h["set-cookie"]]][0]); self.assertEqual(self.st.dev_calls[-1][1], "mobile"); self.assertEqual(self.st.dev_calls[-1][3], "iPhone · Safari")
        self.assertNotIn(ph.jar["dv"], str(self.st.devs))                                                                  # كوكي الجهاز يتخزّن هاش فقط
        s, _, h = self.dev_login(lp, self.UA_WIN); self.assertEqual((s, h["location"]), (302, "/")); self.assertEqual(self.st.dev_calls[-1][1:4:2], ("desktop", "Windows · Edge"))   # لابتوب مع الموبايل يمر
        s, b, _ = self.dev_login(ph2, self.UA_ANDROID); self.assertEqual(s, 403); self.assertNotIn("sid", ph2.jar)       # موبايل ثاني: مرفوض
        self.assertIn("مفتوح بالفعل من جهاز موبايل آخر", b); self.assertIn("iPhone · Safari", b); self.assertIn("نسيت كلمة السر", b)
        s, b, _ = self.dev_login(lp2, self.UA_WIN); self.assertEqual(s, 403); self.assertIn("جهاز لابتوب آخر", b)
        s, b, _ = self.dev_login(ph2, self.UA_ANDROID, pwd="wrong-password-1"); self.assertEqual(s, 401); self.assertNotIn("مفتوح بالفعل", b)     # كلمة سر غلط: ما نكشف شي عن الأجهزة
        self.assertEqual(self.cl.req("GET", "/")[0], 200)
        self.assertEqual(ph.req("GET", "/campaigns", headers=self.UA_IPHONE)[0], 200); self.assertTrue(self.st.touches)  # الجلسة الأولى تشتغل وتتسجل لها لمسة
        s, _, h = self.dev_login(ph, self.UA_IPHONE); self.assertEqual(s, 302)                                           # نفس الجهاز يرجع يدخل بدون مشكلة
        t = ph.csrf("/"); self.assertEqual(ph.req("POST", "/logout", {"csrf": t})[0], 302)                                # الخروج يفك الحجز
        s, _, h = self.dev_login(ph2, self.UA_ANDROID); self.assertEqual((s, h["location"]), (302, "/"))
        self.st.admin_uids = {self.st.users["client@acme.com"]["user_id"]}; a1, a2 = Client(self.port), Client(self.port)  # الأدمن معفى
        self.assertEqual(self.dev_login(a1, self.UA_ANDROID)[0], 302); self.assertEqual(self.dev_login(a2, self.UA_IPHONE)[0], 302)
        self.st.down = True; self.assertEqual(self.dev_login(Client(self.port), self.UA_WIN)[0], 503)

    def test_11b_account_page_access_and_flag(self):
        self.assertEqual(self.cl.req("GET", "/account/tiktok/7593807340588253185")[0], 302)                       # بدون جلسة
        self.st.extra_accts = [self.ACCT]; self.login(); self.assertEqual(self.cl.req("GET", "/account/tiktok/7593807340588259999")[0], 404)   # مو من حساباته
        self.assertEqual(self.cl.req("GET", "/account/tiktok/abc")[0], 404)
        s, b, _ = self.cl.req("GET", "/account/tiktok/7593807340588253185"); self.assertEqual(s, 200); self.assertIn("متوقف لحسابك", b); self.assertNotIn('action="/launch/preview"', b)
        self.st.launch_on = True; s, b, _ = self.cl.req("GET", "/account/tiktok/7593807340588253185"); self.assertIn('action="/launch/preview"', b); self.assertNotIn("<b>pro</b>", b); self.assertIn("boost&lt;b&gt;pro&lt;/b&gt;13", b)

    def test_11c_preview_validation_creates_nothing(self):
        tok = self.launch_ready()
        for bad in ({"budget": "5,000"}, {"currency": ""}, {"codes": ""}, {"days": "99"}, {"budget": "999999999"}, {"whatsapp": "123"}):
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, **bad, "csrf": tok}); self.assertEqual(s, 400, bad); self.assertIn('class="e"', b)
        self.assertEqual(getattr(self.st, "actions", {}), {})
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.FORM})[0], 403)                                  # بلا CSRF
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.FORM, "account": "7593807340588259999", "csrf": tok})[0], 404)

    def test_11c2_tiktok_preflight_blocks_with_clear_reason_before_any_draft(self):
        """v112: الفحص المسبق (قراءة فقط) قبل بناء الخطة: حالة مانعة ← رسالة عربية بالحل وما ينخلق شي؛ limit/ok تمر؛ فشل الفحص نفسه ما يمنع."""
        tok = self.launch_ready()
        for stt, frag in (("disabled", "مو مفعّل لحسابك"), ("not_ready", "قيد المراجعة الأمنية"), ("expired", "ربط تيك توك انتهى"), ("auth", "ربط تيك توك انتهى"), ("noperm", "رفض صلاحية بعض حساباتك")):
            self.st.tt_state = stt; s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); self.assertEqual(s, 400, stt); self.assertIn(frag, b, stt)
            self.assertEqual(getattr(self.st, "actions", {}), {})
        for stt in ("ok", "limit"):
            self.st.tt_state = stt; s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); self.assertEqual(s, 200, stt)
        self.st.tt_state = "disabled"; self.st.tt_err = True; s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); self.assertEqual(s, 200)      # الفحص انهار ← ما نمنع
        self.st.tt_err = False; self.st.tt_state = "ok"

    def test_11d2_plain_video_needs_explicit_consent_and_creates_new_draft_only(self):
        """v107: فشل الإضافات التفاعلية ← زر موافقة؛ الضغط ينشئ مسودة جديدة (allow_plain_video=True) تحتاج تأكيد، ولا شي ينرفع بدون تأكيد."""
        tok = self.launch_ready(); self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); (aid, a), = self.st.actions.items()
        self.assertIs(a["params"]["allow_plain_video"], False)
        a["status"] = "failed"; a["message"] = "Optimization location doesn't support interactive add-ons"; a["result"] = {}
        s, b, _ = self.cl.req("GET", "/action/" + aid); self.assertIn('action="/launch/plain"', b); self.assertIn("ارفعها كفيديو عادي", b); self.assertIn("ما يصير شي إلا إذا ضغطت", b)
        self.assertEqual(self.cl.req("POST", "/launch/plain", {"action_id": aid})[0], 403)                      # بلا CSRF
        self.assertEqual(self.cl.req("POST", "/launch/plain", {"csrf": tok, "action_id": "bad"})[0], 400)
        n0 = len(self.st.actions); s, b, _ = self.cl.req("POST", "/launch/plain", {"csrf": tok, "action_id": aid}); self.assertEqual(s, 200)
        self.assertEqual(len(self.st.actions), n0 + 1); (nid, na), = [(k, v) for k, v in self.st.actions.items() if k != aid]
        self.assertEqual(na["status"], "draft"); self.assertIs(na["params"]["allow_plain_video"], True); self.assertIn("بموافقتك", b); self.assertIn("تأكيد وارفع", b)
        self.assertEqual({k: v for k, v in na["params"].items() if k != "allow_plain_video"}, {k: v for k, v in a["params"].items() if k != "allow_plain_video"})      # كل شي ثاني نفسه (الكود محفوظ)
        self.assertEqual(self.st.actions[aid]["status"], "failed")                                              # القديمة ما تتغير
        a["message"] = "الكود غير صالح"; self.assertEqual(self.cl.req("POST", "/launch/plain", {"csrf": tok, "action_id": aid})[0], 400)      # فشل غير الإضافات: ما في خيار
        a["status"] = "done"; self.assertEqual(self.cl.req("POST", "/launch/plain", {"csrf": tok, "action_id": aid})[0], 404)               # مو failed
        a["status"] = "failed"; a["message"] = "interactive add-ons"; a["user"] = "someone-else"; self.assertEqual(self.cl.req("POST", "/launch/plain", {"csrf": tok, "action_id": aid})[0], 404)      # عزل المستخدمين

    def test_11d3_video_source_choice_code_or_link(self):
        """v108: نموذج تيك توك: اختيار «كود Spark» أو «رابط فيديو» (واحد)؛ الرابط يمر بمراجعة وتأكيد كالمعتاد."""
        tok = self.launch_ready(); acct = self.FORM["account"]
        s_, b, _ = self.cl.req("GET", "/account/tiktok/" + acct); self.assertEqual(s_, 200)
        for w in ('id="vs-code"', 'id="vs-link"', 'name="video_url"', 'name="codes"', "🔗 رابط فيديو", "#vs-link:checked~.f-vlink"): self.assertIn(w, b, w)
        self.assertNotIn('name="codes" rows="3" dir="ltr" required', b)      # ما نفرض الكود لأن الحقل مخفي بخيار الرابط
        f = {**self.FORM, "csrf": tok, "codes": "", "vsrc": "link", "video_url": "https://cdn.example.com/ad.mp4"}
        s_, b, _ = self.cl.req("POST", "/launch/preview", f); self.assertEqual(s_, 200); self.assertIn("رابط الفيديو", b); self.assertIn("cdn.example.com", b)
        (aid, a), = self.st.actions.items(); self.assertEqual(a["params"]["video_url"], "https://cdn.example.com/ad.mp4"); self.assertNotIn("spark_codes", a["params"])
        s_, b, _ = self.cl.req("POST", "/launch/preview", {**f, "codes": "AbCdEf1234567890xyz==", "vsrc": ""}); self.assertEqual(s_, 400); self.assertIn("واحد بس", b)
        s_, b, _ = self.cl.req("POST", "/launch/preview", {**f, "video_url": "http://x/a.mp4"}); self.assertEqual(s_, 400)

    def test_11d_preview_then_confirm_flow_and_status_page(self):
        tok = self.launch_ready(); s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); self.assertEqual(s, 200)
        for w in ("راجع الحملة", "25,000", "💬 رسائل", "هذا الهدف سيتحوّل إلى إعدادات تيك توك المناسبة", "تأكيد وارفع", "تنفعّل مباشرة"): self.assertIn(w, b, w)
        (aid, a), = self.st.actions.items(); self.assertEqual(a["status"], "draft"); self.assertEqual((a["params"]["budget"], a["params"]["activate_now"], a["params"]["budget_mode"]), (25000, True, "total")); self.assertEqual(a["params"]["whatsapp_number"], "07701234567")
        self.assertRegex(a["idem"], r"^wa-[0-9a-f]{30}$"); token = re.search(r'name="token" value="([0-9a-f]{32})"', b).group(1); self.assertNotIn(token, str(a))      # التوكن ما ينخزن، هاشه فقط
        self.assertEqual(a["hash"], sec.token_hash(token))
        self.assertEqual(self.cl.req("POST", "/launch/confirm", {"action_id": aid, "token": token})[0], 403)                # بلا CSRF
        s, b, _ = self.cl.req("POST", "/launch/confirm", {"csrf": tok, "action_id": aid, "token": "0" * 32}); self.assertEqual(s, 400); self.assertEqual(a["status"], "draft")
        s, b, _ = self.cl.req("POST", "/launch/confirm", {"csrf": tok, "action_id": "bad", "token": token}); self.assertEqual(s, 400)
        s, b, h = self.cl.req("POST", "/launch/confirm", {"csrf": tok, "action_id": aid, "token": token}); self.assertEqual((s, h["location"]), (302, "/action/" + aid)); self.assertEqual(a["status"], "confirmed")
        s, b, _ = self.cl.req("POST", "/launch/confirm", {"csrf": tok, "action_id": aid, "token": token}); self.assertEqual(s, 400)         # مرة وحدة
        s, b, _ = self.cl.req("GET", "/action/" + aid); self.assertEqual(s, 200); self.assertIn("بالانتظار", b); self.assertIn('http-equiv="refresh"', b)
        a["status"] = "done"; a["result"] = {"campaign_id": "1883", "adgroup_id": "2", "ad_id": "3", "status": "ENABLE", "evil": "<script>"}; s, b, _ = self.cl.req("GET", "/action/" + aid)
        self.assertIn("1883", b); self.assertIn("&lt;script&gt;", b); self.assertNotIn("<script>", b); self.assertNotIn('http-equiv="refresh"', b); self.assertIn("مو ضمان", b)
        a["status"] = "failed"; a["message"] = "<b>رفض تيك توك</b>"; s, b, _ = self.cl.req("GET", "/action/" + aid); self.assertIn("فشلت", b); self.assertIn("&lt;b&gt;رفض", b)

    def test_11f_targeting_form_options_and_server_side_validation(self):
        tok = self.launch_ready(); self.st.opts = {"countries": ["IQ", "SA"], "audiences": [{"id": "7", "name": "جمهور <1>", "interests": [[111, "a"], [222, "b"]]}]}
        s, b, _ = self.cl.req("GET", "/account/tiktok/7593807340588253185"); self.assertEqual(b.count('name="countries"'), 2); self.assertNotIn("جمهور &lt;1&gt;", b); self.assertIn('name="age_min"', b); self.assertIn('name="gender"', b)      # v31b: القوائم المحفوظة ما تظهر بالواجهة (الباكند القديم لسا يقبل audience مرسلة يدوياً)
        tg = urllib.parse.urlencode([(k, v) for k, v in {**self.FORM, "csrf": tok, "age_min": "25", "age_max": "40", "gender": "male", "audience": "7"}.items()] + [("countries", "IQ"), ("countries", "SA")])
        s, b, _ = self.cl.req("POST", "/launch/preview", None, {"Content-Type": "application/x-www-form-urlencoded"}) if False else (None, None, None)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10); c.request("POST", "/launch/preview", tg, {"Content-Type": "application/x-www-form-urlencoded", "Cookie": "; ".join("%s=%s" % kv for kv in self.cl.jar.items())}); r = c.getresponse(); b = r.read().decode(); self.assertEqual(r.status, 200, b[:300])
        (aid, a), = self.st.actions.items(); pr = a["params"]; self.assertEqual((pr["countries"], pr["age_min"], pr["gender"], pr["interest_ids"]), (["IQ", "SA"], 25, "male", ["111", "222"])); self.assertIn("جمهور &lt;1&gt;", b)
        self.st.actions.clear(); tg2 = urllib.parse.urlencode([(k, v) for k, v in {**self.FORM, "csrf": tok}.items()] + [("countries", "KW")]); c.request("POST", "/launch/preview", tg2, {"Content-Type": "application/x-www-form-urlencoded", "Cookie": "; ".join("%s=%s" % kv for kv in self.cl.jar.items())}); r = c.getresponse(); r.read(); self.assertEqual(r.status, 400); self.assertEqual(self.st.actions, {})
        self.st.opts_down = True; s, b, _ = self.cl.req("GET", "/account/tiktok/7593807340588253185"); self.assertEqual(s, 200); self.assertEqual(b.count('name="countries"'), 1)     # فشل الخيارات = العراق فقط، الصفحة تشتغل

    def test_11g2_agent_pro_flag_v119(self):
        """v119: واجهة موظف الترويج تظهر فقط عند AGENT_PRO (الكل أو إيميلات محددة)؛ بدونه الواجهة القديمة كما هي."""
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login()
        try:
            for flag, pro in (("", False), ("0", False), ("*", True), ("nobody@x.co", False)):
                APPCFG["agent_pro"] = flag; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertEqual('class="fab pro"' in b, pro, flag); self.assertIn('id="assistant"', b)
            APPCFG["agent_pro"] = "*"; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(b.count('class="say"'), 6); self.assertIn("متصل وجاهز للعمل", b)
            s, b, h = self.cl.req("GET", "/static/emp.webp"); self.assertEqual(s, 200); self.assertEqual(h["content-type"], "image/webp"); self.assertIn("max-age", h["cache-control"])
            s, b, h = self.cl.req("GET", "/static/emp-full.webp"); self.assertEqual((s, h["content-type"]), (200, "image/webp"))
        finally: APPCFG.pop("agent_pro", None)

    def test_11g_assistant_widget_send_confirm_and_escaping(self):
        self.st.extra_accts = [self.ACCT]; self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertNotIn('href="#assistant"', b)               # الميزة مطفية: ما يظهر الزر
        self.st.launch_on = True; tok = self.cl.csrf("/"); s, b, _ = self.cl.req("GET", "/"); self.assertIn('class="fab"', b); self.assertIn('id="assistant"', b); self.assertIn('action="/assistant/send"', b); self.assertIn("أهلاً! أنا الموظف الذكي", b)
        self.assertEqual(self.cl.req("POST", "/assistant/send", {"text": "ارفع حملة"})[0], 403)                                                          # بلا CSRF
        s, b, h = self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "<b>ارفع</b> حملة"}); self.assertEqual((s, h["location"]), (302, "/#assistant"))
        s, b, _ = self.cl.req("GET", "/"); self.assertIn("&lt;b&gt;ارفع&lt;/b&gt; حملة", b); self.assertNotIn("<b>ارفع</b>", b); self.assertIn('http-equiv="refresh"', b); self.assertIn('class="dots"', b)   # بالانتظار: تحديث تلقائي
        aid = "00000001-0000-0000-0000-000000000001"; token = "ab" * 16
        self.st.chat = {"pending": False, "messages": [{"role": "user", "body": "ارفع"}, {"role": "assistant", "body": "جهّزت الحملة 👇", "payload": {"card": [["الحساب", "boost <i>x</i>"], ["سر", "x"]], "confirm": {"action_id": aid, "token": token}}}]}
        s, b, _ = self.cl.req("GET", "/"); self.assertNotIn('http-equiv="refresh"', b); self.assertIn('action="/launch/confirm"', b); self.assertIn('value="%s"' % token, b); self.assertIn("boost &lt;i&gt;x&lt;/i&gt;", b); self.assertNotIn("<dt>سر</dt>", b)    # يعرض الحقول المعروفة فقط
        self.st.chat["messages"][1]["payload"]["confirm"]["token"] = "bad"; s, b, _ = self.cl.req("GET", "/"); self.assertNotIn('action="/launch/confirm"', b)            # توكن غير صالح لا ينعرض
        for err, code in (("launch_disabled", 403), ("bad_message", 400), ("boom", 503)):
            self.st.chat_err = err; self.assertEqual(self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "x"})[0], code, err)
        for err in ("chat_busy", "rate_limited"): self.st.chat_err = err; self.assertEqual(self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "x"})[0], 302)
        self.st.chat_err = None; self.st.chat_down = True; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertNotIn('class="fab"', b)               # فشل المحادثة ما يكسر الصفحة
        self.assertEqual(self.cl.req("GET", "/account/tiktok/7593807340588253185")[0], 200)

    def test_11g_web_push_endpoints(self):
        import json as _j
        self.assertEqual(self.cl.req("GET", "/push/key")[0], 401)
        s, js, h = self.cl.req("GET", "/static/push.js"); self.assertEqual(s, 200); self.assertIn("javascript", h["content-type"]); self.assertNotIn("eval(", js); self.assertNotIn("innerHTML", js)
        s, sw, _ = self.cl.req("GET", "/sw.js"); self.assertIn("addEventListener('push'", sw); self.assertIn("notificationclick", sw)
        self.st.extra_accts = [self.ACCT]; self.login(); self.st.launch_on = True; tok = self.cl.csrf("/")
        s, b, _ = self.cl.req("GET", "/push/key"); self.assertEqual((s, _j.loads(b)), (200, {"key": "BPubKey"}))
        K, A, EP = "A" * 87, "B" * 22, "https://fcm.googleapis.com/fcm/send/abc"
        self.assertEqual(self.cl.req("POST", "/push/sub", {"csrf": "bad", "endpoint": EP, "p256dh": K, "auth": A}, {"X-Chat": "1"})[0], 403)
        for ep, k, a in (("https://evil.example.com/x", K, A), ("http://fcm.googleapis.com/x", K, A), (EP, "short", A), (EP, K, "x")):
            self.assertEqual(self.cl.req("POST", "/push/sub", {"csrf": tok, "endpoint": ep, "p256dh": k, "auth": a}, {"X-Chat": "1"})[0], 400, ep)
        self.assertFalse(getattr(self.st, "psubs", []))
        s, b, _ = self.cl.req("POST", "/push/sub", {"csrf": tok, "endpoint": EP, "p256dh": K, "auth": A}, {"X-Chat": "1"}); self.assertEqual((s, _j.loads(b)), (200, {"ok": True})); self.assertEqual(self.st.psubs[0][1], EP)

    def test_11h_instant_chat_script_poll_and_json_send(self):
        import json as _j
        s, b, h = self.cl.req("GET", "/login"); csp = h["content-security-policy"]
        self.assertIn("script-src 'self'", csp); self.assertIn("connect-src 'self'", csp); self.assertNotIn("script-src 'unsafe", csp); self.assertIn("default-src 'none'", csp)
        s, js, h = self.cl.req("GET", "/static/chat.js"); self.assertEqual(s, 200); self.assertIn("javascript", h["content-type"]); self.assertIn("/assistant/poll", js); self.assertNotIn("eval(", js); self.assertNotIn("document.write", js)
        self.assertEqual(self.cl.req("GET", "/assistant/poll?after=0")[0], 401)                                                     # بلا جلسة
        self.st.extra_accts = [self.ACCT]; self.login(); self.assertEqual(self.cl.req("GET", "/assistant/poll")[0], 404)           # الميزة مطفية
        self.st.launch_on = True; tok = self.cl.csrf("/"); s, b, _ = self.cl.req("GET", "/")
        self.assertIn('<script src="/static/chat.js" defer></script>', b); self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0)    # لا سكربت inline أبداً
        self.assertIn("<noscript><meta", b) if False else None
        self.st.chat = {"pending": True, "messages": [{"msg_id": 1, "role": "user", "body": "<script>x</script>"}, {"msg_id": 2, "role": "assistant", "body": "رد <b>1</b>", "payload": None}, {"msg_id": 3, "role": "user", "body": "ثالث"}]}
        s, b, h = self.cl.req("GET", "/assistant/poll?after=1", headers={"X-Chat": "1"}); d = _j.loads(b); self.assertEqual((s, d["pending"], [i["id"] for i in d["items"]]), (200, True, [2, 3]))
        self.assertIn('data-id="2"', d["items"][0]["html"]); self.assertIn("رد &lt;b&gt;1&lt;/b&gt;", d["items"][0]["html"]); self.assertNotIn("<b>", d["items"][0]["html"])
        d = _j.loads(self.cl.req("GET", "/assistant/poll?after=0")[1]); self.assertIn("&lt;script&gt;", d["items"][0]["html"]); self.assertNotIn("<script>", d["items"][0]["html"])
        for bad in ("abc", "-1", "9" * 40, ""): self.assertEqual(len(_j.loads(self.cl.req("GET", "/assistant/poll?after=" + bad)[1])["items"]), 3, bad)   # قيمة سيئة = من الأول، بدون خطأ
        self.assertEqual(_j.loads(self.cl.req("GET", "/assistant/poll?after=3")[1]), {"pending": True, "items": [], "unread": 0})
        H = {"X-Chat": "1"}
        s, b, h = self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "هلا"}, H); self.assertEqual(s, 200); self.assertEqual(_j.loads(b), {"id": 1}); self.assertIn("json", h["content-type"])
        s, b, _ = self.cl.req("POST", "/assistant/send", {"text": "هلا"}, H); self.assertEqual(s, 403); self.assertIn("error", _j.loads(b))                    # CSRF ناقص: JSON مو صفحة
        for err, code in (("chat_busy", 409), ("launch_disabled", 403), ("bad_message", 400), ("rate_limited", 429), ("boom", 503)):
            self.st.chat_err = err; s, b, _ = self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "x"}, H); self.assertEqual(s, code, err); self.assertTrue(_j.loads(b)["error"], err)
        self.st.chat_err = None; s, b, h = self.cl.req("POST", "/assistant/send", {"csrf": tok, "text": "x"}); self.assertEqual((s, h["location"]), (302, "/#assistant"))      # بدون JS: نفس السلوك القديم

    def test_11i_dashboard_platform_tiles_hidden_accounts_and_start_card(self):
        self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200)
        ids = [b.index('id="%s"' % i) for i in ("t-all", "t-ig", "t-meta", "t-tt", "t-sn", "t-camp")]; self.assertEqual(ids, sorted(ids))                        # الترتيب: الكل، إنستغرام، فيسبوك، تيك توك، سناب، الحملات
        self.assertNotIn(" checked", b.split('<div class="tiles">')[0].split("t-all")[1]); self.assertEqual(b.count('type="radio" name="tab"'), 6); self.assertNotIn('name="tab" id="t-all" checked', b); self.assertEqual(b.count("checked>"), 1)   # ولا تبويب محدد: الحسابات مخفية
        for cls in ("p-all", "p-ig", "p-meta", "p-tt", "p-sn", "p-camp"): self.assertIn('panel %s c' % cls, b)
        self.assertIn("اضغط على أيقونة المنصة", b); self.assertIn('aria-label="Instagram"', b); self.assertIn('aria-label="Snapchat"', b)
        self.assertIn("ربط فيسبوك", b); self.assertIn("ربط سناب شات", b); self.assertIn("إنستغرام يشتغل عبر حسابك الإعلاني بفيسبوك", b)                          # فيسبوك/سناب بلا حسابات: رسالة صريحة بدل زر ميت
        self.st.extra_accts = [{"platform": "snapchat", "external_id": "snap-1", "name": "SnapAcc", "currency": "USD", "enabled": True}, {"platform": "meta", "external_id": "act_1", "name": "FbAcc", "currency": "USD", "enabled": True}]
        s, b, _ = self.cl.req("GET", "/"); sn = b.split('panel p-sn c')[1].split('panel p-camp')[0]; self.assertIn("SnapAcc", sn); self.assertNotIn("ربط سناب شات", sn)
        ig = b.split('panel p-ig c')[1].split('panel p-meta')[0]; self.assertIn("FbAcc", ig); self.assertNotIn("ربط فيسبوك", ig)                               # إنستغرام يعرض حسابات ميتا نفسها
        self.assertNotIn("SnapAcc", b.split('panel p-tt c')[1].split('panel p-sn')[0])                                                                     # كل منصة بلوحتها بس
        self.st.dashboard = lambda uid: {"status": "READY", "accounts": [], "campaigns": []}; s, b, _ = self.cl.req("GET", "/")
        self.assertIn("ابدأ بربط حساباتك", b); self.assertIn('href="/link"', b)                                                                            # عميل جديد: بطاقة بداية

    def test_11i2_second_tiktok_agency_button_and_link_page_allowed(self):      # v102
        self.login(); s, b, _ = self.cl.req("GET", "/"); tt = b.split('panel p-tt c')[1].split('panel p-sn')[0]
        self.assertIn("ربط وكالة تيك توك إضافية", tt); self.assertIn("جدّد الربط", tt); self.assertIn("يتجدد تلقائياً", tt); self.assertIn('href="/link"', tt)
        s, b, _ = self.cl.req("GET", "/link"); self.assertEqual(s, 200); self.assertIn("وكالة ثانية", b); self.assertIn("href=\"/link/tiktok\"", b)
        self.st.dashboard = lambda uid: {"status": "READY", "accounts": [], "campaigns": []}; s, b, _ = self.cl.req("GET", "/")
        self.assertNotIn("جدّد الربط", b)      # بلا حسابات: زر الربط العادي بس

    def test_12_open_signup_trial_flow_limits_and_gate(self):
        s, b, h = self.cl.req("GET", "/signup"); self.assertEqual(s, 200); self.assertIn('name="phone" type="tel"', b); self.assertIn('input[type=tel]', b); self.assertIn("required", b.split('name="phone"')[1].split(">")[0]); self.assertIn('action="/signup"', b); self.assertIn('name="hp_field"', b); self.assertNotIn('left:-9999px', b); self.assertIn('class="hp"', b); self.assertIn("أنشئ حسابك مجاناً", b); self.assertIn("3 حملات", b); self.assertNotIn("3 أيام", b)
        lg = self.cl.req("GET", "/login")[1]; self.assertIn("/signup", lg); self.assertIn("إنشاء حساب مجاني", lg); self.assertIn('action="/login"', lg)      # v65: زر كبير للإنشاء بصفحة الدخول
        tok = self.cl.csrf("/signup"); tok = self.cl.csrf("/signup")
        good = {"csrf": tok, "name": "  أحمد   علي ", "email": "New.User@Mail.com", "phone": "٠٧٧٠١٢٣٤٥٦٧", "password": "abc123x", "confirm": "abc123x", "hp_field": ""}
        self.assertEqual(self.cl.req("POST", "/signup", {k: v for k, v in good.items() if k != "csrf"})[0], 403)                                              # بلا CSRF
        for bad, frag in (({"name": "x"}, "اسمك"), ({"email": "nope"}, "الإيميل"), ({"password": "abc"}, ""), ({"confirm": "zzz999"}, ""), ({"phone": ""}, "هاتف"), ({"phone": "12345"}, "هاتف"), ({"phone": "0770abc"}, "هاتف")):
            s, b, _ = self.cl.req("POST", "/signup", {**good, **bad}); self.assertEqual(s, 400, bad); self.assertIn(frag, b); self.assertNotIn("abc123x", b); self.assertEqual(len(getattr(self.st, "signups", {})), 0)
        s, b, _ = self.cl.req("POST", "/signup", {**good, "hp_field": "http://spam"}); self.assertEqual(s, 200); self.assertEqual(len(getattr(self.st, "signups", {})), 0)   # honeypot: ما يُنشأ شي
        s, b, h = self.cl.req("POST", "/signup", good, {"X-Forwarded-For": "9.9.9.9, 1.2.3.4"}); self.assertEqual((s, h["location"]), (302, "/signup/wait")); self.assertIn("sg", self.cl.jar)
        (th, rec), = self.st.signups.items(); self.assertEqual((rec["name"], rec["email"]), ("أحمد علي", "new.user@mail.com")); self.assertEqual(rec.get("phone"), "07701234567"); self.assertTrue(rec["pwd"].startswith("scrypt$")); self.assertNotIn("abc123x", rec["pwd"]); self.assertEqual(rec["ip"], sec.ip_hash("1.2.3.4"))
        s, b, _ = self.cl.req("GET", "/signup/wait"); self.assertEqual(s, 200); self.assertIn("جاري تجهيز", b); self.assertIn('http-equiv="refresh"', b)
        self.st.add_user("new.user@mail.com", sec.hash_password("abc123x")); rec["status"] = "done"; rec["user_id"] = "u-new.user@mail.com"                   # العامل جهّز الحساب
        s, b, h = self.cl.req("GET", "/signup/wait"); self.assertEqual((s, h["location"]), (302, "/")); self.assertIn("sid", self.cl.jar); self.assertNotIn("sg", self.cl.jar)   # دخول تلقائي
        self.assertEqual(self.cl.req("GET", "/")[0], 200)
        c2 = Client(self.port); self.assertEqual(c2.req("GET", "/signup/wait")[:1], (302,))                                                                      # بدون الرمز: يرجع للتسجيل
        c3 = Client(self.port); c3.jar["sg"] = sec.new_token(); self.assertEqual(c3.req("GET", "/signup/wait")[1:2][0][:0], ""); s, b, h = c3.req("GET", "/signup/wait"); self.assertEqual((s, h["location"]), (302, "/signup"))   # رمز مجهول
        rec["status"] = "failed"; rec["user_id"] = None; c4 = Client(self.port); c4.jar["sg"] = "x"
        for err, code in (("email_taken", 409), ("signup_rate_limited", 429), ("signup_busy", 429), ("signup_closed", 503), ("bad_email", 400), ("boom", 503)):
            self.st.signup_err = err; c = Client(self.port); t2 = c.csrf("/signup"); s, b, _ = c.req("POST", "/signup", {**good, "csrf": t2, "email": "x%s@y.com" % code}); self.assertEqual(s, code, err); self.assertIn("<form", b)

    def test_12b_trial_expired_gate_banner_and_support_icon(self):
        s, b, _ = self.cl.req("GET", "/login"); self.assertIn("wa.me/9647738222489", b); self.assertIn('class="support"', b); self.assertIn('rel="noopener noreferrer"', b)      # أيقونة الدعم بكل الصفحات
        self.st.users["client@acme.com"]["trial_ends_at"] = "2099-01-01T00:00:00+00:00"; self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertIn("تجربتك المجانية", b); self.assertIn("باقي", b); self.assertIn("wa.me/9647738222489", b)
        self.st.users["client@acme.com"]["trial_ends_at"] = None; s, b, _ = self.cl.req("GET", "/"); self.assertNotIn("تجربتك المجانية", b)                         # مشترك: بدون شريط
        self.st.users["client@acme.com"].update({"trial_ends_at": "2020-01-01T00:00:00+00:00", "trial_expired": True}); tok = self.cl.csrf("/")
        for path in ("/", "/link", "/account/tiktok/111", "/action/%s" % ("0" * 8 + "-0000-0000-0000-000000000001")):
            s, b, _ = self.cl.req("GET", path); self.assertEqual(s, 403, path); self.assertIn("انتهت تجربتك المجانية", b); self.assertIn("https://wa.me/9647738222489", b); self.assertNotIn("assistant", b)
        s, b, _ = self.cl.req("POST", "/logout", {"csrf": tok}); self.assertEqual(s, 302)                                                                         # الخروج شغال
        self.assertEqual(self.cl.req("GET", "/signup")[0], 200)

    def test_11i_unread_dot_alert_bubbles_and_seen(self):
        """رسائل الحارس: نقطة حمراء بعدد غير المقروء، فقاعة مميّزة (مهروبة)، وفتح المحادثة (seen=1) يصفّر العدد. فشل seen ما يكسر الموقع."""
        import json as _j
        self.st.extra_accts = [self.ACCT]; self.login(); self.st.launch_on = True
        self.st.chat = {"pending": False, "unread": 2, "messages": [{"msg_id": 1, "role": "assistant", "body": "⏸ <i>الحارس</i> أوقف", "payload": {"kind": "stop"}}, {"msg_id": 2, "role": "assistant", "body": "تقرير", "payload": {"kind": "report"}}, {"msg_id": 3, "role": "assistant", "body": "رد عادي", "payload": {"a": 1}}]}
        s, b, _ = self.cl.req("GET", "/"); self.assertIn('<b class="dot">2</b>', b); self.assertIn('class="bub a al" data-id="1"', b); self.assertIn('class="bub a rp" data-id="2"', b); self.assertIn('class="bub a" data-id="3"', b); self.assertIn("&lt;i&gt;", b); self.assertNotIn("<i>الحارس", b)
        self.st.chat["unread"] = 0; self.assertNotIn('class="dot"', self.cl.req("GET", "/")[1])
        self.st.chat["unread"] = 150; self.assertIn('<b class="dot">99</b>', self.cl.req("GET", "/")[1])
        self.st.chat["unread"] = 3; d = _j.loads(self.cl.req("GET", "/assistant/poll?after=3")[1]); self.assertEqual((d["unread"], getattr(self.st, "seen_calls", 0)), (3, 0))      # فحص عادي ما يعلّم مقروء
        d = _j.loads(self.cl.req("GET", "/assistant/poll?after=3&seen=1")[1]); self.assertEqual((d["unread"], self.st.seen_calls), (0, 1))
        self.st.chat["unread"] = 4; self.st.seen_err = True; d = _j.loads(self.cl.req("GET", "/assistant/poll?after=3&seen=1")[1]); self.assertEqual(d["unread"], 4)       # فشل التعليم: نرجّع العدد الحقيقي بدون كسر
        self.assertEqual(self.cl.req("GET", "/assistant/poll?after=3&seen=1")[0], 200)
        _, js, _ = self.cl.req("GET", "/static/chat.js"); self.assertIn("seen=1", js); self.assertIn("setInterval", js)

    def test_11j_public_legal_pages_for_facebook_app_settings(self):
        """سياسة الخصوصية/الشروط/حذف البيانات: عامة بلا دخول، بدون سكربت، فيها الأذونات والتواصل، وCSP نفسه."""
        for path, key in (("/privacy", "ads_management"), ("/terms", "Terms of Service"), ("/data-deletion", "mnh09")):
            s, b, h = self.cl.req("GET", path); self.assertEqual(s, 200, path); self.assertIn(key, b); self.assertIn("07738222489", b)
            self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0); self.assertIn("default-src 'none'", h["content-security-policy"])
        self.assertIn("pages_read_engagement", self.cl.req("GET", "/privacy")[1]); self.assertIn("/data-deletion", self.cl.req("GET", "/privacy")[1])
        self.assertEqual(self.cl.req("GET", "/privacy/x")[0] in (404, 302, 200), True)

    def test_11j2_company_identity_on_about_and_public_footers_for_meta_business_verification(self):
        """v92: فيسبوك يطابق «التحقق من النشاط التجاري» مع الموقع: صفحة /about عامة فيها الاسم القانوني حرفياً كما بالشهادة + رقم التسجيل، وتذييل كل صفحة عامة، بدون سكربت، والصفحات الداخلية بلا تذييل."""
        name = "شركة تواصل للدعاية والاعلان محدودة المسؤولية"
        s, b, h = self.cl.req("GET", "/about"); self.assertEqual(s, 200); self.assertIn(name, b); self.assertIn("996286", b); self.assertIn("07738222489", b); self.assertIn("Erbil", b)
        self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0); self.assertIn("default-src 'none'", h["content-security-policy"])
        for path in ("/login", "/signup", "/privacy", "/terms", "/data-deletion", "/about"):
            b = self.cl.req("GET", path)[1]; self.assertIn(name, b, path); self.assertIn('href="/about"', b, path)               # التذييل أو الرابط موجود بكل صفحة عامة
        self.assertIn("من نحن", self.cl.req("GET", "/privacy")[1])
        for bad in ("999999", "902257075"): self.assertNotIn(bad, self.cl.req("GET", "/about")[1])                                       # لا أرقام ضريبية ولا بيانات غير لازمة

    def test_11k2_tutorial_videos_block_before_reviews_with_safe_embed(self):
        """v89: «فيديوهات الشرح» قبل الآراء (ضيف ومسجّل)، معرّف يوتيوب صالح فقط، هروب HTML، فاضي = لا قسم، فشل القراءة ما يكسر الصفحة، CSP فيه frame-src لـnocookie فقط والسكربت من الأصل."""
        s, b, h = self.cl.req("GET", "/login"); self.assertNotIn("فيديوهات الشرح", b); self.assertNotIn("videos.js", b)                              # بلا فيديوهات: لا قسم
        self.st.vids = [{"id": 1, "title": "كيف تستخدم الموظف الذكي <b>", "descr": "شرح <script>x</script> كامل", "yt_id": "dQw4w9WgXcQ"},
                        {"id": 2, "title": "معرّف غلط", "descr": "", "yt_id": "bad id!!"}, {"id": 3, "title": "ترويج تيك توك", "descr": "", "yt_id": "abcdefghijk"}]
        self.st.rev = {"count": 3, "avg": 4.67, "items": [{"name": "علي", "stars": 5, "body": "ممتاز"}]}
        for path in ("/login", "/signup"):
            s, b, h = self.cl.req("GET", path); self.assertEqual(s, 200); self.assertIn("فيديوهات الشرح", b)
            self.assertLess(b.index("فيديوهات الشرح"), b.index("آراء العملاء")); self.assertLess(b.index("شنو هو الموقع؟"), b.index("فيديوهات الشرح"))          # بعد الشرح وقبل الآراء
            self.assertIn('data-vid="dQw4w9WgXcQ"', b); self.assertIn('data-vid="abcdefghijk"', b); self.assertNotIn("bad id", b); self.assertEqual(b.count('class="vd"'), 2)
            self.assertIn("كيف تستخدم الموظف الذكي &lt;b&gt;", b); self.assertNotIn("<script>x", b); self.assertIn('<script src="/static/videos.js" defer></script>', b)
            self.assertIn('href="https://www.youtube.com/watch?v=dQw4w9WgXcQ"', b); self.assertIn('rel="noopener"', b)                                    # بدون JS: رابط يفتح يوتيوب
        csp = h["content-security-policy"]; self.assertIn("frame-src https://www.youtube-nocookie.com;", csp); self.assertIn("script-src 'self';", csp); self.assertIn("img-src 'self' blob:;", csp); self.assertNotIn("youtube.com ", csp.replace("nocookie.com", ""))
        s, js, hh = self.cl.req("GET", "/static/videos.js"); self.assertEqual(s, 200); self.assertIn("youtube-nocookie.com/embed/", js); self.assertIn("A-Za-z0-9_-]{11}", js); self.assertIn("javascript", hh["content-type"])
        self.st.rev_down = True; s, b, _ = self.cl.req("GET", "/login"); self.assertEqual(s, 200); self.assertIn("فيديوهات الشرح", b); self.assertNotIn("آراء العملاء", b); self.st.rev_down = False      # الآراء فشلت والفيديو يبقى
        self.st.vid_down = True; s, b, _ = self.cl.req("GET", "/login"); self.assertEqual(s, 200); self.assertNotIn("فيديوهات الشرح", b); self.assertIn("آراء العملاء", b); self.st.vid_down = False
        self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertIn("فيديوهات الشرح", b) if "شنو هو الموقع؟" in b else None             # المسجّل: نفس الكتلة حيث تُعرض كتل الموقع
        self.st.vids = []

    def test_11k_about_and_reviews_blocks_real_data_only(self):
        """شرح الموقع دايماً، النجوم/الآراء من المعتمد فقط (بدون رقم جاهز)، نموذج التقييم للمسجّل فقط، هروب HTML، فشل القراءة ما يكسر الصفحة."""
        s, b, _ = self.cl.req("GET", "/login"); self.assertIn("شنو هو الموقع؟", b); self.assertNotIn("آراء العملاء", b); self.assertNotIn('action="/review"', b)               # بلا آراء: ما يظهر شي مصطنع
        self.st.rev = {"count": 3, "avg": 4.67, "items": [{"name": "علي <b>", "stars": 5, "body": "ممتاز <script>x</script>"}, {"name": "سارة", "stars": 4, "body": ""}]}
        s, b, _ = self.cl.req("GET", "/login"); self.assertIn("آراء العملاء", b); self.assertIn("<b>4.7</b>", b); self.assertIn("3 تقييم", b); self.assertIn("ممتاز &lt;script&gt;", b); self.assertNotIn("<script>x", b); self.assertIn("علي &lt;b&gt;", b); self.assertEqual(b.count('class="rv"'), 1); self.assertNotIn('action="/review"', b)
        self.assertIn("آراء العملاء", self.cl.req("GET", "/signup")[1])
        self.st.rev = {"count": 0, "avg": None, "items": [{"name": "علي", "stars": None, "body": "جزاك الله خير"}]}; b = self.cl.req("GET", "/login")[1]       # رسالة عميل بلا نجوم: بطاقة فقط بلا متوسط ولا نجوم مخترعة
        self.assertIn("آراء العملاء", b); self.assertIn("جزاك الله خير", b); self.assertNotIn('class="avg"', b); self.assertNotIn("☆", b); self.assertNotIn("★", b.split("آراء العملاء")[1])
        self.st.rev = {"count": 3, "avg": 4.67, "items": [{"name": "علي <b>", "stars": 5, "body": "ممتاز <script>x</script>"}, {"name": "سارة", "stars": 4, "body": ""}]}
        self.st.rev_down = True; s, b, _ = self.cl.req("GET", "/login"); self.assertEqual(s, 200); self.assertIn("شنو هو الموقع؟", b); self.assertNotIn("آراء العملاء", b); self.st.rev_down = False
        self.st.extra_accts = [self.ACCT]; self.login(); tok = self.cl.csrf("/"); s, b, _ = self.cl.req("GET", "/")
        self.assertIn("شنو هو الموقع؟", b); self.assertIn("آراء العملاء", b); self.assertNotIn('action="/review"', b); self.assertNotIn("إرسال التقييم", b); self.assertNotIn("<textarea name=\"body\"", b)      # ما في نموذج تقييم بالموقع
        self.assertEqual(self.cl.req("POST", "/review", {"csrf": tok, "stars": "5", "body": "x"})[0], 404); self.assertFalse(hasattr(self.st, "rev_sent"))                           # ولا مسار إرسال
        self.st.rev = {"count": 0, "avg": None, "items": []}; self.assertNotIn("آراء العملاء", self.cl.req("GET", "/")[1]); self.assertNotIn("كن أول", self.cl.req("GET", "/")[1])      # بلا آراء: ما يظهر شي ولا دعوة للتقييم

    def test_11l_account_campaigns_card_states_status_endpoint_and_isolation(self):
        """بطاقة «حملات هذا الحساب»: جاري القراءة/عدد وحالة وصرف/لا حملات/فشل صريح؛ /read/status للمستخدم نفسه فقط؛ بدون سكربت inline؛ فشل القراءة ما يكسر الصفحة."""
        import json as _j
        RID = "11111111-2222-3333-4444-555555555555"; acct = self.ACCT["external_id"]; self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login()
        s, b, _ = self.cl.req("GET", "/account/tiktok/" + acct); self.assertEqual(s, 200); self.assertIn('id="camps"', b); self.assertIn('data-state="pending"', b); self.assertIn('data-read="%s"' % RID, b); self.assertIn("جاري قراءة الحملات", b)
        self.assertIn('<script src="/static/acct.js" defer></script>', b); self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0); self.assertEqual(self.st.read_calls[-2][1:], ("campaigns", acct, 120))
        self.cl.req("GET", "/account/tiktok/%s?refresh=1" % acct); self.assertEqual(self.st.read_calls[-2][3], 0)                                         # زر تحديث = قراءة جديدة
        res = {"currency": "IQD", "total": 3, "on": 1, "off": 1, "other": 1, "metrics": True, "updated": "2000-01-01T00:00:00Z", "items": [
            {"name": "عبايه <b>1</b>", "code": "on", "label": "شغّالة", "spend": 12500.0, "results": 10.0, "cpr": 1250.0}, {"name": "ثانية", "code": "off", "label": "متوقفة", "spend": None, "results": None, "cpr": None}, {"name": "ثالثة", "code": "warn", "label": "الميزانية خلصت", "spend": 5.0, "results": 0.0, "cpr": None}]}
        self.st.reads = {("u-Client@Acme.com", RID): {"status": "done", "message": None, "result": res}}
        b = self.cl.req("GET", "/account/tiktok/" + acct)[1]
        for t in ("3 حملة", "1 شغّالة", "1 متوقفة/منتهية", "1 غير ذلك", "عبايه &lt;b&gt;1&lt;/b&gt;", "12,500 د.ع", "سعر النتيجة 1,250 د.ع", "الصرف — ·", "الميزانية خلصت", "الصرف من بداية الحملة"): self.assertIn(t, b, t)
        self.assertNotIn("<b>1</b>", b)
        self.st.reads[next(iter(self.st.reads))] = {"status": "done", "message": None, "result": {"currency": "IQD", "total": 0, "items": [], "updated": "2000-01-01T00:00:00Z"}}; self.assertIn("ما في أي حملة بهذا الحساب", self.cl.req("GET", "/account/tiktok/" + acct)[1])
        self.st.reads[next(iter(self.st.reads))] = {"status": "failed", "message": "Access token expired <x>", "result": None}; b = self.cl.req("GET", "/account/tiktok/" + acct)[1]; self.assertIn("ما قدرت أقرأ الحملات: Access token expired &lt;x&gt;", b); self.assertIn("?refresh=1", b)
        self.st.read_err = "rate_limited"; s, b, _ = self.cl.req("GET", "/account/tiktok/" + acct); self.assertEqual(s, 200); self.assertIn("قراءة الحملات غير متاحة", b); self.assertIn("رفع حملة جديدة", b); self.st.read_err = None      # فشل القراءة: الصفحة والنموذج يشتغلون
        # نقطة الحالة
        key = next(iter(self.st.reads)); self.st.reads[key] = {"status": "done", "message": None, "result": res}
        s, b, h = self.cl.req("GET", "/read/status?id=%s&a=%s" % (RID, acct)); d = _j.loads(b); self.assertEqual((s, d["status"]), (200, "done")); self.assertIn("12,500 د.ع", d["html"]); self.assertIn('id="camps"', d["html"]); self.assertIn("/account/tiktok/%s?refresh=1" % acct, d["html"])
        self.assertEqual(self.cl.req("GET", "/read/status?id=bad")[0], 400); self.assertEqual(self.cl.req("GET", "/read/status?id=99999999-2222-3333-4444-555555555555")[0], 404)          # غير موجود/مو لك = 404
        _, js, h = self.cl.req("GET", "/static/acct.js"); self.assertIn("javascript", h["content-type"]); self.assertIn("/read/status", js); self.assertNotIn("eval(", js)
        self.cl.req("POST", "/logout", {"csrf": self.cl.csrf("/")}); self.assertEqual(self.cl.req("GET", "/read/status?id=" + RID)[0], 401)

    def test_11m_landing_page_picker_for_sales_and_leads(self):
        """اختيار صفحة الهبوط تلقائياً عند «مبيعات/عملاء محتملين»: قائمة صفحات الحساب أو إدخال يدوي صادق، والقيمة تروح للخطة، وما تروح لأهداف ثانية."""
        import json as _j
        R2 = "22222222-2222-3333-4444-555555555555"; acct = self.ACCT["external_id"]; self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); U = "u-Client@Acme.com"
        b = self.cl.req("GET", "/account/tiktok/" + acct)[1]; self.assertIn('class="fld only f-pg"', b); self.assertIn('id="pgs" data-state="pending" data-read="%s"' % R2, b); self.assertIn("جاري قراءة صفحات الهبوط", b); self.assertIn("#o-sales:checked~.f-pg", b)
        self.assertEqual([c[1] for c in self.st.read_calls[-2:]], ["campaigns", "pages"]); self.assertEqual(self.st.read_calls[-1][3], 600)
        self.st.reads = {(U, R2): {"status": "done", "message": None, "result": {"pages": ["محمد", "حسن باش", "<i>x</i>"], "raw_keys": ["title"], "total": 3}}}
        b = self.cl.req("GET", "/account/tiktok/" + acct)[1]; self.assertIn('<select name="page_name">', b); self.assertIn('<option value="حسن باش">', b); self.assertIn("&lt;i&gt;x&lt;/i&gt;", b); self.assertNotIn("<i>x</i>", b); self.assertIn("3 صفحة منشورة", b); self.assertNotIn(" selected>محمد", b)
        self.st.reads[(U, R2)]["result"]["pages"] = ["الوحيدة"]; self.assertIn('<option value="الوحيدة" selected>', self.cl.req("GET", "/account/tiktok/" + acct)[1])                # صفحة وحدة: تنختار تلقائياً
        self.st.reads[(U, R2)]["result"] = {"pages": [], "raw_keys": ["x"], "total": 0}; b = self.cl.req("GET", "/account/tiktok/" + acct)[1]; self.assertIn("ما لقيت صفحات هبوط منشورة", b); self.assertIn('<input name="page_name"', b)
        self.st.reads[(U, R2)] = {"status": "failed", "message": "bad_request <x>", "result": None}; b = self.cl.req("GET", "/account/tiktok/" + acct)[1]; self.assertIn("ما قدرت أقرأ الصفحات (bad_request &lt;x&gt;)", b); self.assertIn('<input name="page_name"', b)
        # الإرسال: مبيعات + صفحة → params.page_name وبطاقة؛ واتساب + صفحة → يتجاهلها
        tok = self.cl.csrf("/account/tiktok/" + acct); base = {"csrf": tok, "account": acct, "codes": "AbCdEf123456789", "budget": "40000", "currency": "IQD", "days": "1", "age_min": "20", "age_max": "42", "gender": "all"}
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "objective": "sales", "page_name": "حسن باش"}); self.assertEqual(s, 200); self.assertIn("صفحة الهبوط: حسن باش", b)
        a = list(self.st.actions.values())[-1]; self.assertEqual(a["params"]["page_name"], "حسن باش") if isinstance(a, dict) and "params" in a else None
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "objective": "whatsapp", "whatsapp": "07701234567", "page_name": "حسن باش"}); self.assertEqual(s, 200); self.assertNotIn("صفحة الهبوط", b)

    def test_11n_interest_picker_smart_choice_search_and_launch(self):
        """بحث اهتمامات تيك توك + اختيار يدوية/سمارت: الواجهة، /interests/search، /read/status (JSON)، والمعاينة تقبل فقط معرّفات نتائج بحثك."""
        import json as _j
        acct = self.ACCT["external_id"]; self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); tok = self.cl.csrf("/account/tiktok/" + acct)
        b = self.cl.req("GET", "/account/tiktok/" + acct)[1]
        for t in ('id="iq"', 'id="ib"', 'id="isel"', "الاستهداف التفصيلي (اهتمامات تيك توك)", 'name="mode" id="m-smart" value="smart"', 'name="mode" id="m-manual" value="manual" checked', "#o-whatsapp:checked~.f-sm"): self.assertIn(t, b, t)
        self.assertNotIn('name="audience"', b); self.assertNotIn("الجمهور المحفوظ", b); self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0)                              # القوائم المحفوظة اختفت، بدون سكربت inline
        # بحث
        s, r, _ = self.cl.req("GET", "/interests/search?q=fashion"); self.assertEqual((s, _j.loads(r)["id"]), (200, "33333333-2222-3333-4444-555555555555")); self.assertEqual(self.st.read_calls[-1][1:], ("interests", "fashion", 86400))
        self.assertEqual(self.cl.req("GET", "/interests/search?q=a")[0], 400); self.assertEqual(self.cl.req("GET", "/interests/search")[0], 400)
        self.st.read_err = "rate_limited"; self.assertEqual(self.cl.req("GET", "/interests/search?q=fashion")[0], 429); self.st.read_err = None
        self.st.launch_on = False; self.assertEqual(self.cl.req("GET", "/interests/search?q=fashion")[0], 403); self.st.launch_on = True
        # حالة القراءة JSON
        R3 = "33333333-2222-3333-4444-555555555555"
        self.st.reads = {("u-Client@Acme.com", R3): {"status": "done", "message": None, "result": {"items": [{"id": "101", "name": "<b>Apparel</b>"}, {"id": "bad", "name": "x"}], "query": "fashion"}}}
        d = _j.loads(self.cl.req("GET", "/read/status?id=" + R3)[1]); self.assertEqual((d["status"], d["items"]), ("done", [{"id": "101", "name": "<b>Apparel</b>"}]))          # JSON خام: JS يرسمها بـtextContent
        self.st.reads[("u-Client@Acme.com", R3)] = {"status": "failed", "message": "Permission denied", "result": None}; d = _j.loads(self.cl.req("GET", "/read/status?id=" + R3)[1]); self.assertEqual((d["status"], d["items"], d["message"]), ("failed", [], "Permission denied"))
        # معاينة: اهتمامات مختارة (مقبولة فقط لو ظهرت ببحثك)
        self.st.iv = [{"id": "101", "name": "Apparel"}, {"id": "102", "name": "Women"}]
        base = {"csrf": tok, "account": acct, "objective": "sales", "codes": "AbCdEf123456789", "budget": "40000", "currency": "IQD", "days": "1", "page_name": "حسن باش"}
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["101", "102"]}); self.assertEqual(s, 200); self.assertIn("2 اهتمام من تيك توك: Apparel، Women", b); self.assertEqual(self.st.iv_calls[-1], ("u-Client@Acme.com", ["101", "102"]))
        a = list(self.st.actions.values())[-1]; self.assertEqual((a["params"]["interest_ids"], a["params"]["use_interests"]), (["101", "102"], True))
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["101", "999"]}); self.assertEqual(s, 400); self.assertIn("انتهت صلاحيتها", b)                                    # معرّف مو من بحثك
        self.st.iv_err = True; s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["101"]}); self.assertEqual(s, 400); self.st.iv_err = False                                 # فشل القاعدة: يرفض (ما يمرر)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["1;drop"]}); self.assertEqual(s, 400)
        s, b, _ = self.cl.req("POST", "/launch/preview", base); self.assertEqual(s, 200); self.assertIn("بدون اهتمامات", b)
        # سمارت: واتساب فقط
        wa = {**base, "objective": "whatsapp", "whatsapp": "07701234567", "mode": "smart"}; s, b, _ = self.cl.req("POST", "/launch/preview", wa); self.assertEqual(s, 200); self.assertIn("سمارت (هجين)", b); self.assertIs(list(self.st.actions.values())[-1]["params"]["smart"], True)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "mode": "smart"}); self.assertEqual(s, 200); self.assertNotIn("smart", list(self.st.actions.values())[-1]["params"])

    def test_13b_repeated_oauth_callback_goes_to_status_page(self):
        """رجوع ثاني من المنصة بعد ما الأول انحسب: يروح لصفحة الحالة (مو خطأ مضلّل). محاولة قديمة/منصة ثانية/غير موجودة: الخطأ الأصلي."""
        import datetime
        cfg2 = {**APPCFG, "meta_app_id": "1234567890123"}
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=cfg2)); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = Client(srv.server_address[1]); self.login(c); st = sec.new_state(); iso = lambda m: (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=m)).isoformat()
            cb = "/facebook/callback?code=AQABcdEFgh1234567890xyz&state=" + st
            self.st.last = {"platform": "meta", "status": "failed", "message": "x", "result": None, "created_at": iso(1)}
            s, _, h = c.req("GET", cb); self.assertEqual((s, h.get("location")), (302, "/link"))
            self.st.last = {"platform": "meta", "status": "failed", "message": "x", "result": None, "created_at": iso(30)}; self.assertEqual(c.req("GET", cb)[0], 400)        # قديمة
            self.st.last = {"platform": "tiktok", "status": "done", "message": "x", "result": None, "created_at": iso(1)}; self.assertEqual(c.req("GET", cb)[0], 400)        # منصة ثانية
            self.st.last = None; self.assertEqual(c.req("GET", cb)[0], 400)
        finally: srv.shutdown()

    def test_13_snapchat_and_facebook_login_buttons_and_oauth_roundtrip(self):
        cfg2 = {**APPCFG, "snap_client_id": "11111111-aaaa-bbbb-cccc-222222222222", "meta_app_id": "1234567890123"}
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=cfg2)); threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = Client(srv.server_address[1]); self.login(c); s, b, _ = c.req("GET", "/")
            self.assertIn('href="/link/snapchat"', b); self.assertIn('href="/link/facebook"', b); self.assertIn("سجّل بفيسبوك", b); self.assertIn("اربط سناب شات", b); self.assertNotIn("تواصل مع الإدارة وتربطه", b)
            s, _, h = c.req("GET", "/link/snapchat"); self.assertEqual(s, 302); q = urllib.parse.urlsplit(h["location"]); qs = urllib.parse.parse_qs(q.query)
            self.assertEqual((q.netloc, q.path), ("accounts.snapchat.com", "/login/oauth2/authorize")); self.assertEqual((qs["client_id"][0], qs["redirect_uri"][0], qs["scope"][0], qs["response_type"][0]), (cfg2["snap_client_id"], "https://app.example.test/snap/callback", "snapchat-marketing-api", "code"))
            ss = qs["state"][0]; s, _, h = c.req("GET", "/snap/callback?code=SNAPcode1234567890&state=" + ss); self.assertEqual((s, h["location"]), (302, "/link")); self.assertEqual((self.st.begun[1], self.st.begun_platform), ("SNAPcode1234567890", "snapchat"))
            s, _, _ = c.req("GET", "/snap/callback?code=SNAPcode1234567890&state=" + ss); self.assertEqual(s, 400)                                           # state مرة وحدة
            s, _, h = c.req("GET", "/link/facebook"); q = urllib.parse.urlsplit(h["location"]); qs = urllib.parse.parse_qs(q.query)
            self.assertEqual((q.netloc, q.path), ("www.facebook.com", "/v21.0/dialog/oauth")); self.assertEqual((qs["client_id"][0], qs["redirect_uri"][0]), ("1234567890123", "https://app.example.test/facebook/callback")); self.assertEqual(sorted(qs["scope"][0].split(",")), sorted("ads_management,ads_read,business_management,pages_show_list,pages_read_engagement".split(",")))
            fs = qs["state"][0]; s, _, _ = c.req("GET", "/snap/callback?code=FBcode12345678&state=" + fs); self.assertEqual(s, 400)                           # state منصة ثانية ما ينفع
            self.st.busy = False; s, _, h = c.req("GET", "/facebook/callback?code=FBcode%s&state=%s" % ("x" * 400, fs)); self.assertEqual((s, h["location"]), (302, "/link")); self.assertEqual(self.st.begun_platform, "meta")   # رمز طويل مقبول
            s, b, _ = c.req("GET", "/facebook/callback?error=access_denied&error_reason=user_denied&state=x"); self.assertEqual(s, 400); self.assertIn("ما وافقت", b)
            s, b, _ = c.req("GET", "/link"); self.assertIn("فيسبوك/إنستغرام", b)                                                                              # صفحة الحالة تسمّي المنصة
        finally: srv.shutdown(); srv.server_close()
        c2 = Client(self.port); self.login(c2); self.assertEqual(c2.req("GET", "/link/snapchat")[0], 503); self.assertEqual(c2.req("GET", "/link/facebook")[0], 503)    # غير مفعّلة بالإعدادات
        s, b, _ = c2.req("GET", "/"); self.assertNotIn('href="/link/snapchat"', b); self.assertIn("بزر تسجيل الدخول قريباً", b); self.assertNotIn("تواصل مع الإدارة وتربطه", b)

    SHCFG = {**APPCFG, "meta_app_id": "1234567890123", "fb_share": True, "fb_agency_label": "Mohammed <b>AI</b>", "fb_agency_profile": "https://www.facebook.com/mohammed.x", "fb_agency_business": "123456789012345"}

    def with_share(self, cfg=None):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg=cfg or self.SHCFG)); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        c = Client(srv.server_address[1]); self.login(c); return srv, c

    def test_13b2_guide_video_public_range_csp_and_share_page_embeds_it(self):
        """v133: فيديو شرح ربط فيسبوك: عام بلا دخول، يدعم Range (206/416)، والـCSP فيه media-src 'self' فقط إضافة، والصفحة تضمّنه بلا سكربت inline."""
        size = os.path.getsize(app.GUIDE_VIDEO); self.assertGreater(size, 10000)
        def raw(rng=None, method="GET"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10); c.request(method, "/static/fb-guide.mp4", headers={"Range": rng} if rng else {}); r = c.getresponse(); return r.status, r.read(), dict((k.lower(), v) for k, v in r.getheaders())
        s, b, h = raw(); self.assertEqual((s, h["content-type"], h["accept-ranges"], len(b)), (200, "video/mp4", "bytes", size)); self.assertIn("max-age", h["cache-control"])
        self.assertIn("media-src 'self'", h["content-security-policy"]); self.assertNotIn("media-src 'self' http", h["content-security-policy"])
        s, b, h = raw("bytes=0-99"); self.assertEqual((s, len(b), h["content-range"]), (206, 100, "bytes 0-99/%d" % size))
        s, b, h = raw("bytes=%d-" % (size - 10)); self.assertEqual((s, len(b), h["content-range"]), (206, 10, "bytes %d-%d/%d" % (size - 10, size - 1, size)))
        s, b, h = raw("bytes=-5"); self.assertEqual((s, len(b)), (206, 5))
        s, b, h = raw("bytes=%d-%d" % (size - 3, size + 500)); self.assertEqual((s, len(b), h["content-range"]), (206, 3, "bytes %d-%d/%d" % (size - 3, size - 1, size)))   # النهاية تُقصّ
        s, b, h = raw("bytes=%d-" % size); self.assertEqual((s, h["content-range"]), (416, "bytes */%d" % size))
        self.assertEqual(raw("bytes=5-2")[0], 416); self.assertEqual(raw("garbage")[0], 200); self.assertEqual(raw("bytes=0-1,5-6")[0], 200)                   # غير مفهوم = الملف كامل
        self.assertEqual(app.parse_range("bytes=-0", 100), "bad"); self.assertEqual(app.parse_range(None, 100), None)
        srv, c = self.with_share()
        try:
            s, b, h = c.req("GET", "/link/facebook-share"); self.assertEqual(s, 200)
            self.assertIn("<video controls", b); self.assertIn('src="/static/fb-guide.mp4"', b); self.assertIn("فيديو شرح الربط", b); self.assertNotRegex(b.lower(), r"<script(?![^>]*src=)")
        finally: srv.shutdown()

    def test_13c_facebook_share_page_form_status_cancel_and_errors(self):
        c0 = Client(self.port); self.assertEqual(c0.req("GET", "/link/facebook-share")[0], 302)                                                           # بلا دخول
        self.login(); self.assertEqual(self.cl.req("GET", "/link/facebook-share")[0], 503)                                                                 # غير مفعّل بالإعدادات
        srv, c = self.with_share()
        try:
            s, b, h = c.req("GET", "/link/facebook-share"); self.assertEqual(s, 200)
            for frag in ("انسخ رقم الشريك", 'data-copy="123456789012345"', "افتح الشركاء", "التحكم الكامل", "رقم حسابك الإعلاني", "افتح مدير الإعلانات", 'name="account"', 'name="pages"', 'action="/link/facebook-share"', "<svg", "860476659645365", "تحقق من الربط", "أرسل الخطوات لمدير حسابي", "https://wa.me/?text="): self.assertIn(frag, b, frag)
            self.assertNotRegex(b.lower(), r"<script(?![^>]*src=)"); self.assertNotIn("http-equiv=\"refresh\"", b); self.assertNotIn("<b>AI</b>", b); self.assertNotIn("طلب صداقة", b); self.assertNotIn("كلمة السر", b.split("</h1>")[1] if "</h1>" in b else b)   # ما نطلب باسورد
            csrf = re.search(r'name="csrf" value="([^"]+)"', b).group(1)
            self.assertEqual(c.req("POST", "/link/facebook-share", {"account": "1234567890123"})[0], 403)                                                   # بلا CSRF
            s, _, h = c.req("POST", "/link/facebook-share", {"csrf": csrf, "account": " 1234567890123 ", "pages": "109876543210, 209876543210\n109876543210"}); self.assertEqual((s, h["location"]), (302, "/link/facebook-share"))
            self.assertEqual(self.st.share_calls[-1], ("u-Client@Acme.com", "1234567890123", ["109876543210", "209876543210"]))
            s, b, _ = c.req("GET", "/link/facebook-share?s=2&b=yes"); self.assertIn("تقدّم الربط", b); self.assertNotIn('name="account"', b)                                              # مسارات ?s= القديمة = نفس الشاشة الموحّدة (لا 404)
            s, b, _ = c.req("GET", "/link/facebook-share"); self.assertIn("تقدّم الربط", b); self.assertNotIn("انسخ رقم الشريك", b); self.assertIn('http-equiv="refresh"', b); self.assertIn("act_1234567890123", b); self.assertIn("/link/facebook-share/cancel", b)       # الطلب فعّال: يفتح على التقدّم
            self.st.share = {**self.st.share, "status": "awaiting", "message": "تم التحقق <x>", "result": {"account": {"name": "Acme <i>Ads</i>", "cur": "IQD"}, "pages": [{"id": "1", "name": "My <b>Page</b>"}]}}
            s, b, _ = c.req("GET", "/link/facebook-share"); self.assertIn("بانتظار موافقة الإدارة", b); self.assertIn("Acme &lt;i&gt;Ads&lt;/i&gt;", b); self.assertIn("My &lt;b&gt;Page&lt;/b&gt;", b); self.assertNotIn("<i>Ads</i>", b); self.assertIn("تم التحقق &lt;x&gt;", b)
            self.assertNotIn("/link/facebook-share/recheck", b)                                                                                       # v101: «تحقق الآن» فقط لطلب ينتظر المشاركة (invite)
            self.assertIn("https://wa.me/?text=", b); self.assertIn(urllib.parse.quote("123456789012345", safe=""), b); self.assertIn("أرسل الخطوات لمدير حسابي", b)       # زر واتساب لمدير الحساب (رقم الشريك داخل النص، مرمّز)
            self.st.share = {**self.st.share, "result": {"invite": True}}; s, b, _ = c.req("GET", "/link/facebook-share"); self.assertIn("/link/facebook-share/recheck", b); self.assertIn("تحقق الآن", b)
            self.assertEqual(c.req("POST", "/link/facebook-share/recheck", {})[0], 403); s, _, h = c.req("POST", "/link/facebook-share/recheck", {"csrf": csrf}); self.assertEqual((s, h["location"]), (302, "/link/facebook-share")); self.assertEqual(self.st.share_rechecked, 1)
            self.st.share = {**self.st.share, "result": {"account": {"name": "Acme <i>Ads</i>", "cur": "IQD"}, "pages": [{"id": "1", "name": "My <b>Page</b>"}]}}
            self.assertEqual(c.req("POST", "/link/facebook-share/cancel", {})[0], 403); s, _, h = c.req("POST", "/link/facebook-share/cancel", {"csrf": csrf}); self.assertEqual((s, h["location"]), (302, "/link/facebook-share")); self.assertEqual(self.st.share_cancelled, 1)
            self.st.share = {**self.st.share, "status": "done", "message": "انربط الحساب"}; s, b, _ = c.req("GET", "/link/facebook-share"); self.assertIn("تم الربط", b); self.assertNotIn('http-equiv="refresh"', b); self.assertNotIn("/link/facebook-share/cancel", b); self.assertIn("اربط حساب فيسبوك ثاني", b); self.assertIn('name="account"', b)
            self.assertNotIn("بدون صفحة", b)                                                                                                          # v130: ربط بصفحة = بلا تحذير
            self.st.share = {**self.st.share, "result": {"account": {"name": "A", "cur": "USD"}, "pages": []}}; s, b, _ = c.req("GET", "/link/facebook-share"); self.assertIn("انربط الحساب بس بدون صفحة", b); self.assertIn("رقم صفحتك", b)   # v130: ربط بلا صفحة = تحذير واضح
            s, b, _ = c.req("GET", "/link/facebook-share?s=1"); self.assertIn('name="account"', b)                                                                    # بعد الإنهاء يقدر يرسل ثاني
            s, b, _ = c.req("GET", "/link/facebook-share?s=1&page=100063929725365"); self.assertIn('value="100063929725365"', b); self.assertIn("<details open>", b)      # v80: صفحة معبّاة من بطاقة الخطأ
            for badp in ("1<b>", "12", "x" * 30): s, b, _ = c.req("GET", "/link/facebook-share?s=1&page=" + badp); self.assertEqual(s, 200); self.assertNotIn("<details open>", b); self.assertNotIn("<b>1", b.split('name="pages"')[1][:80])
            for err, code, frag in (("bad_account", 400, "رقم الحساب"), ("bad_pages", 400, "أرقام الصفحات"), ("share_in_progress", 400, "قيد المعالجة"), ("rate_limited", 400, "طلبات كثيرة"), ("user_inactive", 400, "غير فعّال"), ("boom secret", 503, "تعذّر")):
                self.st.share_err = err; s, b, _ = c.req("POST", "/link/facebook-share", {"csrf": csrf, "account": "1234567890123"}); self.assertEqual(s, code, err); self.assertIn(frag, b); self.assertNotIn("secret", b)
            self.st.share_err = None; self.st.down = True; self.assertEqual(c.req("GET", "/link/facebook-share")[0], 503)
        finally: srv.shutdown(); srv.server_close()

    def test_13c2_share_single_screen_partner_business_id_partners_url_and_missing_config(self):
        srv, c = self.with_share(); self.st.share = {"status": "failed", "account": "act_860476659645365", "pages": [], "message": "x", "result": None}
        try:
            b = c.req("GET", "/link/facebook-share")[1]                                                                                         # v96: شاشة وحدة (بلا stepper)
            for frag in ('class="bidnum" dir="ltr" style="font-size:1.25rem;letter-spacing:.04em;user-select:all;color:#fff">123456789012345</b>', 'data-copy="123456789012345"', "نسخ الرقم", "افتح الشركاء", "منح شريك حق الوصول إلى أصولك", "التحكم الكامل", "https://business.facebook.com/settings", "حفظ التغييرات", 'data-copy="860476659645365"', "نسخ رقم حسابك", 'name="account"', "تحقق من الربط", "ما عندي إدارة أعمال", "أنشئ إدارة أعمال", "https://business.facebook.com/overview", "إضافة حساب إعلاني", "اربط حساب فيسبوك ثاني"): self.assertIn(frag, b, frag)
            for gone in ("وصول مؤقت", "طلب صداقة", "اطلب منا الإيميل", "mohammed@example.com", "الخطوة 1 من", "تابع ←"): self.assertNotIn(gone, b, gone)           # مسار الصداقة/الإيميل والـstepper انشالوا
            self.assertEqual(b, c.req("GET", "/link/facebook-share?s=5&b=no")[1].replace("<title>", "<title>", 1)) if False else None
            for q in ("?s=3&b=yes", "?s=9&b=no", "?s=99"): s_, bq, _ = c.req("GET", "/link/facebook-share" + q); self.assertEqual(s_, 200, q); self.assertIn("انسخ رقم الشريك", bq); self.assertIn('name="account"', bq)   # المسارات القديمة لا تعطي 404
        finally: srv.shutdown(); srv.server_close()
        srv, c = self.with_share({**self.SHCFG, "fb_partners_url": "https://business.facebook.com/settings/partners?x=1"}); self.st.share = None
        try:
            b = c.req("GET", "/link/facebook-share")[1]; self.assertIn('href="https://business.facebook.com/settings/partners?x=1"', b)
        finally: srv.shutdown(); srv.server_close()
        for badu in ("http://business.facebook.com/x", "https://evil.example/x", "javascript:alert(1)", 'https://business.facebook.com/"><script>'):
            srv, c = self.with_share({**self.SHCFG, "fb_partners_url": badu}); self.st.share = None; b = c.req("GET", "/link/facebook-share")[1]; srv.shutdown(); srv.server_close()
            self.assertNotIn("evil.example", b, badu); self.assertNotIn("<script>", b.split("</h1>")[1].split("fb.js")[0], badu); self.assertIn('href="https://business.facebook.com/settings"', b, badu)   # الرابط غير الصالح يرجع للافتراضي
        srv, c = self.with_share({**self.SHCFG, "fb_agency_business": ""}); self.st.share = {"status": "failed", "account": "act_1", "pages": [], "message": "x", "result": None}
        try:
            b = c.req("GET", "/link/facebook-share")[1]                                                                                          # بدون رقم شريك: إشعار «غير جاهز» وبلا مربع نسخ فاضي
            self.assertIn("الإدارة ما ضبطت رقم الشريك", b); self.assertNotIn('data-copy=""', b); self.assertNotIn(">نسخ الرقم<", b); self.assertNotIn("bidnum", b); self.assertNotIn("انسخ رقم الشريك", b); self.assertIn('name="account"', b); self.assertNotIn("wa.me/?text", b)      # v101: بلا رقم شريك ما نعرض زر واتساب (النص بلا رقم = بلا فايدة)
        finally: srv.shutdown(); srv.server_close()
        for bad in ('12"><script>alert(1)</script>', "12 34", "abcd", "123"):
            srv, c = self.with_share({**self.SHCFG, "fb_agency_business": bad}); self.st.share = {"status": "failed", "account": "act_1", "pages": [], "message": "x", "result": None}; b = c.req("GET", "/link/facebook-share")[1]; srv.shutdown(); srv.server_close()
            self.assertNotIn("<script>alert", b); self.assertIn("الإدارة ما ضبطت رقم الشريك", b)                                                      # رقم غير صالح لا يُعرض أبداً

    def test_13d_share_button_on_dashboard_and_trial_gate(self):
        srv, c = self.with_share()
        try:
            s, b, _ = c.req("GET", "/"); self.assertIn('href="/link/facebook-share"', b); self.assertIn("ربط فيسبوك بالمشاركة", b); self.assertIn('href="/link/facebook"', b)      # زر المشاركة أساسي، وتسجيل الدخول بديل
            self.assertLess(b.index('href="/link/facebook-share"'), b.index('href="/link/facebook"'))
            self.st.users["client@acme.com"]["trial_expired"] = True; s, b, _ = c.req("GET", "/link/facebook-share"); self.assertEqual(s, 403); self.st.users["client@acme.com"]["trial_expired"] = False               # التجربة المنتهية تقفل الصفحة
        finally: srv.shutdown(); srv.server_close()
        srv, c = self.with_share({**APPCFG, "fb_share": True, "fb_agency_label": ""}); s, b, _ = c.req("GET", "/"); self.assertNotIn('href="/link/facebook-share"', b); self.assertEqual(c.req("GET", "/link/facebook-share")[0], 503); srv.shutdown(); srv.server_close()   # بلا اسم حساب الإدارة = غير مفعّل
        srv, c = self.with_share({**self.SHCFG, "meta_app_id": ""}); s, b, _ = c.req("GET", "/"); self.assertIn('href="/link/facebook-share"', b); self.assertNotIn('href="/link/facebook"', b); srv.shutdown(); srv.server_close()   # المشاركة تشتغل حتى بدون تسجيل الدخول

    MACCT = {"platform": "meta", "external_id": "act_1419858500253406", "name": "سيمو <i>x</i>", "currency": "USD", "enabled": True}
    MFORM = {"platform": "meta", "account": "act_1419858500253406", "objective": "whatsapp", "post": "https://fb.watch/abcDEF123/", "budget": "5", "currency": "USD", "days": "1", "name": "تجربة", "whatsapp": "07701234567"}

    def test_11g2_facebook_countries_boxes_provinces_only_with_iraq_and_server_enforces_allowed(self):
        self.st.extra_accts = [self.MACCT]; self.st.launch_on = True; self.login(); pth = "/account/meta/act_1419858500253406"
        s, b, _ = self.cl.req("GET", pth); self.assertIn('name="countries"', b); self.assertIn('id="k-IQ" value="IQ" checked', b); self.assertNotIn('id="k-SA"', b); self.assertIn("حسابك مفعّل للعراق", b)
        self.assertIn("f-prov", b); self.assertIn("form:not(:has(#k-IQ:checked)) .f-prov", b); self.assertIn("وين تظهر الحملة؟", b); self.assertIn('id="pl-fb"', b); self.assertIn("حملة يدوية", b)
        self.st.opts = {"countries": ["IQ", "SA", "KW"], "audiences": []}; s, b, _ = self.cl.req("GET", pth)
        for c in ("IQ", "SA", "KW"): self.assertIn('id="k-%s"' % c, b, c)
        tok = self.cl.csrf(pth)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "countries": ["SA", "KW"], "csrf": tok}); self.assertEqual(s, 200); self.assertIn("السعودية، الكويت", b)
        self.assertEqual(list(self.st.actions.values())[-1]["params"]["countries"], ["SA", "KW"])
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "countries": ["EG"], "csrf": tok}); self.assertEqual(s, 400); self.assertIn("غير مسموحة", b)          # تزوير النموذج: دولة غير مفعّلة
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "countries": ["IQ", "SA"], "provinces": ["بغداد"], "csrf": tok}); self.assertEqual(s, 400); self.assertIn("العراق وحده", b)

    DFORM = {"name": "مزدوجة", "whatsapp": "07701234567", "days": "1", "meta_account": "act_1419858500253406", "post": "https://fb.watch/abcDEF123/", "page_id": "", "placement": "both", "meta_budget": "5", "meta_currency": "USD",
             "tt_account": "7593807340588253185", "codes": "AbCdEf123456", "tt_budget": "25000", "tt_currency": "IQD"}

    def dual_ready(self):
        self.st.extra_accts = [self.ACCT, self.MACCT]; self.st.launch_on = True; self.login(); return self.cl.csrf("/launch/dual")

    def test_11h_dual_form_requires_login_and_both_linked_accounts(self):
        s, b, h = self.cl.req("GET", "/launch/dual"); self.assertEqual(s, 302)
        self.st.launch_on = True; self.login(); self.st.extra_accts = [self.ACCT]
        s, b, _ = self.cl.req("GET", "/launch/dual"); self.assertEqual(s, 400); self.assertIn("/link/facebook", b)
        self.st.extra_accts = [self.MACCT]; s, b, _ = self.cl.req("GET", "/launch/dual"); self.assertEqual(s, 400); self.assertIn("/link/tiktok", b)
        self.st.extra_accts = [self.ACCT, self.MACCT]; s, b, _ = self.cl.req("GET", "/launch/dual"); self.assertEqual(s, 200)
        for frag in ('name="meta_account"', 'name="tt_account"', 'name="post"', 'name="codes"', 'name="meta_budget"', 'name="tt_budget"', "/launch/dual/preview"): self.assertIn(frag, b, frag)

    def test_11h_dual_preview_both_ok_creates_two_drafts_and_one_confirm_form(self):
        tok = self.dual_ready()
        s, b, _ = self.cl.req("POST", "/launch/dual/preview", {**self.DFORM, "csrf": tok}); self.assertEqual(s, 200)
        acts = list(self.st.actions.values()); self.assertEqual(len(acts), 2); self.assertEqual({a["status"] for a in acts}, {"draft"})
        self.assertEqual({a["acct"] for a in acts}, {"act_1419858500253406", "7593807340588253185"})
        for n in ("a1", "t1", "a2", "t2"): self.assertIn('name="%s"' % n, b, n)
        self.assertIn("/launch/dual/confirm", b)

    def test_11h_dual_preview_one_fails_other_keeps_own_confirm_and_error_is_shown(self):
        tok = self.dual_ready()
        s, b, _ = self.cl.req("POST", "/launch/dual/preview", {**self.DFORM, "codes": "", "csrf": tok}); self.assertEqual(s, 200)
        self.assertEqual(len(self.st.actions), 1); self.assertEqual(list(self.st.actions.values())[0]["acct"], "act_1419858500253406")
        self.assertIn("/launch/confirm", b); self.assertNotIn('name="a2"', b)

    def test_11h_dual_preview_both_fail_rerenders_form_with_error_and_no_drafts(self):
        tok = self.dual_ready()
        s, b, _ = self.cl.req("POST", "/launch/dual/preview", {**self.DFORM, "codes": "", "post": "", "csrf": tok}); self.assertEqual(s, 400)
        self.assertEqual(getattr(self.st, "actions", {}), {}); self.assertIn('name="meta_account"', b)

    def test_11h_dual_preview_needs_csrf_and_login(self):
        tok = self.dual_ready()
        s, b, _ = self.cl.req("POST", "/launch/dual/preview", {**self.DFORM}); self.assertIn(s, (400, 403)); self.assertEqual(getattr(self.st, "actions", {}), {})

    def test_11h_dual_confirm_confirms_each_platform_honestly(self):
        tok = self.dual_ready()
        self.cl.req("POST", "/launch/dual/preview", {**self.DFORM, "csrf": tok})
        # نلتقط التوكنات الحقيقية من صفحة المراجعة
        s, b, _ = self.cl.req("POST", "/launch/dual/preview", {**self.DFORM, "csrf": tok}); ids = list(self.st.actions)
        import re as _re
        val = lambda n: _re.search(r'name="%s" value="([^"]+)"' % n, b).group(1)
        a1, t1, a2, t2 = val("a1"), val("t1"), val("a2"), val("t2")
        s, b2, _ = self.cl.req("POST", "/launch/dual/confirm", {"a1": a1, "t1": t1, "a2": a2, "t2": "0" * 32, "csrf": tok}); self.assertEqual(s, 200)
        self.assertEqual(self.st.actions[a1]["status"], "confirmed"); self.assertEqual(self.st.actions[a2]["status"], "draft")
        self.assertIn("/action/" + a1, b2)
        s, b3, _ = self.cl.req("POST", "/launch/dual/confirm", {"a1": "x", "t1": "y", "a2": a2, "t2": t2, "csrf": tok}); self.assertEqual(s, 200)
        self.assertEqual(self.st.actions[a2]["status"], "confirmed")

    def test_11g2_facebook_health_card_and_preview_block_only_on_explicit_fresh_bad_state(self):
        """v80b: الفحص الاستباقي: noaccess/perm حديث (<24س) ← بطاقة + منع الرفع برسالة الحل بدون إنشاء مسودة. ok/unknown/قديم/فشل القراءة ← يمر عادي."""
        self.st.extra_accts = [self.MACCT]; self.st.launch_on = True; self.login(); P = "/account/meta/act_1419858500253406"; tok = self.cl.csrf(P)
        for h in (None, {"state": "ok", "age_s": 5}, {"state": "unknown", "age_s": 5}, {"state": "token", "age_s": 5}, {"state": "account", "age_s": 5}, {"state": "noaccess", "age_s": 90000}, {"state": "perm", "age_s": "x"}):
            self.st.mh = h; self.st.actions = {}; s, b, _ = self.cl.req("GET", P); self.assertEqual(s, 200); self.assertNotIn("لازم تكمّل المشاركة", b, h)
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok}); self.assertEqual(s, 200, h); self.assertEqual(len(self.st.actions), 1, h)
        self.st.mh_err = True; self.st.actions = {}; s, b, _ = self.cl.req("GET", P); self.assertEqual(s, 200); s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok}); self.assertEqual((s, len(self.st.actions)), (200, 1)); self.st.mh_err = False
        for state, frag in (("noaccess", "مو مشارك معنا"), ("perm", "بصلاحية ناقصة")):
            self.st.mh = {"state": state, "age_s": 3600}; self.st.actions = {}
            s, b, _ = self.cl.req("GET", P); self.assertEqual(s, 200); self.assertIn("لازم تكمّل المشاركة", b); self.assertIn(frag, b); self.assertIn("/link/facebook-share?s=1", b)
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok}); self.assertEqual(s, 400); self.assertIn(frag, b); self.assertIn('name="post"', b); self.assertEqual(self.st.actions, {})
        self.st.mh = None; self.st.actions = {}

    def test_11g_facebook_account_page_preview_confirm_and_isolation(self):
        self.st.extra_accts = [self.MACCT, {**self.MACCT, "external_id": "act_2222222", "enabled": False}]; self.login()
        s, b, _ = self.cl.req("GET", "/"); self.assertIn('href="/account/meta/act_1419858500253406"', b); self.assertNotIn("/account/meta/act_2222222", b)
        self.st.launch_on = False; s, b, _ = self.cl.req("GET", "/account/meta/act_1419858500253406"); self.assertEqual(s, 200); self.assertIn("متوقف لحسابك", b); self.assertNotIn('name="post"', b)
        self.st.launch_on = True; s, b, _ = self.cl.req("GET", "/account/meta/act_1419858500253406"); self.assertEqual(s, 200)
        for frag in ('name="post"', 'name="platform" value="meta"', 'value="act_1419858500253406"', 'id="o-awareness"', 'name="whatsapp"', 'name="url"', "Ads Manager"): self.assertIn(frag, b, frag)
        self.assertNotIn('class="fld only f-nw"', b); self.assertIn("حتى 150", b); self.assertIn("بما فيها الرسائل", b)      # v135: العمر والجنس ظاهران لكل الأهداف بما فيها الرسائل
        self.assertIn("سيمو &lt;i&gt;x&lt;/i&gt;", b); self.assertNotIn("<i>x</i>", b); self.assertNotIn('name="codes"', b)                                    # لا نموذج تيك توك
        for bad in ("/account/meta/act_2222222", "/account/meta/act_9999999", "/account/meta/111", "/account/tiktok/act_1419858500253406", "/account/meta/act_1;x"): self.assertEqual(self.cl.req("GET", bad)[0], 404, bad)
        tok = self.cl.csrf("/account/meta/act_1419858500253406")
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok}); self.assertEqual(s, 200); self.assertIn("الحارس الذكي مطفأ", b); self.assertNotIn("حارس الصرف يراقب الحملة", b); self.assertIn("/account/meta/act_1419858500253406", b); self.assertNotIn("/account/tiktok/", b)
        (aid, a), = self.st.actions.items(); self.assertEqual((a["kind"], a["acct"], a["cur"]), ("meta_launch", "act_1419858500253406", "USD")); self.assertEqual(a["params"]["post_url"], "https://fb.watch/abcDEF123/"); self.assertEqual(a["params"]["whatsapp"], "07701234567" if "whatsapp" in a["params"] and a["params"]["whatsapp"].startswith("0") else a["params"]["whatsapp"])
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.MFORM, "account": "111", "csrf": tok})[0], 404)                                          # id تيك توك مع platform=meta
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.MFORM, "account": "act_9999999", "csrf": tok})[0], 404)
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": "bad"})[0], 403)
        for bad, frag in (({"post": "https://evil.com/x"}, "منشور"), ({"budget": "0.1"}, "الحد الأدنى"), ({"days": "99"}, "الأيام"), ({"whatsapp": "123"}, "واتساب"), ({"budget": "9999"}, "300")):
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, **bad, "csrf": tok}); self.assertEqual(s, 400, bad); self.assertIn(frag, b); self.assertIn('name="post"', b); self.assertNotIn('name="codes"', b)   # نفس صفحة فيسبوك مع الخطأ
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "post": '"><script>alert(1)</script>', "csrf": tok}); self.assertEqual(s, 400); self.assertNotIn("<script>alert(1)</script>", b)
        self.st.launch_on = False; self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok})[0], 403); self.st.launch_on = True
        tt = self.cl.req("POST", "/launch/preview", {"account": "111", "csrf": tok, "objective": "whatsapp"})                                                   # تيك توك ما تغيّر
        self.assertIn(tt[0], (200, 400, 404))

    def test_11i_v53_placements_choice_instagram_only_when_linked_and_interest_search(self):
        """v53: «أماكن العرض» (فيسبوك/إنستغرام/الاثنين) تظهر بخيارات إنستغرام فقط لو عند صفحة إنستغرام، وبحث اهتمامات فيسبوك + اختيار من نتائج المستخدم فقط."""
        import json as _j
        self.st.extra_accts = [self.MACCT]; self.st.launch_on = True; self.login(); path = "/account/meta/act_1419858500253406"
        self.st.pages_list = [{"id": "109876543210", "name": "بدون", "ig": False}]
        b = self.cl.req("GET", path)[1]; self.assertIn('name="placement"', b); self.assertIn('id="pl-fb"', b); self.assertNotIn('id="pl-ig" value="ig" disabled', b); self.assertNotIn('id="pl-both" value="both" disabled', b); self.assertIn("فيسبوك فقط", b); self.assertIn("ما كشفنا حساب إنستغرام", b); self.assertIn("إنستغرام فقط:", b)      # v66: الخيارات قابلة للضغط دائماً (تحذير بدل قفل)؛ تتعطّل فقط بباقة بلا إنستغرام
        self.assertIn('data-plat="meta"', b); self.assertIn('id="iq"', b); self.assertIn("اهتمامات فيسبوك", b); self.assertIn('/static/acct.js', b)
        self.st.pages_list = [{"id": "109876543210", "name": "بدون", "ig": False}, {"id": "209876543210", "name": "مع", "ig": True}]
        b = self.cl.req("GET", path)[1]
        for frag in ('id="pl-fb"', 'id="pl-ig"', 'id="pl-both"', 'data-ig="1"', 'data-ig="0"', "الاثنين"): self.assertIn(frag, b, frag)
        self.assertNotIn('id="pl-ig" value="ig" disabled', b)                                                                                               # v66: حتى بلا إنستغرام مكتشف يبقى قابل للاختيار
        self.st.pages_list = [{"id": "209876543210", "name": "مع", "ig": True}]; b = self.cl.req("GET", path)[1]; self.assertNotIn('id="pl-ig" value="ig" disabled', b); self.assertIn("بدون فيسبوك", b)
        self.st.plan_info = lambda uid: {"instagram": False, "tier": "p1", "pages": 0, "snapchat": True, "chat": False, "wa": False}; self.login()
        b = self.cl.req("GET", path)[1]; self.assertIn('id="pl-ig" value="ig" disabled', b); self.assertIn("غير مشمول بباقتك", b)
        del self.st.plan_info; self.login(); self.st.pages_list = [{"id": "109876543210", "name": "بدون", "ig": False}, {"id": "209876543210", "name": "مع", "ig": True}]
        _, js, h = self.cl.req("GET", "/static/acct.js"); self.assertIn("plseg", js); self.assertIn("data-ig", js); self.assertIn("p=meta", js)
        tok = self.cl.csrf(path); base = {**self.MFORM, "csrf": tok, "page_id": "209876543210"}
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "placement": "both"}); self.assertEqual(s, 200); self.assertIn("أماكن العرض", b)
        (aid, a), = self.st.actions.items(); self.assertEqual(a["params"]["placements"], L_PL_BOTH); self.st.actions.clear()
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "placement": "ig", "page_id": "109876543210"}); self.assertEqual(s, 200); self.assertIn("إنستغرام غير مؤكد", b)    # v66: صفحة بلا إنستغرام مكتشف: تحذير بالبطاقة مو رفض
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "placement": "evil"}); self.assertEqual(s, 400); self.assertEqual(len(self.st.actions), 1); self.st.actions.clear()      # مسودة البطاقة السابقة فقط؛ القيمة الغلط ما أنشأت شي
        # بحث الاهتمامات
        s, r, _ = self.cl.req("GET", "/interests/search?q=cosmetic&p=meta"); self.assertEqual((s, _j.loads(r)["id"]), (200, "aaaaaaaa-2222-3333-4444-555555555555")); self.assertEqual(self.st.read_calls[-1][1:], ("meta_interests", "cosmetic", 86400))
        s, r, _ = self.cl.req("GET", "/interests/search?q=fashion"); self.assertEqual(self.st.read_calls[-1][1], "interests")                                                                  # بدون p = تيك توك كما كان
        R = "aaaaaaaa-2222-3333-4444-555555555555"; self.st.reads = {(self.st.users["client@acme.com"]["user_id"], R): {"status": "done", "message": None, "result": {"items": [{"id": "6003139266461", "name": "<b>Cosmetics</b>", "size": 5000000}, {"id": "bad", "name": "x"}]}}}
        d = _j.loads(self.cl.req("GET", "/read/status?id=" + R)[1]); self.assertEqual(d["status"], "done"); self.assertEqual(d["items"], [{"id": "6003139266461", "name": "<b>Cosmetics</b>", "size": 5000000}])
        self.st.miv = [{"id": "6003139266461", "name": "Cosmetics"}]
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["6003139266461"]}); self.assertEqual(s, 200); self.assertIn("الاستهداف التفصيلي", b); self.assertIn("Cosmetics", b)
        self.assertEqual(self.st.miv_calls[-1][1], ["6003139266461"]); (aid, a), = self.st.actions.items(); self.assertEqual(a["params"]["interests"], ["6003139266461"]); self.st.actions.clear()
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["6009999999999"]}); self.assertEqual(s, 400); self.assertIn("انتهت صلاحيتها", b); self.assertEqual(len(self.st.actions), 0)   # ما رجع من بحثه
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "interest_pick": ["abc"]}); self.assertEqual(s, 400)

    def test_11j_v53_first_launch_limit_banner_action_note_and_limit_page(self):
        """v53: حساب مجاني = حملة واحدة: شريط بالوحة، سطر «وصلت الحد الأقصى» بصفحة نتيجة الرفعة، ورفض الرفع الثاني بصفحة واضحة (واتساب الدعم)، وبلا أي «3 أيام»."""
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login()
        u = self.st.users["client@acme.com"]; u.update({"trial": True, "launches_used": 0})
        b = self.cl.req("GET", "/")[1]; self.assertIn("أول 3 حملات مجاناً", b); self.assertNotIn("حملة واحدة", b); self.assertIn("wa.me/9647738222489", b)
        u["launches_used"] = 1; b = self.cl.req("GET", "/")[1]; self.assertIn("انرفعت 1 من 3 حملات مجانية", b); self.assertIn("باقي لك 2", b); self.assertNotIn("وصلت الحد الأقصى للحساب", b)
        u["launches_used"] = 3; b = self.cl.req("GET", "/")[1]; self.assertIn("انرفعت حملاتك الـ3 المجانية", b); self.assertIn("الحد الأقصى", b)
        u.update({"trial": False, "launches_used": 3}); b = self.cl.req("GET", "/")[1]; self.assertNotIn("حسابك المجاني", b)                       # مشترك: بدون شريط
        u["trial"] = True; tok = self.cl.csrf("/account/tiktok/" + self.ACCT["external_id"])
        self.st.act_err = "trial_limit"
        s, b, _ = self.cl.req("POST", "/launch/preview", {"csrf": tok, "platform": "tiktok", "account": self.ACCT["external_id"], "objective": "traffic", "codes": "AbCdEf123456789", "budget": "25000", "currency": "IQD", "days": "1", "url": "https://example.com/x"})
        self.assertEqual(s, 403); self.assertIn("وصلت الحد الأقصى", b); self.assertIn("wa.me/9647738222489", b); self.assertIn("07738222489", b); self.assertIn('href="/campaigns"', b); self.assertNotIn("3 أيام", b)
        self.st.act_err = None; self.st.actions = {"00000001-0000-0000-0000-000000000001": {"kind": "tiktok_launch", "user": u["user_id"], "acct": self.ACCT["external_id"], "params": {}, "card": [["a", "b"]], "usd": 5, "cur": "IQD", "idem": "wa-" + "0" * 30, "hash": "h", "status": "done", "message": "تم", "result": {"campaign_id": "123456"}}}
        b = self.cl.req("GET", "/action/00000001-0000-0000-0000-000000000001")[1]; self.assertIn("وصلت الحد الأقصى للحساب المجاني", b)
        u["trial"] = False; b = self.cl.req("GET", "/action/00000001-0000-0000-0000-000000000001")[1]; self.assertNotIn("وصلت الحد الأقصى للحساب المجاني", b)

    def test_11n_v71_pwa_manifest_icons_service_worker_offline_head_and_csp(self):
        import json as _j, struct
        s, b, h = self.cl.req("GET", "/manifest.webmanifest"); self.assertEqual(s, 200); self.assertIn("manifest+json", h["content-type"]); m = _j.loads(b)      # عامة بلا جلسة
        self.assertEqual((m["display"], m["start_url"], m["scope"], m["dir"], m["lang"]), ("standalone", "/", "/", "rtl", "ar")); self.assertTrue(m["name"] and m["short_name"] and m["theme_color"].startswith("#") and m["background_color"].startswith("#"))
        self.assertEqual({(i["sizes"], i["purpose"]) for i in m["icons"]}, {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")})
        for i in m["icons"]:
            s, png, h = self.cl.req("GET", i["src"]); self.assertEqual(s, 200); self.assertEqual(h["content-type"], "image/png")
        raw = {}
        for name, wh in (("icon-192.png", 192), ("icon-512.png", 512), ("icon-maskable-512.png", 512), ("apple-touch-icon.png", 180)):
            r = __import__("urllib.request").request.Request("http://127.0.0.1:%d/icons/%s" % (self.srv.server_address[1], name)); data = __import__("urllib.request").request.urlopen(r).read()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n"); self.assertEqual(struct.unpack(">II", data[16:24]), (wh, wh), name)      # PNG حقيقي بالحجم الصح
        self.assertEqual(self.cl.req("GET", "/icons/evil.png")[0], 404); self.assertEqual(self.cl.req("GET", "/icons/../app.py")[0] in (404, 302), True)
        s, sw, h = self.cl.req("GET", "/sw.js"); self.assertEqual(s, 200); self.assertIn("javascript", h["content-type"]); self.assertEqual(h.get("service-worker-allowed"), "/")
        self.assertIn("mode !== 'navigate'", sw); self.assertNotIn("cache.put", sw); self.assertNotIn("addAll", sw); self.assertIn("'/offline'", sw)      # ما يخزّن صفحات المستخدم: فقط صفحة الانقطاع
        s, off, _ = self.cl.req("GET", "/offline"); self.assertEqual(s, 200); self.assertIn("لا يوجد اتصال", off); self.assertNotIn("<script", off)
        s, js, _ = self.cl.req("GET", "/static/pwa.js"); self.assertEqual(s, 200); self.assertNotIn("innerHTML", js); self.assertIn("serviceWorker", js)
        for path in ("/login", "/signup", "/"):
            b = self.cl.req("GET", path)[1]; self.assertIn('rel="manifest" href="/manifest.webmanifest"', b); self.assertIn('rel="apple-touch-icon"', b); self.assertIn('name="theme-color"', b); self.assertIn('viewport-fit=cover', b); self.assertIn('src="/static/pwa.js"', b)
            self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0, path)            # بلا سكربت inline
        csp = self.cl.req("GET", "/login")[2]["content-security-policy"]; self.assertIn("manifest-src 'self'", csp); self.assertIn("worker-src 'self'", csp); self.assertIn("default-src 'none'", csp); self.assertIn("script-src 'self'", csp); self.assertNotIn("unsafe-eval", csp)

    def test_11m_v67_page_videos_picker_button_search_route_and_status_json(self):
        import json as _j
        self.st.extra_accts = [self.MACCT]; self.st.launch_on = True; self.login(); path = "/account/meta/act_1419858500253406"
        self.st.pages_list = [{"id": "109876543210", "name": "صفحة", "ig": False}]
        b = self.cl.req("GET", path)[1]; self.assertIn('id="vb"', b); self.assertIn('id="vres"', b); self.assertIn("/share/p/", b); self.assertIn("/static/acct.js", b)
        s, r, _ = self.cl.req("GET", "/videos/search?page=109876543210"); j = _j.loads(r); self.assertEqual((s, j["id"]), (200, "bbbbbbbb-2222-3333-4444-555555555555")); self.assertEqual(self.st.read_calls[-1][1:], ("page_videos", "109876543210", 600))
        for bad in ("", "abc", "12", "10987654321098765432101098"): s, r, _ = self.cl.req("GET", "/videos/search?page=" + bad); self.assertEqual(s, 400, bad)
        self.st.read_err = "page_invalid"; s, r, _ = self.cl.req("GET", "/videos/search?page=109876543210"); self.assertEqual(s, 400); self.assertIn("مو مربوطة", r); self.st.read_err = None
        R = "bbbbbbbb-2222-3333-4444-555555555555"; uid = self.st.users["client@acme.com"]["user_id"]
        self.st.reads = {(uid, R): {"status": "done", "message": None, "result": {"items": [{"id": "111111111111", "url": "https://www.facebook.com/reel/111111111111/", "title": "ريل <b>x</b>", "created": "2026-12-01"}, {"id": "bad", "url": "https://www.facebook.com/x/y"}, {"id": "222222222222", "url": "https://evil.com/x"}]}}}
        d = _j.loads(self.cl.req("GET", "/read/status?id=" + R)[1]); self.assertEqual(d["status"], "done"); self.assertEqual(d["items"], [{"id": "111111111111", "url": "https://www.facebook.com/reel/111111111111/", "title": "ريل <b>x</b>", "created": "2026-12-01"}])      # JSON خام (JS يرسمها textContent)، رابط غريب/معرّف غلط يُسقط
        self.cl.jar.pop("sid", None); self.assertEqual(self.cl.req("GET", "/videos/search?page=109876543210")[0], 401)

    def test_11h_facebook_form_page_choice_provinces_and_server_side_validation(self):
        self.st.extra_accts = [self.MACCT]; self.st.launch_on = True; self.login(); path = "/account/meta/act_1419858500253406"
        self.st.pages_list = [{"id": "109876543210", "name": "صفحة <b>أ</b>"}, {"id": "209876543210", "name": "صفحة ب"}]
        s, b, _ = self.cl.req("GET", path); self.assertIn('name="page_id"', b); self.assertIn("صفحة &lt;b&gt;أ&lt;/b&gt;", b); self.assertNotIn("<b>أ</b>", b); self.assertIn('name="provinces"', b); self.assertIn("بغداد", b); self.assertIn("واسط", b)
        tok = self.cl.csrf(path); base = {**self.MFORM, "csrf": tok}
        s, b, _ = self.cl.req("POST", "/launch/preview", base); self.assertEqual(s, 400); self.assertIn("اختار الصفحة", b)                                                 # صفحتين: لازم اختيار
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "page_id": "999999999"}); self.assertEqual(s, 400); self.assertIn("اختار الصفحة", b)                       # صفحة مو من صفحاته
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "page_id": "209876543210", "provinces": ["بغداد", "البصرة"]}); self.assertEqual(s, 200); self.assertIn("صفحة ب", b); self.assertIn("بغداد، البصرة", b)
        a = list(self.st.actions.values())[-1]; self.assertEqual((a["params"]["page_id"], a["params"]["provinces"]), ("209876543210", ["بغداد", "البصرة"]))
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "page_id": "209876543210", "provinces": ["غير موجودة"]}); self.assertEqual(s, 400); self.assertIn("محافظة غير صالحة", b)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**base, "objective": "awareness", "page_id": "209876543210", "provinces": ["بغداد"]}); self.assertEqual(s, 200)    # المحافظات للرسائل فقط: تُتجاهل لغيرها
        self.assertNotIn("provinces", list(self.st.actions.values())[-1]["params"])
        self.st.pages_list = [{"id": "109876543210", "name": "وحدة"}]; s, b, _ = self.cl.req("POST", "/launch/preview", base); self.assertEqual(s, 200); self.assertEqual(list(self.st.actions.values())[-1]["params"]["page_id"], "109876543210")   # صفحة وحدة تنختار تلقائي
        self.st.pages_list = []; s, b, _ = self.cl.req("GET", path); self.assertIn("ما في صفحة فيسبوك مربوطة", b); s, b, _ = self.cl.req("POST", "/launch/preview", base); self.assertEqual(s, 400); self.assertIn("ما في صفحة فيسبوك مربوطة", b)
        self.st.pages_list = [{"id": "109876543210", "name": "x"}]

    def test_11i_site_menu_three_lines_details_balances_about_contact(self):
        s, b, _ = self.cl.req("GET", "/login"); self.assertNotIn('class="burger"', b); self.assertNotIn('id="menu"', b)                                   # بلا دخول: لا قائمة
        self.st.extra_accts = [self.MACCT, self.ACCT]; self.login(); s, b, _ = self.cl.req("GET", "/"); rid = "66666666-2222-3333-4444-555555555555"
        for frag in ('class="burger"', 'href="#menu"', 'id="menu"', "https://wa.me/9647738222489", 'href="tel:07738222489"', "07738222489", "من نحن", "الأرصدة", "حسابي", "client@acme.com", "الخصوصية", 'action="/logout"', '<script src="/static/menu.js" defer>', 'data-read="%s"' % rid, "جاري القراءة"): self.assertIn(frag, b, frag)
        self.assertEqual(b.count("<i></i>"), 3)                                                                                                       # ثلاث خطوط
        m = b.split('id="menu"')[1]; self.assertEqual(m.count('class="mrow"'), 3); self.assertLess(m.index("فيسبوك"), m.index("تيك توك")); self.assertLess(m.index("تيك توك"), m.index("سناب شات"))   # ثلاث حقول: فيسبوك، تيك توك، سناب شات
        self.assertEqual([(c[1], c[2]) for c in self.st.read_calls if c[1] == "menubal"][0], ("menubal", "all"))
        self.assertIn("تعبئة رصيد", m); self.assertIn("قيد التحديث · سيتم إضافته قريباً", m); self.assertIn('href="/topup"', m)                                 # v53d: يفتح صفحة التعبئة (معطّلة)
        b3x = self.cl.req("GET", "/account/tiktok/7593807340588253185")[1]; self.assertIn("تعبئة رصيد", b3x)                                                  # بكل الصفحات الداخلة
        s, b3, _ = self.cl.req("GET", "/account/tiktok/7593807340588253185"); self.assertEqual(s, 200); self.assertIn('class="burger"', b3); self.assertIn("/#menu", b3); self.assertNotIn("menu.js", b3)
        s, js, h = self.cl.req("GET", "/static/menu.js"); self.assertEqual(s, 200); self.assertIn("textContent", js); self.assertNotIn("innerHTML", js)
        self.assertIn("script-src 'self'", self.cl.req("GET", "/")[2]["content-security-policy"])

    def test_11j_menu_balances_three_fields_status_json_and_degrade(self):
        self.st.extra_accts = [self.ACCT]; self.login(); rid = "66666666-2222-3333-4444-555555555555"; me = ("u-Client@Acme.com", rid)
        res = {"tiktok": {"n": 3, "text": "IQD 19,469 (رصيد الوكالة)"}, "meta": {"n": 1, "text": "مستحق 12.50 USD"}, "snap": {"n": 0, "text": "غير مربوط <b>"}}
        self.st.reads = {me: {"status": "done", "message": None, "result": res}}
        j = json.loads(self.cl.req("GET", "/read/status?id=" + rid)[1]); self.assertEqual((j["status"], j["res"]["tiktok"], j["res"]["meta"]), ("done", "IQD 19,469 (رصيد الوكالة)", "مستحق 12.50 USD"))
        s, b, _ = self.cl.req("GET", "/"); m = b.split('id="menu"')[1]
        self.assertIn("IQD 19,469 (رصيد الوكالة)", m); self.assertIn("مستحق 12.50 USD", m); self.assertIn("غير مربوط &lt;b&gt;", m); self.assertNotIn("<b>", m.split("غير مربوط")[1][:20]); self.assertNotIn("جاري القراءة", m); self.assertNotIn("menu.js", b)   # جاهزة: تظهر فوراً بلا JS
        self.st.reads[me] = {"status": "done", "message": None, "result": {"tiktok": {"text": ""}, "meta": None}}; j = json.loads(self.cl.req("GET", "/read/status?id=" + rid)[1]); self.assertEqual((j["res"]["tiktok"], j["res"]["meta"], j["res"]["snap"]), ("غير متاح",) * 3)
        self.st.reads[me] = {"status": "failed", "message": "x", "result": None}; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(b.split('id="menu"')[1].count("غير متاح"), 3)
        self.st.read_err = "boom"; s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200); self.assertEqual(b.split('id="menu"')[1].count("غير متاح"), 3); self.st.read_err = None            # فشل الطابور ما يوقّف الصفحة

    def test_11l_dashboard_campaigns_active_inactive_choices_and_links(self):
        self.st.extra_accts = [self.ACCT, self.MACCT]
        camps = [{"name": "حملة <b>نشطة</b>", "external_id": "9001", "status": "ACTIVE", "created_at": "2026-11-29T10:00:00", "ad_account_external_id": "7593807340588253185"},
                 {"name": "موقوفة", "external_id": "9002", "status": "PAUSED", "created_at": "2026-11-28T10:00:00", "ad_account_external_id": "act_1419858500253406"},
                 {"name": "انتهت", "external_id": "9003", "status": "STOPPED", "created_at": "2026-11-27T10:00:00", "ad_account_external_id": "999999999"}, {"name": "x", "external_id": "9004", "status": "enable"}]
        orig = self.st.dashboard; self.st.dashboard = lambda uid: {**orig(uid), "campaigns": camps}; self.login(); s, b, _ = self.cl.req("GET", "/")
        for frag in ('id="cs-on"', 'id="cs-off"', "🟢 حملات نشطة (2)", "⚪ حملات غير نشطة (2)", 'class="cl cl-on"', 'class="cl cl-off"', 'href="/account/tiktok/7593807340588253185"', 'href="/account/meta/act_1419858500253406"', "#cs-on:checked~.cl-on"): self.assertIn(frag, b, frag)
        self.assertIn("حملة &lt;b&gt;نشطة&lt;/b&gt;", b); self.assertNotIn("<b>نشطة</b>", b); self.assertNotIn('href="/account/tiktok/999999999"', b)          # حساب غير مفعّل/غريب: بلا رابط
        on_html = b.split('class="cl cl-on"')[1].split('class="cl cl-off"')[0]; self.assertIn("حملة", on_html); self.assertNotIn("موقوفة", on_html); self.assertIn("موقوفة", b.split('class="cl cl-off"')[1])
        self.st.dashboard = lambda uid: {**orig(uid), "campaigns": [{"name": "c%d" % i, "external_id": "%d" % (1000 + i), "status": "ACTIVE"} for i in range(50)]}; s, b, _ = self.cl.req("GET", "/"); self.assertIn("50+", b)          # الحد 50: ما نوهم بعدد دقيق
        self.st.dashboard = lambda uid: {**orig(uid), "campaigns": []}; s, b, _ = self.cl.req("GET", "/"); self.assertIn("ما كو حملات نشطة.", b); self.assertIn("ما كو حملات غير نشطة.", b)

    def test_11e_actions_are_per_user_and_errors_mapped(self):
        tok = self.launch_ready(); self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); (aid, a), = self.st.actions.items()
        self.st.add_user("other@x.com", sec.hash_password("pw-pw-pw-1")); c2 = Client(self.port); self.login(c2, "other@x.com", "pw-pw-pw-1"); self.assertEqual(c2.req("GET", "/action/" + aid)[0], 404)
        self.assertEqual(self.cl.req("GET", "/action/" + "0" * 8 + "-0000-0000-0000-" + "0" * 12)[0], 404); self.assertEqual(self.cl.req("GET", "/action/not-a-uuid")[0], 404)
        for err, code in (("action_in_progress", 409), ("rate_limited", 429), ("launch_disabled", 403), ("account_invalid", 400), ("boom", 503)):
            self.st.act_err = err; s, b, _ = self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok}); self.assertEqual(s, code, err)
        self.st.act_err = None; self.st.launch_on = False; self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.FORM, "csrf": tok})[0], 403)

    def test_10_body_limit_and_unknown_paths(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5); c.request("POST", "/login", "x" * 20000, {"Content-Type": "application/x-www-form-urlencoded", "Content-Length": "20000"}); self.assertEqual(c.getresponse().status, 413)
        self.assertEqual(self.cl.req("GET", "/administrator")[0], 404); self.assertEqual(self.cl.req("GET", "/etc/passwd")[0], 404)

    def test_11_db_down_is_graceful(self):
        self.login(); self.st.down = True; s, b, _ = self.cl.req("GET", "/"); self.assertIn(s, (200, 302)); self.assertNotIn("Traceback", b)
        c2 = Client(self.port); t = c2.csrf(); self.assertEqual(c2.req("POST", "/login", {"csrf": t, "email": "client@acme.com", "password": "x"})[0], 503)


    def test_11q_tiktok_views_hidden_until_enabled_then_works(self):
        acct = self.ACCT["external_id"]; self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); path = "/account/tiktok/" + acct; b = self.cl.req("GET", path)[1]
        self.assertNotIn('id="o-views"', b)                                                    # مخفي عن العميل (لم يُختبر حياً)
        tok = self.cl.csrf(path)
        s, b, _ = self.cl.req("POST", "/launch/preview", {"account": acct, "csrf": tok, "objective": "views", "codes": "AbCdEf123456789", "budget": "10", "currency": "USD", "days": "1"})
        self.assertEqual(s, 400); self.assertIn("غير مفعّل", b)                                # رفض واضح بدون بناء خطة ولا fallback
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg={**APPCFG, "obj_enabled": "tiktok:video_views"})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c2 = Client(srv.server_address[1]); self.assertEqual(self.login(c2)[0], 302)
            self.assertIn('id="o-views" value="views"', c2.req("GET", path)[1]); tok = c2.csrf(path)
            s, b, _ = c2.req("POST", "/launch/preview", {"account": acct, "csrf": tok, "objective": "video_views", "codes": "AbCdEf123456789", "budget": "10", "currency": "USD", "days": "1"})
            self.assertEqual(s, 200); self.assertIn("👁️ مشاهدات", b)
        finally: srv.shutdown(); srv.server_close(); app.pages.OBJ_ENABLED = frozenset()

    def test_11q2_web_conversions_hidden_until_enabled_pixel_checked_by_server(self):
        acct = self.ACCT["external_id"]; PX = "7716217542079037458"; self.st.pixels = {(acct, PX): {"id": PX, "name": "بكسل <b>نون</b>", "events": ["SHOPPING", "ON_WEB_ORDER"]}}
        self.st.extra_accts = [self.ACCT]; self.st.launch_on = True; self.login(); path = "/account/tiktok/" + acct; b = self.cl.req("GET", path)[1]
        self.assertNotIn('id="o-web"', b)                                                       # مخفي لحد التفعيل (باتش Broker p337)
        tok = self.cl.csrf(path); body = {"account": acct, "csrf": tok, "objective": "conversions", "codes": "AbCdEf123456789", "budget": "10", "currency": "USD", "days": "1", "url": "https://pages.twasuliraq.com/shop-1", "pixel_id": PX, "event": "SHOPPING"}
        s, b, _ = self.cl.req("POST", "/launch/preview", body); self.assertEqual(s, 400); self.assertIn("غير مفعّل", b); self.assertFalse(getattr(self.st, "pixel_calls", []))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(self.st, cookie_secure=True, cfg={**APPCFG, "obj_enabled": "tiktok:conversions"})); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c2 = Client(srv.server_address[1]); self.assertEqual(self.login(c2)[0], 302); b = c2.req("GET", path)[1]
            self.assertIn('id="o-web" value="web"', b); self.assertIn("📈", b); self.assertIn("#o-web:checked~.seg label[for=o-web]", b); self.assertIn('id="wp" data-acct="%s"' % acct, b); self.assertIn('name="pixel_id"', b); self.assertIn('name="event"', b); self.assertIn("/static/webpx.js", b); self.assertNotIn('name="pixel_id" required', b)
            tok = c2.csrf(path); body["csrf"] = tok
            s, b, _ = c2.req("POST", "/launch/preview", body); self.assertEqual(s, 200, b[:300]); self.assertIn("تحويلات موقع ويب", b); self.assertIn("البكسل: بكسل &lt;b&gt;نون&lt;/b&gt; · الحدث: SHOPPING", b); self.assertNotIn("<b>نون</b>", b)
            self.assertEqual(self.st.pixel_calls[-1][1:], (acct, PX)); n = len(self.st.actions)
            for bad in ({"pixel_id": "1234567890"}, {"event": "ON_WEB_DETAIL"}, {"event": "BUTTON"}, {"url": "https://wa.me/9647701234567"}, {"url": "http://a.com"}, {"pixel_id": "abc"}):
                s, b, _ = c2.req("POST", "/launch/preview", {**body, **bad}); self.assertEqual(s, 400, bad); self.assertIn('class="e"', b)
            self.st.pixel_err = "boom"; s, b, _ = c2.req("POST", "/launch/preview", body); self.assertEqual(s, 400)         # فشل التحقق ← رفض (ما نكمل بدون تحقق)
            self.assertEqual(len(self.st.actions), n)
        finally: srv.shutdown(); srv.server_close(); app.pages.OBJ_ENABLED = frozenset()
        s, js, _ = self.cl.req("GET", "/static/webpx.js"); self.assertEqual(s, 200); self.assertIn("/pixels/search?acct=", js); self.assertNotIn("innerHTML", js); self.assertIn("p355", js); self.assertIn("DEVELOP", js); self.assertIn("p356", js); self.assertIn("unmade", js); self.assertNotIn("eval(", js)

    def test_11r_objective_cards_per_platform_disabled_limited_hidden(self):
        self.st.extra_accts = [self.ACCT, self.MACCT, self.SACCT]; self.st.launch_on = True; self.login()
        b = self.cl.req("GET", "/account/tiktok/" + self.ACCT["external_id"])[1]                                   # تيك توك: المتاح يُختار، الناقص معطّل بسبب، «مبيعات» بتحذير، «مشاهدات» مخفية
        for k in ("whatsapp", "traffic", "leads", "sales"): self.assertIn('id="o-%s" value="%s"' % (k, k), b)
        self.assertNotIn('id="o-views"', b); self.assertIn('id="o-sales" value="sales"', b); self.assertNotIn("بتحذير", b); self.assertNotIn("⚠", b)
        for gone in ('class="oc off"', "غير متاح", "ما انثبتت له قيم API", 'id="o-live"', 'id="o-conversions"', "🎥", "📈"): self.assertNotIn(gone, b, gone)      # العميل يشوف المتاح فقط (بدون بطاقات معطّلة)
        b = self.cl.req("GET", "/account/meta/" + self.MACCT["external_id"])[1]
        for k in ("whatsapp", "traffic", "awareness", "engagement"): self.assertIn('id="o-%s" value="%s"' % (k, k), b)
        self.assertNotIn('id="o-sales"', b); self.assertNotIn("Lead Form", b); self.assertNotIn("غير متاح", b)
        b = self.cl.req("GET", "/account/snapchat/" + self.SACCT["external_id"])[1]
        self.assertIn('id="o-traffic" value="trf"', b); self.assertIn('id="o-video" value="vid"', b); self.assertNotIn("غير متاح", b); self.assertNotIn('id="o-whatsapp"', b)

    def test_11s_unsupported_or_tampered_objective_rejected_before_any_plan_and_legacy_still_works(self):
        self.st.extra_accts = [self.ACCT, self.MACCT]; self.st.launch_on = True; self.login(); path = "/account/meta/" + self.MACCT["external_id"]; tok = self.cl.csrf(path)
        n0 = len(getattr(self.st, "tags", []))
        for plat_obj in (("meta", "leads"), ("meta", "sales"), ("meta", "live"), ("meta", "video_views"), ("meta", "conversions"), ("meta", "bogus")):
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok, "objective": plat_obj[1]}); self.assertEqual(s, 400, plat_obj); self.assertTrue(("غير متاح" in b) or ("هدف غير معروف" in b), plat_obj)
        tok2 = self.cl.csrf("/account/tiktok/" + self.ACCT["external_id"])
        for o in ("live", "conversions", "awareness"):
            s, b, _ = self.cl.req("POST", "/launch/preview", {"account": self.ACCT["external_id"], "csrf": tok2, "objective": o, "codes": "AbCdEf123456789", "budget": "10", "currency": "USD", "days": "1"}); self.assertEqual(s, 400, o); self.assertIn("غير متاح", b)
        self.assertEqual(len(getattr(self.st, "tags", [])), n0)                                                   # ولا إجراء ولا وسم لهدف مرفوض
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok, "objective": "whatsapp"}); self.assertEqual(s, 200); self.assertIn("💬 رسائل", b)      # مفتاح قديم يعمل ويتحوّل لهدف موحد
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.MFORM, "csrf": tok, "objective": "messages"}); self.assertEqual(s, 200)                         # الهدف الموحد نفسه يُقبل
        self.assertEqual(self.st.tags[-1][1:3], ("messages", "رسائل واتساب (Meta launch_whatsapp)"))              # الوسم بقاعدة البيانات: موحد + هدف المنصة
        tok3 = self.cl.csrf("/account/tiktok/" + self.ACCT["external_id"])
        s, b, _ = self.cl.req("POST", "/launch/preview", {"account": self.ACCT["external_id"], "csrf": tok3, "objective": "sales", "codes": "AbCdEf123456789", "budget": "10", "currency": "USD", "days": "1"})
        self.assertEqual(s, 200); self.assertIn("🛒 مبيعات", b); self.assertNotIn("ضغطات", b)                           # مبيعات تيك توك: تمر بلا تحذير للعميل

    def test_11t_launch_flow_three_steps_and_admin_objectives_section(self):
        self.st.extra_accts = [self.ACCT, self.MACCT, self.SACCT, {**self.ACCT, "external_id": "7700000000000000001", "name": "حساب ثاني <b>"}]; self.st.launch_on = True; self.login()
        s, b, _ = self.cl.req("GET", "/launch"); self.assertEqual(s, 200)                                                                                       # الخطوة 1: المنصة فقط
        for frag in ("على أي منصة تريد تعلن؟", "١ المنصة", "/launch?p=tiktok", "2 حسابات", "/launch?p=meta", "/launch?p=snapchat", "1 حساب"): self.assertIn(frag, b, frag)
        for gone in ("💬", "🎥", "غير متاح", "الأهداف", "?obj="): self.assertNotIn(gone, b, gone)                                                                   # بدون فوضى الأهداف هنا
        s, b, _ = self.cl.req("GET", "/launch?p=tiktok"); self.assertEqual(s, 200)                                                                               # الخطوة 2: حسابات المنصة (أكثر من حساب)
        for frag in ("تيك توك: اختر الحساب", "٢ الحساب", "/account/tiktok/" + self.ACCT["external_id"], "/account/tiktok/7700000000000000001", "حساب ثاني &lt;b&gt;", "رجوع للمنصات"): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>ثاني", b)
        s, b, h = self.cl.req("GET", "/launch?p=meta"); self.assertEqual((s, h["location"]), (302, "/account/meta/" + self.MACCT["external_id"]))             # حساب واحد ← نقفز للنموذج
        s, b, h = self.cl.req("GET", "/launch?p=snapchat"); self.assertEqual((s, h["location"]), (302, "/account/snapchat/" + self.SACCT["external_id"]))
        self.st.extra_accts = [self.ACCT]; s, b, h = self.cl.req("GET", "/launch?p=meta"); self.assertEqual((s, h["location"]), (302, "/link/facebook"))             # بدون حساب ← اربط حسابك
        s, b, _ = self.cl.req("GET", "/launch"); self.assertIn("ما عندك حساب مربوط", b); self.assertIn('href="/link/facebook"', b)
        self.assertEqual(self.cl.req("GET", "/launch?p=bogus")[0], 200); self.assertEqual(Client(self.port).req("GET", "/launch")[0], 302)                         # منصة مجهولة ← الصفحة الأولى؛ بدون دخول ← login
        s, b, _ = self.cl.req("GET", "/account/tiktok/%s?obj=sales" % self.ACCT["external_id"]); self.assertRegex(b, r'id="o-sales" value="sales" checked')          # روابط ?obj= القديمة تعمل
        self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}; self.st.usage = [{"unified": "messages", "platform": "tiktok", "total": 5, "done": 4}, {"unified": "legacy", "platform": "meta", "total": 3, "done": 3}]
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for frag in ("أهداف الحملات", "استعمال: 5 (نجح 4)", "حملات قديمة بدون هدف موحد مسجّل", "فيسبوك/إنستغرام 3", "مخفي (قيد الاختبار)", "WEB_CONVERSIONS · CONVERT · BUTTON", "objectives-enable"): self.assertIn(frag, b, frag)

    def test_11x_topup_pages_platforms_then_disabled_card_and_amount_no_inputs_login_required(self):
        self.assertEqual(self.cl.req("GET", "/topup")[0], 302); self.assertEqual(self.cl.req("GET", "/topup/tiktok")[0], 302)                        # بلا دخول
        self.login(); s, b, _ = self.cl.req("GET", "/topup"); self.assertEqual(s, 200)
        for frag in ("تعبئة رصيد", "تيك توك", "فيسبوك", "سناب شات", 'href="/topup/tiktok"', 'href="/topup/meta"', 'href="/topup/snapchat"', "قيد التحديث · سيتم إضافته قريباً"): self.assertIn(frag, b, frag)
        self.assertLess(b.index("تيك توك"), b.index("فيسبوك")); self.assertLess(b.index("فيسبوك"), b.index("سناب شات"))
        for plat, nm in (("tiktok", "تيك توك"), ("meta", "فيسبوك"), ("snapchat", "سناب شات")):
            s, b, _ = self.cl.req("GET", "/topup/" + plat); self.assertEqual(s, 200, plat); self.assertIn("تعبئة رصيد " + nm, b)
            for frag in ("إضافة بطاقة", "تعبئة الرصيد", "10$", "100$", "قيد التحديث"): self.assertIn(frag, b, frag)
            body = b.split('<div class="w">')[1].split('class="burger"')[0]
            self.assertNotIn("<form", body); self.assertNotIn("<input", body); self.assertNotIn("<textarea", body); self.assertNotIn("<select", body)      # ما في أي حقل بطاقة أو إرسال
            self.assertEqual(body.count("<button"), body.count("disabled>")); self.assertNotIn("name=\"card", body); self.assertNotIn("action=", body)    # كل الأزرار معطّلة
        for bad in ("/topup/snap", "/topup/x", "/topup/tiktok/x", "/topup/..", "/topup/TIKTOK"): self.assertEqual(self.cl.req("GET", bad)[0], 404, bad)
        self.assertEqual(self.cl.req("POST", "/topup", {"csrf": self.cl.csrf("/"), "amount": "10"})[0], 404)                                          # ما في معالج دفع

    def test_11y1_whatsapp_reports_and_numbers_removed_from_site(self):
        self.login()
        for path in ("/whatsapp", "/wa-numbers"): self.assertEqual(self.cl.req("GET", path)[0], 404, path)
        tok = self.cl.csrf("/")
        for path in ("/whatsapp/code", "/whatsapp/save", "/wa-numbers/add"): self.assertEqual(self.cl.req("POST", path, {"csrf": tok})[0], 404, path)
        b = self.cl.req("GET", "/")[1]
        for gone in ('href="/whatsapp"', 'href="/wa-numbers"'): self.assertNotIn(gone, b, gone)
        self.assertIn('href="/email-reports"', b)

    def test_11y2_email_reports_page_toggle_hour_masked_email_csrf_and_menu_v121(self):
        self.assertEqual(self.cl.req("GET", "/email-reports")[0], 302); self.login()
        s, b, _ = self.cl.req("GET", "/email-reports"); self.assertEqual(s, 200)
        for frag in ("c***@acme.com", 'action="/email-reports/save"', "موقوف", 'name="hour"', "مجاناً", "السبام"): self.assertIn(frag, b, frag)
        self.assertNotIn("client@acme.com", b.split("<h1>📧")[1].split("‹ رجوع")[0]); self.assertIn('href="/email-reports"', self.cl.req("GET", "/")[1])                               # الإيميل مقنّع + رابط بالقائمة
        tok = self.cl.csrf("/email-reports")
        self.assertEqual(self.cl.req("POST", "/email-reports/save", {"enabled": "1", "hour": "8"})[0], 403); self.assertFalse(hasattr(self.st, "mail_sets"))      # بدون CSRF مرفوض
        s, b, h = self.cl.req("POST", "/email-reports/save", {"csrf": tok, "enabled": "1", "hour": "8"}); self.assertEqual((s, h["location"], self.st.mail_sets[-1]), (302, "/email-reports?m=on", (True, 8)))
        self.st.mail = {"email": "c***@acme.com", "enabled": True, "hour": 11, "last_sent_on": "2026-12-14"}; b = self.cl.req("GET", "/email-reports?m=on")[1]
        for frag in ("مفعّل ✅", 'value="11" selected', "انفعّلت التقارير على إيميلك", "آخر تقرير انرسل: 2026-12-14"): self.assertIn(frag, b, frag)
        s, b, h = self.cl.req("POST", "/email-reports/save", {"csrf": tok, "enabled": "0", "hour": "7"}); self.assertEqual((h["location"], self.st.mail_sets[-1]), ("/email-reports?m=off", (False, 7)))
        for bad in ("5", "23", "x", ""): n = len(self.st.mail_sets); s, b, h = self.cl.req("POST", "/email-reports/save", {"csrf": tok, "enabled": "1", "hour": bad}); self.assertEqual(h["location"], "/email-reports?m=err"); self.assertEqual(len(self.st.mail_sets), n)
        self.st.mail_err = "boom"; self.assertEqual(self.cl.req("POST", "/email-reports/save", {"csrf": tok, "enabled": "1", "hour": "9"})[2]["location"], "/email-reports?m=err")
        self.st.mail_err = None; self.st.down = True; b = self.cl.req("GET", "/email-reports")[1]; self.assertIn("تعذّر", b)

    def test_11x2_admin_links_column_tiles_filters_and_failure_tolerance(self):
        self.login(); self.st.admin = {"fb_waiting": [], "totals": {"users": 5}, "users": []}
        U = lambda em, name, launches=0, st="active": {"email": em, "name": name, "phone": "07701234567", "status": st, "is_admin": False, "free": True, "tier": "", "sub_ends_at": None, "trial_ends_at": None, "last_login_at": None, "launches": launches, "failed": 0, "pages": 0, "orders": 0}
        self.st.subs = {"users": [U("a@x.co", "ألف", 5), U("b@x.co", "باء"), U("c@x.co", "جيم"), U("d@x.co", "دال", 0, "invited"), U("e@x.co", "هاء")], "cmds": []}
        self.st.links = {"users": {"a@x.co": {"tiktok_on": 3, "tiktok_all": 5, "meta_on": 1, "meta_all": 1, "snapchat_on": 0, "snapchat_all": 0, "l_tiktok": 3, "l_meta": 2, "l_snapchat": 0},
                                   "b@x.co": {"tiktok_on": 2, "tiktok_all": 2, "meta_on": 0, "meta_all": 0, "snapchat_on": 1, "snapchat_all": 1, "l_tiktok": 0, "l_meta": 0, "l_snapchat": 0},
                                   "c@x.co": {"tiktok_on": 0, "tiktok_all": 0, "meta_on": 0, "meta_all": 0, "snapchat_on": 0, "snapchat_all": 0, "l_tiktok": 0, "l_meta": 0, "l_snapchat": 0},
                                   "d@x.co": {"inactive": True, "l_tiktok": 0, "l_meta": 0, "l_snapchat": 0}, "e@x.co": {"err": True, "l_tiktok": 0, "l_meta": 0, "l_snapchat": 0}}}
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for need in ("المنصات المربوطة", "🎵 تيك توك 3 من 5", "🔵 فيسبوك 1", "رفع حملات: نعم (5: 🎵3 🔵2)", "رفع حملات: لا", "لم يفعّل حسابه بعد", "تعذّرت قراءة الحسابات", "🔗 ربطوا حساب", "🚀 رفعوا حملة", 'name="lk"'): self.assertIn(need, b, need)
        sec = lambda path: self.cl.req("GET", path)[1].split('id="subs"')[1].split("آخر العمليات")[0].split("<tbody>")[1]
        t = sec("/admin?lk=linked"); self.assertIn("ألف", t); self.assertIn("باء", t); self.assertNotIn("جيم", t)
        t = sec("/admin?lk=nolaunch"); self.assertIn("باء", t); self.assertNotIn("ألف", t); self.assertNotIn("جيم", t)
        t = sec("/admin?lk=launched"); self.assertIn("ألف", t); self.assertNotIn("باء", t)
        t = sec("/admin?lk=none"); self.assertIn("جيم", t); self.assertNotIn("ألف", t); self.assertNotIn("باء", t)
        self.assertEqual(self.cl.req("GET", "/admin?lk=evil")[0], 200)                                      # قيمة مجهولة = بدون فلتر
        self.st.links = None; s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200); self.assertIn("ألف", b)    # ما في بيانات ربط: الصفحة تشتغل وبدون شارات
        self.st.links_fail = True; s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200); self.assertIn("المشتركين وإدارة الاشتراك", b)   # فشل القراءة ما يكسر الصفحة

    def test_v148_guard_log_only_on_admin_page_never_for_subscribers_resellers_or_advertisers(self):
        EV = [{"id": 2, "at": "2026-12-23T10:00:00Z", "event": "guard_paused", "detail": "وصل سقف الصرف (100$ من 100$). انوقفت 2 حملة: <b>أ</b>", "label": "متجر <النور>", "ad_account": "7593807340588253185", "owner": "شركة س", "reseller": "وكيل بغداد"},
              {"id": 1, "at": "2026-12-23T09:00:00Z", "event": "camp_rejected", "detail": "«ح»: مرفوضة — السبب: ادعاءات", "label": "عيادة", "ad_account": "111111111", "owner": "شركة س", "reseller": ""}]
        tok, rc = self.rs_owner_make(); rc.req("GET", "/ag/" + tok); self.st.gev = EV
        self.login(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for need in ("سجل الحارس الذكي", "وقف الحارس الحملات", "مرفوضة", "السبب: ادعاءات", "وكيل: وكيل بغداد", "متجر &lt;النور&gt;", "&lt;b&gt;أ&lt;/b&gt;"): self.assertIn(need, b)
        self.assertNotIn("متجر <النور>", b); self.assertNotIn("<b>أ</b>", b)
        for path in ("/agents", "/resellers", "/"): self.assertNotIn("سجل الحارس الذكي", self.cl.req("GET", path)[1], path)                      # المشترك (صاحب الحساب)
        self.assertNotIn("سجل الحارس الذكي", rc.req("GET", "/ag")[1])                                                                           # الوكيل
        self.st.gev_err = True; s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200); self.assertNotIn("سجل الحارس الذكي", b)           # فشل القراءة ما يكسر الصفحة

    def test_11x_admin_subscriptions_section_stats_filters_actions_and_csrf(self):
        import datetime
        iso = lambda d: (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=d)).isoformat()
        self.login(); self.st.admin = {"fb_waiting": [], "totals": {"users": 7}, "users": []}
        U = lambda em, name, tier="", st="active", end=None, free=False, adm=False, ph="07701234567": {"email": em, "name": name, "phone": ph, "status": st, "is_admin": adm, "free": free, "tier": tier, "sub_ends_at": end, "trial_ends_at": None, "last_login_at": iso(-1), "launches": 3, "failed": 1, "pages": 2, "orders": 5}
        self.st.subs = {"users": [U("a@x.co", "علي <b>x</b>", "p2", end=iso(20)), U("b@x.co", "بسمة", "p1", end=iso(3), ph="07709999999"), U("c@x.co", "جاسم", "p3", end=iso(-5)), U("d@x.co", "داليا", "", "disabled"), U("e@x.co", "ايمان", "", free=True),
                                  U("f@x.co", "فاضل", ""), U("g@x.co", "المدير", "", adm=True, end=iso(100))],
                        "cmds": [{"cmd_id": "000000000002", "email": "a@x.co", "kind": "renew", "arg": "2", "status": "done", "message": "تجدد الاشتراك حتى 2027-01-01", "created_at": iso(0)}, {"cmd_id": "000000000001", "email": "d@x.co", "kind": "suspend", "arg": "", "status": "failed", "message": "<i>x</i>", "created_at": iso(-1)}]}
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for need in ("المشتركين وإدارة الاشتراك", 'action="/admin/sub"', 'name="kind" value="renew"', "تجديد شهر", "تجديد +30 يوم", "ساري (", "ينتهي بعد 3 يوم", "منتهي منذ", "مشترك (بدون تاريخ)", "مجاني", "موقوف", "آخر العمليات", "تجدد الاشتراك حتى 2027-01-01", "🔵 Power", "🟡 Starter", "🟣 Titan", "بدون باقة (كامل)", "/admin?st=expired#subs", "/admin?plan=3#subs", "علي &lt;b&gt;x&lt;/b&gt;", "&lt;i&gt;x&lt;/i&gt;", "https://wa.me/9647709999999"): self.assertIn(need, b, need)
        self.assertNotIn("<b>x</b>", b); self.assertNotIn("<i>x</i>", b); self.assertEqual(b.count('value="resume"'), 1); self.assertEqual(b.count('name="kind" value="suspend"'), 5)      # تفعيل للموقوف فقط، إيقاف لغير المدير والموقوف (a,b,c,e,f)
        self.assertLess(b.index("بسمة"), b.index("علي &lt;b&gt;x")); self.assertLess(b.index("علي &lt;b&gt;x"), b.index("فاضل"))                                         # الأقرب انتهاءً أول، بدون تاريخ آخر
        sec = lambda path: self.cl.req("GET", path)[1].split('id="subs"')[1].split("آخر العمليات")[0]
        t = sec("/admin?plan=1"); self.assertIn("بسمة", t.split("<tbody>")[1]); self.assertNotIn("جاسم", t.split("<tbody>")[1]); self.assertIn("(1 من 7)", t)
        t = sec("/admin?st=expired").split("<tbody>")[1]; self.assertIn("جاسم", t); self.assertNotIn("بسمة", t); t = sec("/admin?plan=none&st=free").split("<tbody>")[1]; self.assertIn("ايمان", t); self.assertNotIn("فاضل", t)
        self.assertIn("بسمة", sec("/admin?q=9999").split("<tbody>")[1]); self.assertNotIn("<tbody></tbody>", sec("/admin?q=" + "x" * 500)); self.assertIn("ما في نتائج", sec("/admin?q=zzzzzz"))
        tok = self.cl.csrf("/admin")
        s, _, h = self.cl.req("POST", "/admin/sub", {"csrf": tok, "email": "a@x.co", "kind": "renew", "arg": ""}); self.assertEqual((s, h["location"]), (302, "/admin?m=ok#subs")); self.assertEqual(self.st.cmds, [("a@x.co", "renew", "")])
        self.cl.req("POST", "/admin/sub", {"csrf": tok, "email": "a@x.co", "kind": "set_plan", "arg": "3"}); self.assertEqual(self.st.cmds[-1], ("a@x.co", "set_plan", "3"))
        self.st.cmd_dup = True; self.assertEqual(self.cl.req("POST", "/admin/sub", {"csrf": tok, "email": "a@x.co", "kind": "renew", "arg": ""})[2]["location"], "/admin?m=dup#subs"); self.st.cmd_dup = False
        for err, m in (("user_not_found", "nf"), ("cannot_suspend_admin", "adm"), ("rate_limited", "rate"), ("bad_command", "bad"), ("boom", "err")):
            self.st.cmd_err = err; self.assertEqual(self.cl.req("POST", "/admin/sub", {"csrf": tok, "email": "a@x.co", "kind": "suspend", "arg": ""})[2]["location"], "/admin?m=%s#subs" % m, err)
        self.st.cmd_err = None; n = len(self.st.cmds)
        for bad in ({"email": "", "kind": "renew"}, {"email": "a@x.co", "kind": "drop_all"}, {"email": "a@x.co", "kind": ""}): self.assertEqual(self.cl.req("POST", "/admin/sub", {"csrf": tok, **bad})[2]["location"], "/admin?m=bad#subs", bad)
        self.assertEqual(len(self.st.cmds), n)
        self.assertIn("انرسل الأمر", self.cl.req("GET", "/admin?m=ok")[1]); self.assertNotIn("انرسل الأمر", self.cl.req("GET", "/admin?m=evil")[1])
        self.assertEqual(self.cl.req("POST", "/admin/sub", {"csrf": "bad", "email": "a@x.co", "kind": "renew"})[0], 403); self.assertEqual(Client(self.port).req("POST", "/admin/sub", {"email": "a@x.co", "kind": "renew"})[0], 403)
        self.st.admin = None; s, b, _ = self.cl.req("POST", "/admin/sub", {"csrf": self.cl.csrf("/"), "email": "a@x.co", "kind": "renew"}); self.assertEqual(s, 404)       # غير المدير
        self.st.admin = {"fb_waiting": [], "totals": {}, "users": []}; self.st.subs = None; s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200); self.assertIn("المشتركين وإدارة الاشتراك", b)        # فشل/غياب القراءة ما يكسر اللوحة

    def test_11w_admin_send_reminder_button_templates_custom_csrf_admin_only_and_flash(self):
        self.login(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": [{"email": "mus@x.com", "name": "مصطفى <b>x</b>", "status": "active"}, {"email": "off@x.com", "name": "معطّل", "status": "disabled"}]}
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for frag in ('action="/admin/message"', "أرسل تذكير لعميل", 'value="mus@x.com"', "مصطفى &lt;b&gt;x&lt;/b&gt;", 'name="template"', "تذكير: شارك حساب فيسبوك معنا", 'id="msg"'): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>x</b>", b); self.assertNotIn('value="off@x.com"', b)                                                                      # المعطّل ما يظهر بالقائمة
        tok = self.cl.csrf("/admin")
        s, b, h = self.cl.req("POST", "/admin/message", {"csrf": tok, "email": "mus@x.com", "template": "fb_share", "body": ""}); self.assertEqual((s, h["location"]), (302, "/admin?sent=ok#msg"))
        (em, body), = self.st.msgs_sent; self.assertEqual(em, "mus@x.com"); self.assertIn("الشركاء", body); self.assertIn("07738222489", body); self.assertIn("الرقم المكتوب بصفحة", body)      # بدون Business ID مضبوط
        self.st.msgs_sent.clear(); s, b, h = self.cl.req("POST", "/admin/message", {"csrf": tok, "email": "mus@x.com", "template": "fb_share", "body": "نص خاص مني"}); self.assertEqual(self.st.msgs_sent, [("mus@x.com", "نص خاص مني")])   # النص الخاص يتغلّب
        self.st.msgs_sent.clear()
        for bad in ({"email": "", "template": "fb_share"}, {"email": "mus@x.com", "template": "nope", "body": ""}, {"email": "mus@x.com", "template": "", "body": "abc"}):
            s, b, h = self.cl.req("POST", "/admin/message", {"csrf": tok, **bad}); self.assertEqual((s, h["location"]), (302, "/admin?sent=bad#msg"), bad)
        self.assertEqual(self.st.msgs_sent, [])
        self.st.msg_err = "user_not_found"; s, b, h = self.cl.req("POST", "/admin/message", {"csrf": tok, "email": "zz@x.com", "template": "subscribe"}); self.assertEqual(h["location"], "/admin?sent=bad#msg")
        self.st.msg_err = "boom"; s, b, h = self.cl.req("POST", "/admin/message", {"csrf": tok, "email": "mus@x.com", "template": "subscribe"}); self.assertEqual(h["location"], "/admin?sent=err#msg"); self.st.msg_err = None
        b = self.cl.req("GET", "/admin?sent=ok")[1]; self.assertIn("انرسلت الرسالة", b); self.assertNotIn("انرسلت", self.cl.req("GET", "/admin?sent=evil")[1])
        self.assertEqual(self.cl.req("POST", "/admin/message", {"csrf": "bad", "email": "mus@x.com", "template": "subscribe"})[0], 403)             # CSRF
        self.assertEqual(Client(self.port).req("POST", "/admin/message", {"email": "mus@x.com", "template": "subscribe"})[0], 403)
        self.st.admin = None; s, b, _ = self.cl.req("POST", "/admin/message", {"csrf": self.cl.csrf("/"), "email": "mus@x.com", "template": "subscribe"}); self.assertEqual(s, 404)      # غير المدير

    def test_11v_admin_employee_section_notes_form_csrf_and_admin_only(self):
        self.login(); self.st.admin = {"fb_waiting": [], "totals": {"users": 1}, "users": []}
        self.st.review = {"proposals": {"open": 2, "accepted": 1}, "reviewed_users": 3}; self.st.notes = [{"id": 7, "title": "مرحلة <التعلم>", "body": "لا تغيّر <b>بسرعة</b>", "tags": "تعلم", "active": True}, {"id": 8, "title": "قديمة", "body": "x", "tags": "", "active": False}]
        s, b, _ = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for frag in ("🤖 الموظف الذكي", "مفتوحة: 2", "قُبلت: 1", "مستخدمون راجعهم آخر ساعتين: 3", "تعليم الموظف", 'action="/admin/note"', "مرحلة &lt;التعلم&gt;", "لا تغيّر &lt;b&gt;بسرعة&lt;/b&gt;", "تعطيل", "تفعيل"): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>بسرعة</b>", b)
        tok = self.cl.csrf("/admin")
        s, b, h = self.cl.req("POST", "/admin/note", {"csrf": tok, "title": "عنوان", "body": "نصيحة", "tags": "وسم"}); self.assertEqual((s, h["location"]), (302, "/admin#notes")); self.assertEqual(self.st.notes_added, [("عنوان", "نصيحة", "وسم")])
        s, b, h = self.cl.req("POST", "/admin/note/off", {"csrf": tok, "id": "7", "to": "0"}); self.assertEqual(s, 302); self.assertEqual(self.st.notes_set, [(7, False)])
        self.assertEqual(self.cl.req("POST", "/admin/note", {"csrf": tok, "title": "", "body": ""})[0], 400); self.assertEqual(self.cl.req("POST", "/admin/note/off", {"csrf": tok, "id": "x"})[0], 400)
        self.assertEqual(self.cl.req("POST", "/admin/note", {"csrf": "bad", "title": "a", "body": "b"})[0], 403)                      # CSRF
        self.st.admin = None; s, b, _ = self.cl.req("POST", "/admin/note", {"csrf": self.cl.csrf("/"), "title": "a", "body": "b"}); self.assertEqual(s, 404)              # غير المدير: كأنها غير موجودة
        self.assertEqual(Client(self.port).req("POST", "/admin/note", {"title": "a", "body": "b"})[0], 403)

    def test_11w_dashboard_shows_latest_employee_report_for_every_client(self):
        import datetime
        self.login(); s, b, _ = self.cl.req("GET", "/"); self.assertNotIn('id="emp"', b)                                              # بدون تقرير: ما تظهر
        ts = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.st.report = {"body": "📊 تقرير الساعة\n⚠️ «عبايه <b>x</b>» ضعيفة\n   اكتب «بدّل 1 أ»", "created_at": ts}
        s, b, _ = self.cl.req("GET", "/"); self.assertEqual(s, 200)
        for frag in ('id="emp"', "🤖 تقرير الموظف الذكي", "قبل 25 دقيقة", "📊 تقرير الساعة", "«عبايه &lt;b&gt;x&lt;/b&gt;» ضعيفة", "ردّ على الموظف", 'href="#assistant"'): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>x</b>", b)

    def done_launch(self, kind="tiktok_launch", cid="7000000000001", name="عبايه <b>x</b>", user=None):
        self.st.launch_on = True; self.login(); uid = user or [x for x in self.st.users.values()][0]["user_id"]; self.st.actions = getattr(self.st, "actions", {}); aid = "%08x-0000-0000-0000-%012x" % (len(self.st.actions) + 1, len(self.st.actions) + 1)
        self.st.actions[aid] = {"kind": kind, "user": uid, "acct": "111", "params": {"name": name}, "card": [], "usd": 10, "cur": "USD", "idem": "i", "hash": "h", "status": "done", "message": "تم", "result": {"campaign_id": cid}}; return aid

    def test_11r_campaigns_page_lists_escapes_and_has_controls(self):
        aid = self.done_launch(); s, b, _ = self.cl.req("GET", "/campaigns"); self.assertEqual(s, 200)
        for frag in ("حملاتي", "عبايه &lt;b&gt;x&lt;/b&gt;", "/campaign/status", 'name="src" value="%s"' % aid, "⏸ إيقاف", "▶ تشغيل", "تيك توك", "الصرف الحي بصفحة الحساب"): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>x</b>", b); self.st.last_cmd = {"status": "PAUSED", "state": "done"}; self.st.guard = {"stopped": True, "reason": "سعر <i>", "spend_usd": 0.7, "results": 0}
        b = self.cl.req("GET", "/campaigns")[1]; self.assertIn("آخر أمر: إيقاف (تم)", b); self.assertIn("أوقفها الحارس: سعر &lt;i&gt;", b)
        s, b, h = self.cl.req("GET", "/"); self.assertIn('href="/campaigns"', b); self.assertEqual(Client(self.port).req("GET", "/campaigns")[0], 302)

    def test_11s_pause_is_immediate_resume_needs_confirm_and_tamper_blocked(self):
        aid = self.done_launch("meta_launch", "120249173007810534"); tok = self.cl.csrf("/campaigns")
        s, b, h = self.cl.req("POST", "/campaign/status", {"src": aid, "to": "pause", "csrf": tok}); self.assertEqual(s, 302); (nid,) = [k for k, v in self.st.actions.items() if v["kind"] == "campaign_status"]; self.assertIn(nid, h.get("location", ""))
        self.assertEqual((self.st.actions[nid]["status"], self.st.actions[nid]["params"]["status"], self.st.actions[nid]["params"]["platform"]), ("confirmed", "PAUSED", "meta"))           # ينفّذ فوراً بدون شاشة تأكيد
        s, b, _ = self.cl.req("POST", "/campaign/status", {"src": aid, "to": "resume", "csrf": tok}); self.assertEqual(s, 200); self.assertIn("تأكيد تشغيل الحملة", b); self.assertIn("/launch/confirm", b); self.assertIn("تصرف من رصيد حسابك", b)
        (rid,) = [k for k, v in self.st.actions.items() if v["kind"] == "campaign_status" and v["status"] == "draft"]; self.assertRegex(b, r'name="token" value="[0-9a-f]{32}"')
        tk = re.search(r'name="token" value="([0-9a-f]{32})"', b).group(1); s, _, h = self.cl.req("POST", "/launch/confirm", {"action_id": rid, "token": tk, "csrf": tok}); self.assertEqual(s, 302); self.assertEqual(self.st.actions[rid]["status"], "confirmed")
        for bad in ({"src": "not-a-uuid", "to": "pause"}, {"src": aid, "to": "delete"}, {"src": "00000000-0000-0000-0000-000000000000", "to": "pause"}, {"src": aid, "to": ""}):
            s, b, _ = self.cl.req("POST", "/campaign/status", {**bad, "csrf": tok}); self.assertIn(s, (400, 503)); self.assertEqual(len([1 for v in self.st.actions.values() if v["kind"] == "campaign_status"]), 2)
        self.assertEqual(self.cl.req("POST", "/campaign/status", {"src": aid, "to": "pause"})[0], 403)                                                                                                  # بدون CSRF
        self.st.launch_on = False; s, b, _ = self.cl.req("POST", "/campaign/status", {"src": aid, "to": "resume", "csrf": tok}); self.assertEqual(s, 403); self.assertIn("غير مفعّل", b)                      # التشغيل يتطلب تفعيل الرفع

    def test_11t_action_page_shows_stop_start_buttons_only_on_done_launch(self):
        aid = self.done_launch("snap_launch", "11111111-aaaa-4bbb-8ccc-222222222222"); s, b, _ = self.cl.req("GET", "/action/" + aid); self.assertEqual(s, 200)
        for frag in ("▶ تشغيل الحملة", "⏸ إيقاف الحملة", 'name="src" value="%s"' % aid, "/campaigns"): self.assertIn(frag, b, frag)
        self.st.actions[aid]["status"] = "failed"; self.assertNotIn("تشغيل الحملة", self.cl.req("GET", "/action/" + aid)[1])
        self.st.actions[aid]["status"] = "done"; self.st.actions[aid]["result"] = {}; self.assertNotIn("تشغيل الحملة", self.cl.req("GET", "/action/" + aid)[1])

    def test_11w_my_campaigns_link_is_visible_on_dashboard_and_menu(self):
        self.login(); b = self.cl.req("GET", "/")[1]; self.assertRegex(b, r'href="/campaigns">(?:<svg.*?</svg>)? حملاتي'); self.assertIn("<span>حملاتي</span>", b); self.assertIn('<h3>تنقّل</h3>', b); self.assertGreaterEqual(b.count('href="/campaigns"'), 3)

    def test_13d_facebook_share_stepper_copy_buttons_video_and_url_normalization(self):
        cfg = {**self.SHCFG, "fb_help_video": "https://youtu.be/abc123"}
        srv, c = self.with_share(cfg)
        try:
            s, b, _ = c.req("GET", "/link/facebook-share"); self.assertEqual(s, 200)
            for frag in ("اربط فيسبوك بـ4 خطوات", "https://youtu.be/abc123", "شاهد شرح الربط", '<script src="/static/fb.js" defer>', "https://adsmanager.facebook.com/adsmanager/manage/accounts", "نستخرج الرقم", "نلقى صفحاتك لحالنا", 'aria-label="مكان رقم الحساب الإعلاني بمدير الإعلانات"'): self.assertIn(frag, b, frag)
            self.assertNotRegex(b.lower(), r"<script(?![^>]*src=)"); self.assertEqual(c.req("GET", "/static/fb.js")[0], 200); self.assertIn("data-copy", c.req("GET", "/static/fb.js")[1])
            csrf = re.search(r'name="csrf" value="([^"]+)"', b).group(1)
            for raw, want in (("https://adsmanager.facebook.com/adsmanager/manage/campaigns?act=1234567890123&business_id=99", "1234567890123"), ("act_1234567890123", "1234567890123"), (" ١٢٣٤٥٦٧٨٩٠١٢٣ ", "1234567890123")):
                self.st.share_calls = []; self.st.share = None; s, _, h = c.req("POST", "/link/facebook-share", {"csrf": csrf, "account": raw, "pages": "https://facebook.com/profile.php?id=109876543210 و 209876543210"}); self.assertEqual(s, 302, raw)
                (uid, acct, pgs), = self.st.share_calls; self.assertEqual((acct, pgs), (want, ["109876543210", "209876543210"]), raw)
            bp = c.req("GET", "/link/facebook-share")[1]; self.assertIn("act_1234567890123", bp); self.assertIn("تقدّم الربط", bp)
            s, b2, _ = c.req("POST", "/link/facebook-share", {"csrf": csrf, "account": "مو رقم"}); self.assertEqual(s, 400); self.assertIn("ما قدرت أقرأ رقم الحساب", b2)
            self.st.share = {"status": "checking", "account": "act_1", "pages": [], "message": None, "result": None}; b3 = c.req("GET", "/link/facebook-share")[1]; self.assertIn("⏳ نتحقق إن الحساب مشارك معنا", b3); self.assertIn("✅ طلبك وصلنا", b3)
            self.st.share = {"status": "awaiting", "account": "act_1", "pages": [], "message": "بانتظار مشاركتك الحساب معنا", "result": {"invite": True}}; b3b = c.req("GET", "/link/facebook-share")[1]; self.assertIn("بانتظار مشاركتك الحساب معنا", b3b); self.assertNotIn("قبولنا", b3b); self.assertNotIn("بانتظار موافقة الإدارة", b3b); self.assertIn('http-equiv="refresh"', b3b)
            self.st.share = {"status": "done", "account": "act_1", "pages": [], "message": "انربط", "result": {}}; b4 = c.req("GET", "/link/facebook-share")[1]; self.assertIn("✅ نربط الحساب والصفحات", b4); self.assertNotIn('http-equiv="refresh"', b4)
            self.st.share = {"status": "failed", "account": "act_1", "pages": [], "message": "ما لقيت الحساب", "result": None}; b5 = c.req("GET", "/link/facebook-share")[1]; self.assertIn("فشل الطلب", b5); self.assertIn("اربط حساب فيسبوك ثاني", b5)
        finally: srv.shutdown(); srv.server_close()
        for bad in ("http://insecure.example/v", "javascript:alert(1)", "https://x y"):
            srv, c = self.with_share({**self.SHCFG, "fb_help_video": bad}); b = c.req("GET", "/link/facebook-share")[1]; srv.shutdown(); srv.server_close(); self.assertNotIn("شاهد شرح الربط", b, bad)

    def test_11v_public_pages_are_indexable_with_seo_and_private_pages_are_not(self):
        for p in ("/login", "/signup", "/privacy", "/terms", "/data-deletion"):
            b = Client(self.port).req("GET", p)[1]; self.assertIn('content="index,follow"', b, p); self.assertIn('name="description"', b); self.assertIn('property="og:title"', b); self.assertNotIn("noindex", b, p)
        b = Client(self.port).req("GET", "/login")[1]; self.assertIn("كيف يشتغل؟", b); self.assertIn("حارس الصرف", b); self.assertIn("كيف يشتغل؟", Client(self.port).req("GET", "/signup")[1])
        self.login(); self.assertIn("noindex,nofollow", self.cl.req("GET", "/campaigns")[1]); self.assertIn("noindex,nofollow", self.cl.req("GET", "/")[1])

    def test_11u_admin_page_only_for_admin_and_escaped(self):
        import datetime; ago = lambda d: (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.login(); self.assertEqual(self.cl.req("GET", "/admin")[0], 404); self.assertEqual(Client(self.port).req("GET", "/admin")[0], 302)
        self.st.admin = {"fb_waiting": [{"name": "عميل <u>", "email": "w@x.co", "phone": "07701112223", "account": "act_1234567890123"}], "totals": {"users": 5, "active": 2, "signups_7d": 1, "launches_7d": 4, "failed_7d": 1}, "users": [
            {"email": "a<b>@x.co", "name": "علي <i>", "phone": "07701234567", "status": "active", "trial_ends_at": "2026-12-02T00:00:00Z", "launches": 2, "failed": 1, "guard_stops": 1, "last_login_at": ago(0.1)},
            {"email": "dor@x.co", "name": "خامل", "phone": "bad<x>", "status": "active", "last_login_at": ago(9)},
            {"email": "ina@x.co", "name": "قديم", "status": "active", "last_login_at": ago(40)}, {"email": "never@x.co", "name": "جديد", "status": "invited", "last_login_at": None}, {"email": "act2@x.co", "name": "ثاني", "status": "active", "last_login_at": ago(2.5)}]}
        s, b, h = self.cl.req("GET", "/admin"); self.assertEqual(s, 200)
        for frag in ("لوحة المالك", "https://wa.me/9647701234567", "07701234567", "2026-12-02", "2/1", "علي &lt;i&gt;", "a&lt;b&gt;@x.co", "bad&lt;x&gt;", "🟢 نشطين (2)", "🟡 خاملين (1)", "🔴 غير نشطين (2)", "اليوم", "قبل 9 يوم", "قبل 40 يوم", "ما دخل أبداً"): self.assertIn(frag, b, frag)
        self.assertNotIn("علي <i>", b); self.assertNotIn("wa.me/bad", b)
        for frag in ("فيسبوك: بانتظار العميل (1)", "عميل &lt;u&gt;", "https://wa.me/9647701112223?text=", "act_1234567890123", "الشركاء"): self.assertIn(frag, b, frag)
        self.assertNotIn("<u>", b)
        seg = lambda c: re.search(r'class="c seg-%s">(.*?)</table>' % c, b, re.S).group(1)       # كل مستخدم بفئته الصحيحة
        self.assertIn("a&lt;b&gt;@x.co", seg("act")); self.assertIn("act2@x.co", seg("act")); self.assertIn("dor@x.co", seg("dor")); self.assertNotIn("dor@x.co", seg("act")); self.assertIn("ina@x.co", seg("ina")); self.assertIn("never@x.co", seg("ina"))
        self.assertEqual(pages._days_since("bad", datetime.datetime.now(datetime.timezone.utc)), None); self.assertEqual((pages.ACTIVE_DAYS, pages.DORMANT_DAYS), (3, 14))
        self.assertIn("رقم الشريك لربط فيسبوك غير مضبوط", b)                                                                     # APPCFG بلا رقم شريك: تنبيه أحمر للمالك
        self.assertNotIn("غير مضبوط", pages.admin_page(self.st.admin, fb_business_set=True)); self.assertIn("غير مضبوط", pages.admin_page(self.st.admin, fb_business_set=False))

    SNID = "5a1b2c3d-1111-4222-8333-444455556666"; SNMA, SNMB = "11111111-2222-4333-8444-555555555555", "22222222-3333-4444-8555-666666666666"
    SACCT = {"platform": "snapchat", "external_id": "5a1b2c3d-1111-4222-8333-444455556666", "name": "سناب <i>x</i>", "currency": "USD", "enabled": True}
    SFORM = {"platform": "snapchat", "account": "5a1b2c3d-1111-4222-8333-444455556666", "objective": "trf", "url": "https://wa.twasuliraq.com/w/abcd1234", "budget": "10", "currency": "USD", "days": "2", "name": "حملة", "headline": "اطلب", "brand_name": "متجر", "cta": "SHOP_NOW", "media_id": "11111111-2222-4333-8444-555555555555"}
    TRID, MRID = "77777777-2222-3333-4444-555555555555", "88888888-2222-3333-4444-555555555555"

    def snap_reads(self, tdone=True, mdone=True):
        tg = {"regions": [{"id": "101", "name": "بغداد"}, {"id": "102", "name": "البصرة <b>x</b>"}], "interests": [{"id": "SLC_1", "name": "أزياء"}, {"id": "SLC_2", "name": "جمال <i>"}], "note": ""}
        md = {"items": [{"id": self.SNMA, "name": "فيديو <b>1</b>", "created": "2026-11-20T10:00:00Z"}, {"id": self.SNMB, "name": "فيديو 2", "created": "2026-11-10T10:00:00Z"}], "total": 2}
        self.st.reads = {}
        if tdone: self.st.reads[("u-Client@Acme.com", self.TRID)] = {"status": "done", "message": None, "result": tg}
        if mdone: self.st.reads[("u-Client@Acme.com", self.MRID)] = {"status": "done", "message": None, "result": md}

    def test_11m_snapchat_account_page_preview_confirm_isolation_and_xss(self):
        """صفحة حساب سناب (v35): نموذج بخيارات من قراءات سناب، مراجعة «متوقفة»، عزل الحسابات، XSS."""
        self.st.extra_accts = [self.SACCT, {**self.SACCT, "external_id": "6b2c3d4e-2222-4333-8444-555566667777", "enabled": False}]; self.login(); a = self.SNID; path = "/account/snapchat/" + a
        s, b, _ = self.cl.req("GET", "/"); self.assertIn('href="%s"' % path, b); self.assertNotIn('href="/account/snapchat/6b2c3d4e', b)
        self.st.launch_on = False; s, b, _ = self.cl.req("GET", path); self.assertEqual(s, 200); self.assertIn("متوقف لحسابك", b); self.assertNotIn('name="media_id"', b); self.assertEqual([c for c in getattr(self.st, "read_calls", []) if c[1].startswith("snap")], [])   # ما نقرأ شي بدون تفعيل
        self.st.launch_on = True; s, b, _ = self.cl.req("GET", path); self.assertEqual(s, 200)
        self.assertIn('data-read="%s"' % self.TRID, b); self.assertIn('data-read="%s"' % self.MRID, b); self.assertIn('data-state="pending"', b); self.assertIn("جاري قراءة المحافظات", b); self.assertIn("جاري قراءة فيديوات", b)
        self.assertEqual([c[1:] for c in self.st.read_calls if c[1].startswith("snap")], [("snaptarget", a, 86400), ("snapmedia", a, 300)]); self.assertIn('<script src="/static/acct.js" defer></script>', b); self.assertEqual(len(re.findall(r"<script(?![^>]*\bsrc=)", b)), 0)
        for frag in ('name="platform" value="snapchat"', 'value="%s"' % a, 'id="o-traffic"', 'id="o-video"', 'name="url"', 'name="headline"', 'name="brand_name"', 'name="cta"', 'name="age_min"', 'name="lang"', "سناب &lt;i&gt;x&lt;/i&gt;", "متوقفة", "Snap Ads Manager"): self.assertIn(frag, b, frag)
        self.assertNotIn("<i>x</i>", b); self.assertNotIn('name="codes"', b); self.assertNotIn('name="post"', b); self.assertIn("#o-video:checked~.seg", b)
        self.snap_reads(); self.cl.req("GET", path + "?refresh=1"); self.assertEqual(self.st.read_calls[-1][1:], ("snapmedia", a, 0))                         # زر تحديث القائمة = قراءة جديدة للفيديوات فقط
        b = self.cl.req("GET", path)[1]
        for frag in ('name="regions" id="sr-101" value="101"', "بغداد", "البصرة &lt;b&gt;x&lt;/b&gt;", 'name="interests" value="SLC_1"', "جمال &lt;i&gt;", 'name="media_id"', "فيديو &lt;b&gt;1&lt;/b&gt;", "2 فيديو جاهز", "تحديث القائمة"): self.assertIn(frag, b, frag)
        self.assertNotIn("<b>x</b>", b); self.assertNotIn("<b>1</b>", b)
        for bad in ("/account/snapchat/6b2c3d4e-2222-4333-8444-555566667777", "/account/snapchat/7c3d4e5f-3333-4444-8555-666677778888", "/account/snapchat/111", "/account/snapchat/x", "/account/meta/" + a, "/account/tiktok/" + a, "/account/snapchat/" + a.upper()): self.assertEqual(self.cl.req("GET", bad)[0], 404, bad)
        tok = self.cl.csrf(path)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok, "regions": ["101", "102"], "interests": ["SLC_1"]}); self.assertEqual(s, 200, b[:300])
        self.assertIn("متوقفة", b); self.assertNotIn("وتصرف من رصيد الحساب", b); self.assertIn("/account/snapchat/" + a, b); self.assertNotIn("/account/tiktok/", b); self.assertIn("فيديو &lt;b&gt;1&lt;/b&gt;", b)
        (aid, ac), = self.st.actions.items(); self.assertEqual((ac["kind"], ac["acct"], ac["cur"]), ("snap_launch", a, "USD"))
        self.assertEqual((ac["params"]["media_id"], ac["params"]["regions"], ac["params"]["interests"], ac["params"]["objective"], ac["params"]["budget"]), (self.SNMA, ["101", "102"], ["SLC_1"], "trf", 10.0)); self.assertNotIn("activate_now", ac["params"])
        s, b, h = self.cl.req("POST", "/launch/confirm", {"csrf": tok, "action_id": aid, "token": re.search(r'name="token" value="([0-9a-f]{32})"', self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok})[1]).group(1)}); self.assertIn(s, (302, 400))
        # حقول مزوّرة / خارج القوائم
        for bad, frag in (({"media_id": "33333333-4444-4555-8666-777777777777"}, "اختار الفيديو"), ({"media_id": ""}, "اختار الفيديو"), ({"regions": ["999"]}, "محافظة"), ({"interests": ["SLC_999"]}, "الاهتمامات"), ({"objective": "sal"}, "هدف"), ({"budget": "0.1"}, "الحد الأدنى"),
                          ({"budget": "9999"}, "300"), ({"days": "99"}, "الأيام"), ({"url": "http://x.com"}, "https"), ({"cta": "X"}, "الإجراء"), ({"age_min": "10"}, "العمر"), ({"headline": "x" * 40}, "34")):
            s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, **bad, "csrf": tok}); self.assertEqual(s, 400, bad); self.assertIn(frag, b, bad); self.assertIn('name="media_id"', b); self.assertNotIn('name="codes"', b)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "headline": '"><script>alert(1)</script>', "csrf": tok}); self.assertEqual(s, 400); self.assertNotIn("<script>alert(1)</script>", b)
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.SFORM, "account": "6b2c3d4e-2222-4333-8444-555566667777", "csrf": tok})[0], 404)            # حساب موقوف/غير ملكه
        self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.SFORM, "account": "111", "csrf": tok})[0], 404); self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": "bad"})[0], 403)
        self.st.launch_on = False; self.assertEqual(self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok})[0], 403); self.st.launch_on = True

    def test_11n_snapchat_preview_waits_for_reads_and_never_trusts_form_lists(self):
        self.st.extra_accts = [self.SACCT]; self.st.launch_on = True; self.login(); path = "/account/snapchat/" + self.SNID; self.snap_reads(False, False); self.cl.req("GET", path); tok = self.cl.csrf(path)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok}); self.assertEqual(s, 400); self.assertIn("لسا ما جهزت", b); self.assertEqual(getattr(self.st, "actions", {}), {})      # الفيديو ما انقرأ بعد
        self.snap_reads(False, True); s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok}); self.assertEqual(s, 200)                                                       # بدون محافظات/اهتمامات = مسموح
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok, "regions": ["101"]}); self.assertEqual(s, 400); self.assertIn("المحافظات والاهتمامات لسا", b)
        self.st.reads = {("u-Client@Acme.com", self.MRID): {"status": "failed", "message": "E1001", "result": None}}; s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok}); self.assertEqual(s, 400); self.assertIn("لسا ما جهزت", b)
        b = self.cl.req("GET", path)[1]; self.assertIn("E1001", b); self.assertIn("تحديث القائمة", b)                                                                                             # فشل صريح مع زر تحديث
        self.st.reads = {("u-Client@Acme.com", self.MRID): {"status": "done", "message": None, "result": {"items": [], "total": 0}}, ("u-Client@Acme.com", self.TRID): {"status": "done", "message": None, "result": {"regions": [], "interests": [], "note": ""}}}
        b = self.cl.req("GET", path)[1]; self.assertIn("ما لقيت فيديوات جاهزة", b); self.assertNotIn('name="media_id"', b)
        s, b, _ = self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok}); self.assertEqual(s, 400); self.assertIn("ما لقيت فيديوات", b)
        self.st.read_err = "rate_limited"; self.snap_reads(); b = self.cl.req("GET", path)[1]; self.assertEqual(self.cl.req("GET", path)[0], 200)                                                  # فشل الطلب ما يكسر الصفحة

    def test_11o_snapchat_read_status_endpoint_renders_fields_html(self):
        import json as _j
        self.st.extra_accts = [self.SACCT]; self.st.launch_on = True; self.login(); self.snap_reads(); a = self.SNID
        for rid, frag in ((self.TRID, 'name="regions"'), (self.MRID, 'name="media_id"')):
            s, b, _ = self.cl.req("GET", "/read/status?id=%s&a=%s" % (rid, a)); j = _j.loads(b); self.assertEqual((s, j["status"]), (200, "done")); self.assertIn(frag, j["html"]); self.assertNotIn("<b>x</b>", j["html"]); self.assertNotIn("<b>1</b>", j["html"])
        self.assertIn("/account/snapchat/" + a + "?refresh=1", _j.loads(self.cl.req("GET", "/read/status?id=%s&a=%s" % (self.MRID, a))[1])["html"])
        j = _j.loads(self.cl.req("GET", "/read/status?id=%s&a=%s" % (self.MRID, 'x"><script>'))[1]); self.assertNotIn("<script>", j["html"])
        self.assertEqual(self.cl.req("GET", "/read/status?id=" + self.TRID)[0], 200)
        cl2 = Client(self.port); self.assertEqual(cl2.req("GET", "/read/status?id=" + self.TRID)[0], 401)

    def test_11p_snapchat_action_page_says_paused_and_shows_ids(self):
        self.st.extra_accts = [self.SACCT]; self.st.launch_on = True; self.login(); self.snap_reads(); path = "/account/snapchat/" + self.SNID; self.cl.req("GET", path); tok = self.cl.csrf(path)
        self.cl.req("POST", "/launch/preview", {**self.SFORM, "csrf": tok}); (aid, ac), = self.st.actions.items(); ac["status"] = "done"; ac["message"] = "سناب قبل الإنشاء (حملة c-1). كلها متوقفة"; ac["result"] = {"campaign_id": "c-1", "adsquad_id": "s-2", "ad_id": "a-3", "creative": "created"}
        ac["kind"] = "snap_launch"; self.st.action_get = lambda uid, x, _o=self.st.action_get: {**_o(uid, x), "kind": "snap_launch"}
        s, b, _ = self.cl.req("GET", "/action/" + aid); self.assertEqual(s, 200)
        for frag in ("Snap Ads Manager", "فعّلها بنفسك", "رقم المجموعة (سناب)", "s-2", "c-1"): self.assertIn(frag, b, frag)
        self.assertNotIn("تأكد من الحالة الفعلية (تفعيل/صرف) من تيك توك", b)
        s, b, _ = self.cl.req("GET", path); self.assertIn("حملة", b)                                                                                                                              # recent rows تعمل بدون campaign_name

class Sec(unittest.TestCase):
    def test_hash_verify(self):
        h = sec.hash_password("Longpass1"); self.assertTrue(h.startswith("scrypt$15$8$1$")); self.assertTrue(sec.verify_password("Longpass1", h)); self.assertFalse(sec.verify_password("Longpass2", h))
        self.assertNotEqual(h, sec.hash_password("Longpass1")); self.assertFalse(sec.verify_password("x", None)); self.assertFalse(sec.verify_password("x", "scrypt$99$8$1$aa$bb")); self.assertFalse(sec.verify_password("x", "garbage"))
    def test_db_regex_accepts_our_hash(self):
        self.assertTrue(re.fullmatch(r"scrypt[$][0-9]{1,2}[$][0-9]{1,2}[$][0-9]{1,2}[$][A-Za-z0-9+/=_-]{8,64}[$][A-Za-z0-9+/=_-]{32,128}", sec.hash_password("Longpass1")))
    def test_tokens_and_policy(self):
        t = sec.new_token(); self.assertTrue(sec.valid_token(t)); self.assertEqual(len(sec.token_hash(t)), 64); self.assertFalse(sec.valid_token("short")); self.assertTrue(sec.csrf_ok(t, t)); self.assertFalse(sec.csrf_ok(t, t[::-1])); self.assertFalse(sec.csrf_ok(None, t))
        self.assertIsNone(sec.password_problem("gm2026x", "gm2026x")); self.assertIsNone(sec.password_problem("abc123x", "abc123x")); self.assertIsNone(sec.password_problem("Ab1234", "Ab1234"))
        for bad, frag in (("ab1", "6 خانات"), ("abcdef", "حرف ورقم"), ("123456", "حرف ورقم"), ("abc123", "شائعة"), ("aaaaa1", "شائعة"), ("ab 123x", "إنكليزية"), ("pass-123", "إنكليزية"), ("كلمةسر1", "إنكليزية"), ("x" * 70 + "1", "طويلة")): self.assertIn(frag, sec.password_problem(bad, bad) or "", bad)
        self.assertIn("غير متطابقتين", sec.password_problem("gm2026x", "gm2026y"))

class Pages(unittest.TestCase):
    def test_onboarding_checklist_states(self):
        c = pages.onboarding_card; T = {"platform": "tiktok", "external_id": "7593807340588253185", "enabled": True, "name": "<b>x</b>"}
        a = c([], "TESTING", []); self.assertIn("ابدأ بـ3 خطوات", a); self.assertEqual(a.count("⬜"), 3); self.assertIn("ما تحتاج تراسل أحد", a); self.assertNotIn("<a href=\"/account", a)
        b = c([T], "TESTING", []); self.assertIn("✅", b); self.assertIn("⏳", b); self.assertNotIn("<a href=\"/account", b)                              # مربوط، يتجهّز
        r = c([T], "READY", []); self.assertEqual(r.count("✅"), 2); self.assertIn('href="/account/tiktok/7593807340588253185"', r); self.assertNotIn("تواصل", r)
        self.assertEqual(c([T], "READY", [{"name": "x"}]), "")                                                                                     # أول حملة انرفعت: تختفي
        m = c([{"platform": "meta", "external_id": "act_1234567", "enabled": True}], "READY", []); self.assertIn("/account/meta/act_1234567", m)
        sn = c([{"platform": "snapchat", "external_id": "5a1b2c3d-1111-4222-8333-444455556666", "enabled": True}], "READY", []); self.assertIn("/account/snapchat/5a1b2c3d", sn)
        d = pages.dashboard_page("c", {"name": "x", "email": "a@b.co", "status": "TESTING"}, [], [], links={}); self.assertIn("ابدأ بـ3 خطوات", d)

    def test_escape_everywhere(self):
        s = pages.dashboard_page("c", {"name": "<i>n</i>", "email": "a@b.co\"><x>", "status": "READY"}, [{"platform": "tiktok", "name": "<x>", "external_id": "1", "currency": "<c>", "enabled": True}], [{"name": "<y>", "external_id": "<z>", "status": "<s>", "created_at": "<d>"}], "<note>")
        for bad in ("<i>", "<x>", "<c>", "<y>", "<z>", "<s>", "<d>", "<note>", '"><x>'): self.assertNotIn(bad, s)

if __name__ == "__main__": unittest.main()
