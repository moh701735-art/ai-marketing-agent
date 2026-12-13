-- 129_web_tt_health.sql : (v112) «حارس تيك توك»: حالة صحة اتصال تيك توك لكل عميل + سجل مراقبة تغيّر ميزات المنصات + فحص مسبق قبل الرفع.
-- يكتبها عامل web-actions (بالمضيف، postgres) فقط؛ الموقع يقرأ عبر دالة تخص مستخدمه فقط (بلا نص خطأ المنصة الخام). فقط مخطط web. idempotent. التراجع: 129_web_tt_health_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.tt_health (
  tenant_id uuid NOT NULL,
  connection_id uuid NOT NULL,
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  state text NOT NULL CHECK (state IN ('ok','limit','auth','noperm','disabled','not_ready','error')),
  detail text,
  checked_at timestamptz NOT NULL DEFAULT now(),
  changed_at timestamptz NOT NULL DEFAULT now(),
  alerted_at timestamptz,
  PRIMARY KEY (tenant_id, connection_id, ad_account));
CREATE TABLE IF NOT EXISTS web.feature_audit (
  id bigserial PRIMARY KEY,
  tenant_id uuid NOT NULL,
  feature text NOT NULL,
  old_val text,
  new_val text,
  source text NOT NULL,
  at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_feature_audit_tenant_idx ON web.feature_audit (tenant_id, at DESC);
REVOKE ALL ON web.tt_health, web.feature_audit FROM PUBLIC;
REVOKE ALL ON SEQUENCE web.feature_audit_id_seq FROM PUBLIC;

-- فحص مسبق قبل «تأكيد وارفع» (قراءة فقط): يرجّع state للحساب التيك توكي لمستخدمه فقط. القيم: ok | disabled | not_ready | auth | noperm | limit.
-- ميزات/حالة العميل من api.readiness_facts (RLS على core.tenants تمنع القراءة المباشرة)، وصحة الحساب من آخر فحص للحارس (يُعتمد فقط لو عمره < 3 ساعات؛ غير هيك يُتجاهل: ما نمنع على بيانات قديمة). limit = تحذير فقط (مو منع).
CREATE OR REPLACE FUNCTION web.tt_preflight(p_user uuid, p_acct text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_facts jsonb; v_tid uuid; v_h web.tt_health%ROWTYPE;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RETURN NULL; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN NULL; END IF;
  v_facts := api.readiness_facts(v_ctx);
  IF coalesce(v_facts->'features'->>'tiktok', 'true') = 'false' THEN RETURN jsonb_build_object('state', 'disabled'); END IF;
  IF coalesce(v_facts->>'status', '') <> 'READY' THEN RETURN jsonb_build_object('state', 'not_ready'); END IF;
  SELECT * INTO v_h FROM web.tt_health h WHERE h.tenant_id = v_tid AND h.ad_account = btrim(coalesce(p_acct, '')) AND h.checked_at > now() - interval '3 hours' ORDER BY h.checked_at DESC LIMIT 1;
  IF FOUND AND v_h.state IN ('auth', 'noperm', 'limit') THEN RETURN jsonb_build_object('state', v_h.state); END IF;
  RETURN jsonb_build_object('state', 'ok');
END $$;
ALTER FUNCTION web.tt_preflight(uuid, text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.tt_preflight(uuid, text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.tt_preflight(uuid, text) TO web_rt;
