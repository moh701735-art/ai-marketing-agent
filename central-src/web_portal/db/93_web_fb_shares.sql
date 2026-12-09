-- 93_web_fb_shares.sql : ربط فيسبوك «بالمشاركة» (بدون تسجيل دخول ولا تطبيق مطوّر للعميل). العميل يشارك حسابه الإعلاني (وصفحته) مع حساب فيسبوك الإدارة (مسؤول)، ثم يكتب رقم الحساب (وأرقام الصفحات) بالموقع.
-- الموقع (المكشوف) يكتب الطلب فقط؛ عامل web-linker (بالمضيف) يتحقق عبر توكن الإدارة (مخزّن بملف 600 مو بالقاعدة)، ثم الطلب ينتظر موافقة المالك (حماية: بدونها أي عميل يقدر يطلب رقم حساب عميل ثاني مشارك مع الإدارة)،
-- وبعد الموافقة العامل يربط الحساب بالعميل نفسه بنفس مسار الربط الحالي (توكن بخزنة العميل + core.ad_accounts + core.pages). فقط مخطط web. يُطبَّق بعد 81. التراجع: 93_web_fb_shares_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.fb_shares (
  share_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  account_id text NOT NULL CHECK (account_id ~ '^act_[0-9]{5,25}$'),
  page_ids text[] NOT NULL DEFAULT '{}' CHECK (cardinality(page_ids) <= 5),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','checking','awaiting','approved','linking','done','failed','rejected','expired')),
  message text,
  result jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_fb_shares_user_idx ON web.fb_shares (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS web_fb_shares_queue_idx ON web.fb_shares (status, created_at) WHERE status IN ('pending','checking','approved','linking');
REVOKE ALL ON web.fb_shares FROM PUBLIC;

-- طلب ربط جديد. طلب فعّال واحد لكل مستخدم، 5 طلبات/ساعة.
CREATE OR REPLACE FUNCTION web.share_begin(p_user uuid, p_account text, p_pages text[]) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_acct text := lower(regexp_replace(btrim(coalesce(p_account, '')), '\s+', '', 'g')); v_pages text[]; v_id uuid; x text;
BEGIN
  SELECT tenant_id INTO v_tid FROM web.users WHERE user_id = p_user AND status = 'active' AND (trial_ends_at IS NULL OR trial_ends_at > now());
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF v_acct ~ '^[0-9]{5,25}$' THEN v_acct := 'act_' || v_acct; END IF;
  IF v_acct !~ '^act_[0-9]{5,25}$' THEN RAISE EXCEPTION 'bad_account' USING ERRCODE = '22023'; END IF;
  v_pages := ARRAY(SELECT DISTINCT btrim(y) FROM unnest(coalesce(p_pages, '{}')) y WHERE btrim(y) <> '');
  IF cardinality(v_pages) > 5 THEN RAISE EXCEPTION 'bad_pages' USING ERRCODE = '22023'; END IF;
  FOREACH x IN ARRAY v_pages LOOP IF x !~ '^[0-9]{5,25}$' THEN RAISE EXCEPTION 'bad_pages' USING ERRCODE = '22023'; END IF; END LOOP;
  IF EXISTS (SELECT 1 FROM web.fb_shares WHERE user_id = p_user AND status IN ('pending','checking','awaiting','approved','linking') AND created_at > now() - interval '7 days') THEN RAISE EXCEPTION 'share_in_progress' USING ERRCODE = '55000'; END IF;
  IF (SELECT count(*) FROM web.fb_shares WHERE user_id = p_user AND created_at > now() - interval '1 hour') >= 5 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.fb_shares (user_id, tenant_id, account_id, page_ids) VALUES (p_user, v_tid, v_acct, v_pages) RETURNING share_id INTO v_id;
  RETURN jsonb_build_object('share_id', v_id);
END $$;

-- آخر طلب للمستخدم نفسه فقط.
CREATE OR REPLACE FUNCTION web.share_status(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('share_id', s.share_id, 'status', s.status, 'message', s.message, 'result', s.result, 'account', s.account_id, 'pages', to_jsonb(s.page_ids), 'created_at', s.created_at)
  FROM web.fb_shares s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active' WHERE s.user_id = p_user ORDER BY s.created_at DESC LIMIT 1 $$;

-- العميل يلغي طلبه (غلط برقم الحساب مثلاً) لو لسا ما انربط.
CREATE OR REPLACE FUNCTION web.share_cancel(p_user uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  WITH u AS (UPDATE web.fb_shares SET status = 'expired', message = 'انلغى منك.', updated_at = now() WHERE user_id = p_user AND status IN ('pending','awaiting') RETURNING 1) SELECT count(*)::int FROM u $$;

-- v101: «تحقق الآن» — العميل يطلب إعادة فحص فورية لطلب ينتظر المشاركة (بدل انتظار دورة الدقيقتين). يقدّم موعد آخر فحص فقط (عامل web-linker هو اللي يفحص ويقرر)، مرة واحدة لكل دورة فحص.
CREATE OR REPLACE FUNCTION web.share_recheck(p_user uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  WITH u AS (UPDATE web.fb_shares SET updated_at = now() - interval '3 minutes' WHERE user_id = p_user AND status = 'awaiting' AND coalesce(result @> '{"invite": true}'::jsonb, false) AND updated_at > now() - interval '3 minutes' RETURNING 1) SELECT count(*)::int FROM u $$;

ALTER FUNCTION web.share_begin(uuid, text, text[]) OWNER TO app_owner;
ALTER FUNCTION web.share_recheck(uuid) OWNER TO app_owner;
ALTER FUNCTION web.share_status(uuid) OWNER TO app_owner;
ALTER FUNCTION web.share_cancel(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.share_begin(uuid, text, text[]), web.share_status(uuid), web.share_cancel(uuid), web.share_recheck(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.share_begin(uuid, text, text[]), web.share_status(uuid), web.share_cancel(uuid), web.share_recheck(uuid) TO web_rt;
-- العامل والمالك (موافقة/رفض) يعدّلون الجدول بصلاحية postgres (docker exec).
