# -*- coding: utf-8 -*-
"""v120: مزوّد واتساب الرسمي (Cloud API): شكل الطلب (قالب)، تسطيح المتغير، قالب رمز التحقق، اختيار المزوّد، ترجمة أخطاء ميتا، السر ما يتسرّب، وما نعلن نجاح بدون معرّف رسالة."""
import io, json, os, sys, tempfile, unittest, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from actions import wa_gateway as g

TOK = "EAAGsecretTOKEN0123456789abcdef"


def env(extra="", base="WA_PROVIDER=cloud\nWA_CLOUD_TOKEN=%s\nWA_CLOUD_PHONE_ID=123456789012345\nWA_CLOUD_TPL=report_alert\n" % TOK):
    d = tempfile.mkdtemp(); p = os.path.join(d, "wa.env"); open(p, "w").write(base + extra); return p


class Resp:
    def __init__(self, status, body): self.status, self._b = status, body
    def read(self): return self._b
    def __enter__(self): return self
    def __exit__(self, *a): return False


def fake(status=200, body=None, http=None, calls=None):
    def op(req, timeout=20):
        if calls is not None: calls.append((req.full_url, {k.lower(): v for k, v in req.header_items()}, json.loads(req.data.decode("utf-8"))))
        if http: raise urllib.error.HTTPError(req.full_url, http[0], "x", {}, io.BytesIO(json.dumps(http[1]).encode()))
        return Resp(status, json.dumps(body if body is not None else {"messaging_product": "whatsapp", "messages": [{"id": "wamid.ABC"}]}).encode())
    return op


class T(unittest.TestCase):
    def test_01_report_goes_as_template_with_flattened_single_variable(self):
        p = env(); calls = []
        self.assertEqual((g.provider(p), g.configured(p)), ("cloud", True))
        self.assertTrue(g.send_text("07701234567", "تقرير اليوم\n\nصرف: 10$   رسائل: 5\n— الموقع", path=p, urlopen=fake(calls=calls)))
        (url, hdr, body), = calls
        self.assertEqual(url, "https://graph.facebook.com/v21.0/123456789012345/messages"); self.assertEqual(hdr["authorization"], "Bearer " + TOK)
        self.assertEqual((body["messaging_product"], body["to"], body["type"]), ("whatsapp", "9647701234567", "template"))
        t = body["template"]; self.assertEqual((t["name"], t["language"]["code"]), ("report_alert", "ar"))
        (c,) = t["components"]; v = c["parameters"][0]["text"]; self.assertEqual(c["type"], "body"); self.assertEqual(v, "تقرير اليوم | صرف: 10$ رسائل: 5 | — الموقع"); self.assertNotIn("\n", v)
        self.assertLessEqual(len(g.flat("x" * 5000)), 1000)

    def test_02_verification_code_uses_auth_template_with_button(self):
        txt = "رمز التحقق من الموقع: %s\nصالح 10 دقايق. لا تشاركه مع أحد." % "482913"; self.assertTrue(g.CODE_RE.match(txt))      # نفس نص process_wa
        calls = []; g.send_text("07701234567", txt, path=env("WA_CLOUD_TPL_CODE=verify_code\n"), urlopen=fake(calls=calls)); t = calls[0][2]["template"]
        self.assertEqual(t["name"], "verify_code"); self.assertEqual(t["components"][0]["parameters"][0]["text"], "482913")
        self.assertEqual((t["components"][1]["type"], t["components"][1]["sub_type"], t["components"][1]["parameters"][0]["text"]), ("button", "url", "482913"))
        calls.clear(); g.send_text("07701234567", txt, path=env("WA_CLOUD_CODE_BTN=0\n"), urlopen=fake(calls=calls)); self.assertEqual(len(calls[0][2]["template"]["components"]), 1)      # بدون زر لقوالب بلا زر

    def test_03_provider_selection_and_validation(self):
        for bad in ("WA_CLOUD_PHONE_ID=abc\n", "WA_CLOUD_TPL=Bad Name\n", "WA_CLOUD_LANG=arabic\n"):
            d = {k: v for k, v in (l.split("=", 1) for l in (env.__defaults__[0] + bad).splitlines())}; self.assertFalse(g.cloud_ok(d), bad)
        p = env(base="WA_PROVIDER=cloud\nWA_CLOUD_TOKEN=%s\nWA_CLOUD_TPL=report_alert\n" % TOK); self.assertIsNone(g.provider(p))              # بلا Phone ID = غير مفعّل بصدق
        with self.assertRaises(g.WaError): g.send_text("07701234567", "hi", path=p, urlopen=fake())
        auto = env(base="WA_CLOUD_TOKEN=%s\nWA_CLOUD_PHONE_ID=123456789012345\nWA_CLOUD_TPL=report_alert\n" % TOK); self.assertEqual(g.provider(auto), "cloud")      # بلا WA_PROVIDER وبلا غيره
        both = env(extra="WHAPI_TOKEN=whapi_token_0123456789\n", base="WA_CLOUD_TOKEN=%s\nWA_CLOUD_PHONE_ID=123456789012345\nWA_CLOUD_TPL=report_alert\n" % TOK); self.assertEqual(g.provider(both), "whapi")      # القدامى يغلبون عند غياب اختيار صريح (ما يتغيّر سلوك أحد)
        pb = env(extra="WHAPI_TOKEN=whapi_token_0123456789\n"); self.assertEqual(g.provider(pb), "cloud")                                       # الاختيار الصريح

    def test_04_meta_errors_are_translated_and_never_leak_token(self):
        p = env()
        for code, frag in ((131047, "نافذة 24"), (132001, "غير موجود أو غير معتمد"), (131026, "ما عنده واتساب"), (190, "install-wa")):
            with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=fake(http=(400, {"error": {"message": "x " + TOK, "code": code}})))
            self.assertIn(frag, str(e.exception)); self.assertNotIn(TOK, str(e.exception))
        with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=fake(http=(500, {"error": {"message": "boom " + TOK, "code": 1}})))
        self.assertNotIn(TOK, str(e.exception)); self.assertIn("http 500", str(e.exception))
        def boom(req, timeout=20): raise OSError("net " + TOK)
        with self.assertRaises(g.WaError) as e: g.send_text("07701234567", "hi", path=p, urlopen=boom)
        self.assertNotIn(TOK, str(e.exception))

    def test_05_no_message_id_is_not_success(self):
        p = env()
        for body in ({}, {"messages": []}, {"messages": [{}]}, {"error": {"message": "no"}}):
            with self.assertRaises(g.WaError): g.send_text("07701234567", "hi", path=p, urlopen=fake(body=body))
        for bad in (("0770", "hi"), ("07701234567", "")):
            with self.assertRaises(g.WaError): g.send_text(bad[0], bad[1], path=p, urlopen=fake())

    def test_06_other_providers_unchanged(self):
        p = env(base="WA_PROVIDER=whapi\nWHAPI_TOKEN=whapi_token_0123456789\n"); calls = []
        g.send_text("07701234567", "مرحبا", path=p, urlopen=fake(body={"sent": True}, calls=calls)); self.assertEqual(calls[0][0], "https://gate.whapi.cloud/messages/text"); self.assertEqual(calls[0][2], {"to": "9647701234567", "body": "مرحبا"})

    def test_07_web_actions_scrubs_cloud_token_and_code_text_matches(self):
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "actions", "web_actions.py"), encoding="utf-8").read()
        self.assertIn('wcfg.get("WA_CLOUD_TOKEN", "")', src); self.assertIn("رمز التحقق من الموقع: %s\\nصالح 10 دقايق", src)


if __name__ == "__main__": unittest.main()
