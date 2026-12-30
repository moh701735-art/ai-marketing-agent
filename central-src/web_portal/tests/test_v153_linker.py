# -*- coding: utf-8 -*-
"""v153: عامل الربط لطلب وكيل: USD/IQD معاً، سعة الوكالة، حد الوكالات، تخصيص بالقاعدة، وإعادة التفويض بأصل مسجّل فقط."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_linker import wl, Deps, TID, RID, CFG, CODE, TOKEN

RS, OWN = "bbbbbbbb-1111-2222-3333-444444444444", "cccccccc-1111-2222-3333-444444444444"


class D(Deps):
    def __init__(self, room="30|0|10", own="", other="", **k):
        Deps.__init__(self, claim="%s|%s|%s|web-demo|IQD|tiktok|%s|نور|%s" % (RID, TID, CODE, RS, OWN), **k); self.room = room; self.own = own; self.other = other; self.assigned = []
    def psql(self, sql, v=None):
        if sql == wl.RS_ROOM_SQL: self.log.append((sql, dict(v or {}))); return self.room + "\n"
        if sql == wl.RS_LINKED_SQL: return self.own
        if sql == wl.RS_OTHER_SQL: return self.other
        if sql == wl.RS_TAKE_SQL: self.taken_calls = getattr(self, "taken_calls", []) + [dict(v)]; return "1\n"
        if sql == wl.RS_ASSIGN_SQL: self.assigned.append(dict(v)); return "%d\n" % len([x for x in v["accs"].split(",") if x])
        return Deps.psql(self, sql, v)


def go(d, ids, info):
    out = []
    r = wl.process_one(d, CFG, out.append, lambda a, s, c: (TOKEN, ids), lambda t, i: info); return r, out


class T(unittest.TestCase):
    def test_01_both_currencies_assigned_with_agency_and_owner(self):
        d = D(); ids = ["70010000001", "70010000002", "70010000003"]
        go(d, ids, {ids[0]: ("A", "USD"), ids[1]: ("B", "IQD"), ids[2]: ("C", "EUR")})
        self.assertEqual(d.linked[3], ids[:2]); st, msg, res = d.finish()[0]; self.assertEqual(st, "done"); self.assertEqual(res["skipped_currency"], 1)
        self.assertEqual(d.assigned, [{"uid": OWN, "rs": RS, "ag": "نور", "accs": ",".join(ids[:2]), "only": "false"}])
        self.assertTrue(all("TOKEN" not in json.dumps(v) for s, v in d.log))

    def test_02_capacity_trims_and_limits_stop_without_linking(self):
        d = D(room="1|0|10"); ids = ["70010000001", "70010000002"]; go(d, ids, {a: ("x", "IQD") for a in ids})
        self.assertEqual(d.linked[3], ids[:1]); self.assertEqual(d.finish()[0][2]["skipped_over"], 1)
        d = D(room="30|10|10"); go(d, ids, {a: ("x", "IQD") for a in ids}); self.assertIsNone(d.linked); self.assertEqual(d.finish()[0][0], "failed"); self.assertEqual(d.assigned, [])
        d = D(room="0|1|10"); go(d, ids, {a: ("x", "IQD") for a in ids}); self.assertIsNone(d.linked); self.assertEqual(d.finish()[0][0], "failed")
        d = D(room="garbage"); go(d, ids, {a: ("x", "IQD") for a in ids}); self.assertIsNone(d.linked); self.assertEqual(d.finish()[0][0], "failed")

    def test_03_taken_by_others_never_assigned(self):
        d = D(taken="70010000001"); ids = ["70010000001", "70010000002"]; go(d, ids, {a: ("x", "USD") for a in ids})
        self.assertEqual(d.linked[3], ids[1:]); self.assertEqual(d.assigned[0]["accs"], ids[1])

    def test_04_reauthorize_only_own_origin(self):
        ids = ["70010000001", "70010000002"]
        d = D(already="2", mine="\n".join(ids), own="", other=ids[1]); d.refresh_rows = "\n".join("%s|c1|ref1|active" % a for a in ids) + "\n"; go(d, ids, {a: ("x", "IQD") for a in ids})   # v172: عند وكيل ثاني لنفس المالك = ينتقل
        self.assertEqual([f[0] for f in d.finish()], ["done"]); self.assertEqual(d.taken_calls[0]["accs"], ids[1]); self.assertEqual(d.assigned[0]["only"], "false")
        d = D(already="2", mine="\n".join(ids), own=""); d.refresh_rows = "\n".join("%s|c1|ref1|active" % a for a in ids) + "\n"; go(d, ids, {a: ("x", "IQD") for a in ids})   # v171: مربوطة عند المالك بلا وكيل = يستلمها الوكيل
        self.assertEqual([f[0] for f in d.finish()], ["done"]); self.assertTrue(d.refreshed); self.assertEqual(d.assigned[0]["only"], "false")
        d = D(already="2", mine="\n".join(ids), own="\n".join(ids)); d.refresh_rows = "\n".join("%s|c1|ref1|active" % a for a in ids) + "\n"; go(d, ids, {a: ("x", "IQD") for a in ids})
        self.assertEqual([f[0] for f in d.finish()], ["done"]); self.assertTrue(d.refreshed); self.assertEqual(d.assigned[0]["only"], "true")                                 # رسالة واحدة وتخصيص بأصل مسجّل

    def test_04b_renew_picks_up_new_accounts_in_agency(self):
        """v161: تجديد تفويض وكالة كبرت: الحسابات الجديدة غير المربوطة تنربط وتنخصّص (only=false) بحدود الغرفة؛ المربوطة عند غيره ما تنمس."""
        ids = ["70010000001", "70010000002", "70010000003", "70010000004", "70010000005"]; old, new = ids[:2], ids[2:]
        d = D(room="500|0|10", already="2", mine="\n".join(old), own="\n".join(old), taken="\n".join(old + ["70010000004"])); d.refresh_rows = "\n".join("%s|c1|ref1|active" % a for a in old) + "\n"
        go(d, ids, {a: ("x", "IQD") for a in ids}); f = d.finish()
        self.assertEqual([x[0] for x in f], ["done"]); self.assertEqual(f[0][2]["added"], 2); self.assertIn("وضفنا 2", f[0][1])
        self.assertEqual(d.linked[3], ["70010000003", "70010000005"]); self.assertEqual([a["only"] for a in d.assigned], ["true", "false"]); self.assertEqual(d.assigned[1]["accs"], "70010000003,70010000005")
        d = D(room="1|0|10", already="2", mine="\n".join(old), own="\n".join(old), taken="\n".join(old)); d.refresh_rows = "\n".join("%s|c1|ref1|active" % a for a in old) + "\n"; go(d, ids, {a: ("x", "IQD") for a in ids})
        self.assertEqual(len(d.linked[3]), 1)      # الغرفة تحدّد

    def test_05_plain_owner_claim_unchanged(self):
        d = Deps(); ids = ["70010000001", "70010000002"]; go(d, ids, {a: ("x", "USD") for a in ids});
        self.assertNotIn(wl.RS_ASSIGN_SQL, [s for s, v in d.log])


if __name__ == "__main__": unittest.main()
