# -*- coding: utf-8 -*-
"""v139 Web Push: التشفير بمتجه RFC 8291، توقيع VAPID، التحقق من الاشتراك (منع SSRF)، وعامل process_push (ما يرسل إلا غير المقروء، يحذف الاشتراك الميت، يعلّم مرسل)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_review_worker import UID, wa
from actions import webpush as W
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

UA_PUB = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"; AUTH = "BTBZMqHH6r4Tts7J_aSIgg"
EP = "https://fcm.googleapis.com/fcm/send/abc123"


class TCrypto(unittest.TestCase):
    def test_01_rfc8291_vector(self):
        k = ec.derive_private_key(int.from_bytes(W.unb64u("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
        out = W.encrypt(b"When I grow up, I want to be a watermelon", UA_PUB, AUTH, k, W.unb64u("DGv6ra1nlYgDCS1FRnbzlw"))
        self.assertEqual(W.b64u(out), "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")

    def test_02_vapid_signature_verifies(self):
        pr, pu = W.new_vapid(); a = W.vapid_auth(EP, pr, pu, now=1_800_000_000)
        t = a.split("t=")[1].split(",")[0]; h, c, s = t.split("."); sg = W.unb64u(s)
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), W.unb64u(pu)).verify(encode_dss_signature(int.from_bytes(sg[:32], "big"), int.from_bytes(sg[32:], "big")), (h + "." + c).encode(), ec.ECDSA(hashes.SHA256()))
        self.assertEqual(json.loads(W.unb64u(c)), {"aud": "https://fcm.googleapis.com", "exp": 1_800_000_000 + 43200, "sub": W.VAPID_SUB}); self.assertTrue(a.endswith("k=" + pu))

    def test_03_subscription_validation_blocks_ssrf(self):
        self.assertTrue(W.valid_sub(EP, UA_PUB, AUTH))
        for ep in ("http://fcm.googleapis.com/x", "https://evil.example.com/x", "https://fcm.googleapis.com.evil.com/x", "https://127.0.0.1/x", "https://googleapis.com@evil.com/x", ""):
            self.assertFalse(W.valid_sub(ep, UA_PUB, AUTH), ep)
        for ep in ("https://web.push.apple.com/QAbc", "https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-par02p.notify.windows.com/w/?token=x"): self.assertTrue(W.valid_sub(ep, UA_PUB, AUTH), ep)
        self.assertFalse(W.valid_sub(EP, "short", AUTH)); self.assertFalse(W.valid_sub(EP, UA_PUB, "short"))

    def test_04_build_headers(self):
        pr, pu = W.new_vapid(); ep, h, body = W.build({"endpoint": EP, "p256dh": UA_PUB, "auth": AUTH}, {"title": "x"}, pr, pu)
        self.assertEqual(ep, EP); self.assertEqual(h["Content-Encoding"], "aes128gcm"); self.assertTrue(h["Authorization"].startswith("vapid t=")); self.assertEqual(body[16:20], b"\x00\x00\x10\x00")
        with self.assertRaises(ValueError): W.build({"endpoint": "https://evil.com/x", "p256dh": UA_PUB, "auth": AUTH}, {}, pr, pu)


class PD:
    def __init__(self, rows, cfg=None):
        self.rows, self.cfg, self.marked, self.deleted = rows, cfg or {}, [], []
    def psql(self, sql, v=None):
        if sql == wa.PUSH_CFG_SQL: return json.dumps(self.cfg)
        if sql == wa.PUSH_CFG_SET_SQL: self.cfg = {"vapid_priv": v["priv"], "vapid_pub": v["pub"]}; return ""
        if sql == wa.PUSH_NEXT_SQL: return json.dumps(self.rows.pop(0)) if self.rows else ""
        if sql == wa.PUSH_MARK_SQL: self.marked.append((v["u"], v["m"])); return ""
        if sql == wa.PUSH_DEL_SQL: self.deleted.append(v["s"]); return ""
        return ""


class TWorker(unittest.TestCase):
    def setUp(self): wa._PUSH["cfg"] = None; self._s = W.send; self.calls = []

    def tearDown(self): W.send = self._s

    def row(self, **k): return dict({"user_id": UID, "msg_id": 41, "body": "⚠️ تنبيه رصيد تيك توك: باقي 4.00 دولار", "sub": "lowbal", "kind": "alert", "subs": [{"id": 1, "endpoint": EP, "p256dh": UA_PUB, "auth": AUTH}, {"id": 2, "endpoint": EP + "2", "p256dh": UA_PUB, "auth": AUTH}]}, **k)

    def test_01_sends_to_all_devices_marks_and_creates_vapid_once(self):
        W.send = lambda sub, pl, pr, pu, timeout=10: (self.calls.append((sub["id"], pl)) or (201, False))
        d = PD([self.row()]); self.assertTrue(wa.process_push(d, lambda m: None))
        self.assertEqual([c[0] for c in d.cfg and self.calls], [1, 2]); self.assertEqual(self.calls[0][1]["title"], "⚠️ تنبيه رصيد"); self.assertEqual(self.calls[0][1]["url"], "/#assistant")
        self.assertEqual(d.marked, [(UID, "41")]); self.assertTrue(d.cfg["vapid_pub"]); first = dict(d.cfg)
        d.rows.append(self.row(msg_id=42)); wa.process_push(d, lambda m: None); self.assertEqual(d.cfg, first)

    def test_02_dead_subscription_deleted_and_message_still_marked(self):
        W.send = lambda sub, pl, pr, pu, timeout=10: (410, True) if sub["id"] == 1 else (500, False)
        d = PD([self.row()]); wa.process_push(d, lambda m: None); self.assertEqual(d.deleted, ["1"]); self.assertEqual(d.marked, [(UID, "41")])

    def test_03_nothing_pending_returns_false_and_sends_nothing(self):
        W.send = lambda *a, **k: self.calls.append(1) or (201, False); d = PD([])
        self.assertFalse(wa.process_push(d, lambda m: None)); self.assertEqual(self.calls, []); self.assertEqual(d.marked, [])

    def test_04_stop_title_and_body_trim(self):
        W.send = lambda sub, pl, pr, pu, timeout=10: (self.calls.append(pl) or (201, False))
        wa.process_push(PD([self.row(sub="", kind="stop", body="x " * 300)]), lambda m: None); self.assertTrue(self.calls[0]["title"].startswith("🛑")); self.assertLessEqual(len(self.calls[0]["body"]), 160)

    def test_05_only_unread_alert_and_stop_are_selected(self):
        sql = wa.PUSH_NEXT_SQL; self.assertIn("greatest(u.push_sent, u.chat_seen)", sql); self.assertIn("IN ('alert', 'stop')", sql); self.assertNotIn("'report'", sql)


if __name__ == "__main__":
    unittest.main()
