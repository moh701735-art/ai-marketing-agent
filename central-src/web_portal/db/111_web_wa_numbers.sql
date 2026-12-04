-- 111 (v62): WhatsApp Number Manager — إدارة أرقام واتساب لكل حساب إعلاني (تيك توك).
-- مبدأ الصدق: «محفوظ بالموقع» ≠ «مربوط بتيك توك». الحالة تتحدّد بقراءة حية (tiktok.read_message_event_set) يسجّلها عامل المضيف فقط؛ الموقع ما يدّعي ربطاً.
-- الحد الافتراضي 30 رقم لكل حساب إعلاني هو حد إدارة داخلي (قابل للتعديل)، مو حد تيك توك. الميزة مطفية افتراضياً (Feature Flag). لا تغيير بأي جدول/دالة موجودة.
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.wa_cfg (
  id boolean PRIMARY KEY DEFAULT true CHECK (id),
  enabled boolean NOT NULL DEFAULT false,
  max_p1 int NOT NULL DEFAULT 30 CHECK (max_p1 BETWEEN 0 AND 200), max_p2 int NOT NULL DEFAULT 30 CHECK (max_p2 BETWEEN 0 AND 200),
  max_p3 int NOT NULL DEFAULT 30 CHECK (max_p3 BETWEEN 0 AND 200), max_none int NOT NULL DEFAULT 30 CHECK (max_none BETWEEN 0 AND 200));
ALTER TABLE web.wa_cfg ADD COLUMN IF NOT EXISTS camp_p1 boolean NOT NULL DEFAULT true, ADD COLUMN IF NOT EXISTS camp_p2 boolean NOT NULL DEFAULT true, ADD COLUMN IF NOT EXISTS camp_p3 boolean NOT NULL DEFAULT true, ADD COLUMN IF NOT EXISTS camp_none boolean NOT NULL DEFAULT true,
  ADD COLUMN IF NOT EXISTS acc_p1 int NOT NULL DEFAULT 50 CHECK (acc_p1 BETWEEN 0 AND 200), ADD COLUMN IF NOT EXISTS acc_p2 int NOT NULL DEFAULT 50 CHECK (acc_p2 BETWEEN 0 AND 200),
  ADD COLUMN IF NOT EXISTS acc_p3 int NOT NULL DEFAULT 50 CHECK (acc_p3 BETWEEN 0 AND 200), ADD COLUMN IF NOT EXISTS acc_none int NOT NULL DEFAULT 50 CHECK (acc_none BETWEEN 0 AND 200);
INSERT INTO web.wa_cfg (id) VALUES (true) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS web.wa_numbers (
  num_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
  phone text NOT NULL CHECK (phone ~ '^\+[1-9][0-9]{7,14}$'),
  phone_local text CHECK (phone_local IS NULL OR phone_local ~ '^07[3-9][0-9]{8}$'),
  country_code text NOT NULL CHECK (country_code ~ '^\+[0-9]{1,4}$'),
  country text NOT NULL DEFAULT '' CHECK (char_length(country) <= 40),
  status text NOT NULL DEFAULT 'saved' CHECK (status IN ('saved', 'checking', 'linked', 'not_linked', 'unsupported', 'check_failed')),
  status_detail text NOT NULL DEFAULT '' CHECK (char_length(status_detail) <= 200),
  enabled boolean NOT NULL DEFAULT true,
  note text NOT NULL DEFAULT '' CHECK (char_length(note) <= 200),
  check_state text NOT NULL DEFAULT 'idle' CHECK (check_state IN ('idle', 'requested', 'running')),
  check_requested_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  checked_at timestamptz,
  deleted_at timestamptz);
CREATE UNIQUE INDEX IF NOT EXISTS wa_numbers_uniq ON web.wa_numbers (user_id, ad_account, phone) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS wa_numbers_user_idx ON web.wa_numbers (user_id, created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS wa_numbers_check_idx ON web.wa_numbers (check_state) WHERE check_state <> 'idle';
REVOKE ALL ON web.wa_cfg, web.wa_numbers FROM PUBLIC;

-- الحد حسب الباقة (قابل للتعديل من ctl): 0 = الباقة ما تستعمل الميزة
CREATE OR REPLACE FUNCTION web.wa_max(p_user uuid) RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE web.plan_tier(p_user) WHEN 'p1' THEN c.max_p1 WHEN 'p2' THEN c.max_p2 WHEN 'p3' THEN c.max_p3 ELSE c.max_none END FROM web.wa_cfg c WHERE c.id $$;

-- صلاحية استخدام واتساب بالحملات + عدد الحسابات الإعلانية المسموح حسب الباقة (قابلة للتعديل من ctl)
CREATE OR REPLACE FUNCTION web.wa_camp(p_user uuid) RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE web.plan_tier(p_user) WHEN 'p1' THEN c.camp_p1 WHEN 'p2' THEN c.camp_p2 WHEN 'p3' THEN c.camp_p3 ELSE c.camp_none END FROM web.wa_cfg c WHERE c.id $$;
CREATE OR REPLACE FUNCTION web.wa_acc(p_user uuid) RETURNS int LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE web.plan_tier(p_user) WHEN 'p1' THEN c.acc_p1 WHEN 'p2' THEN c.acc_p2 WHEN 'p3' THEN c.acc_p3 ELSE c.acc_none END FROM web.wa_cfg c WHERE c.id $$;

CREATE OR REPLACE FUNCTION web.wa_info(p_user uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_user AND status = 'active') THEN RETURN NULL; END IF;
  RETURN jsonb_build_object('enabled', (SELECT enabled FROM web.wa_cfg WHERE id), 'max', web.wa_max(p_user), 'campaigns', web.wa_camp(p_user), 'accounts', web.wa_acc(p_user), 'used', (SELECT count(*) FROM web.wa_numbers WHERE user_id = p_user AND deleted_at IS NULL));
END $$;

CREATE OR REPLACE FUNCTION web.wa_num_list(p_user uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_user AND status = 'active') THEN RETURN NULL; END IF;
  RETURN coalesce((SELECT jsonb_agg(jsonb_build_object('id', n.num_id, 'name', n.name, 'phone', n.phone, 'country_code', n.country_code, 'country', n.country, 'ad_account', n.ad_account,
      'status', n.status, 'detail', n.status_detail, 'enabled', n.enabled, 'note', n.note, 'created_at', n.created_at, 'checked_at', n.checked_at, 'checking', n.check_state <> 'idle',
      'campaigns', (SELECT count(*) FROM web.actions a WHERE a.tenant_id = n.tenant_id AND a.kind = 'tiktok_launch' AND a.status = 'done' AND a.ad_account = n.ad_account AND n.phone_local IS NOT NULL AND a.params->>'whatsapp_number' = n.phone_local))
      ORDER BY n.created_at DESC) FROM web.wa_numbers n WHERE n.user_id = p_user AND n.deleted_at IS NULL), '[]'::jsonb);
END $$;

-- إضافة رقم (الصيغة الدولية تُطبَّع بالخدمة؛ هنا نتحقق ونطبّق الحد/الباقة/ملكية الحساب). الرقم يدخل بحالة «checking» وينطلب فحصه فوراً.
CREATE OR REPLACE FUNCTION web.wa_num_add(p_user uuid, p_acct text, p_name text, p_phone text, p_cc text, p_country text, p_local text, p_note text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE u web.users%ROWTYPE; v_id uuid; v_max int;
BEGIN
  SELECT * INTO u FROM web.users WHERE user_id = p_user AND status = 'active';
  IF NOT FOUND THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF NOT (SELECT enabled FROM web.wa_cfg WHERE id) THEN RAISE EXCEPTION 'feature_off' USING ERRCODE = '42501'; END IF;
  v_max := web.wa_max(p_user);
  IF v_max <= 0 THEN RAISE EXCEPTION 'plan_locked' USING ERRCODE = '54000'; END IF;
  IF p_name IS NULL OR char_length(btrim(p_name)) NOT BETWEEN 1 AND 60 THEN RAISE EXCEPTION 'bad_name' USING ERRCODE = '22023'; END IF;
  IF p_phone IS NULL OR p_phone !~ '^\+[1-9][0-9]{7,14}$' THEN RAISE EXCEPTION 'bad_phone' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_acct AND a.enabled) THEN RAISE EXCEPTION 'bad_account' USING ERRCODE = '22023'; END IF;
  PERFORM 1 FROM web.users WHERE user_id = p_user FOR UPDATE;                                         -- يمنع تجاوز الحد بطلبين متزامنين
  IF (SELECT count(*) FROM web.wa_numbers WHERE user_id = p_user AND ad_account = p_acct AND deleted_at IS NULL) >= v_max THEN RAISE EXCEPTION 'limit_reached' USING ERRCODE = '54000'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.wa_numbers WHERE user_id = p_user AND ad_account = p_acct AND deleted_at IS NULL)
     AND (SELECT count(DISTINCT ad_account) FROM web.wa_numbers WHERE user_id = p_user AND deleted_at IS NULL) >= web.wa_acc(p_user) THEN RAISE EXCEPTION 'accounts_limit' USING ERRCODE = '54000'; END IF;
  IF EXISTS (SELECT 1 FROM web.wa_numbers WHERE user_id = p_user AND ad_account = p_acct AND phone = p_phone AND deleted_at IS NULL) THEN RAISE EXCEPTION 'duplicate' USING ERRCODE = '23505'; END IF;
  INSERT INTO web.wa_numbers (user_id, tenant_id, ad_account, name, phone, phone_local, country_code, country, note, status, check_state, check_requested_at)
  VALUES (p_user, u.tenant_id, p_acct, btrim(p_name), p_phone, nullif(p_local, ''), p_cc, left(coalesce(p_country, ''), 40), left(btrim(coalesce(p_note, '')), 200), 'checking', 'requested', now()) RETURNING num_id INTO v_id;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION web.wa_num_edit(p_user uuid, p_id uuid, p_name text, p_note text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF p_name IS NULL OR char_length(btrim(p_name)) NOT BETWEEN 1 AND 60 THEN RAISE EXCEPTION 'bad_name' USING ERRCODE = '22023'; END IF;
  UPDATE web.wa_numbers SET name = btrim(p_name), note = left(btrim(coalesce(p_note, '')), 200) WHERE num_id = p_id AND user_id = p_user AND deleted_at IS NULL; GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1;
END $$;

CREATE OR REPLACE FUNCTION web.wa_num_enable(p_user uuid, p_id uuid, p_on boolean) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN UPDATE web.wa_numbers SET enabled = coalesce(p_on, true) WHERE num_id = p_id AND user_id = p_user AND deleted_at IS NULL; GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1; END $$;

CREATE OR REPLACE FUNCTION web.wa_num_delete(p_user uuid, p_id uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN UPDATE web.wa_numbers SET deleted_at = now(), enabled = false, check_state = 'idle' WHERE num_id = p_id AND user_id = p_user AND deleted_at IS NULL; GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1; END $$;

-- إعادة فحص: ما تتكرر لو الفحص شغّال أو انطلب قبل أقل من 30 ثانية (نفس الربط ما يتكرر)
CREATE OR REPLACE FUNCTION web.wa_num_recheck(p_user uuid, p_id uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  UPDATE web.wa_numbers SET check_state = 'requested', check_requested_at = now(), status = CASE WHEN status = 'linked' THEN status ELSE 'checking' END
   WHERE num_id = p_id AND user_id = p_user AND deleted_at IS NULL AND check_state = 'idle' AND (checked_at IS NULL OR checked_at < now() - interval '30 seconds'); GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1;
END $$;

-- أرقام صالحة للاختيار بنموذج الحملة: مربوطة فعلاً بتيك توك + مفعّلة + نفس الحساب + بصيغة محلية يقبلها مسار الرفع الحالي
CREATE OR REPLACE FUNCTION web.wa_eligible(p_user uuid, p_acct text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_user AND status = 'active') OR NOT (SELECT enabled FROM web.wa_cfg WHERE id) OR web.wa_max(p_user) <= 0 OR NOT web.wa_camp(p_user) THEN RETURN '[]'::jsonb; END IF;
  RETURN coalesce((SELECT jsonb_agg(jsonb_build_object('id', n.num_id, 'name', n.name, 'phone', n.phone) ORDER BY n.name) FROM web.wa_numbers n
    WHERE n.user_id = p_user AND n.ad_account = p_acct AND n.deleted_at IS NULL AND n.enabled AND n.status = 'linked' AND n.phone_local IS NOT NULL), '[]'::jsonb);
END $$;

-- تحويل اختيار المستخدم لرقم محلي للرفع (مع إعادة تحقق كاملة بالخادم؛ ما نصدّق النموذج)
CREATE OR REPLACE FUNCTION web.wa_pick(p_user uuid, p_id uuid, p_acct text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n web.wa_numbers%ROWTYPE;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_user AND status = 'active') THEN RETURN jsonb_build_object('ok', false, 'reason', 'forbidden'); END IF;
  IF NOT (SELECT enabled FROM web.wa_cfg WHERE id) OR web.wa_max(p_user) <= 0 THEN RETURN jsonb_build_object('ok', false, 'reason', 'feature_off'); END IF;
  IF NOT web.wa_camp(p_user) THEN RETURN jsonb_build_object('ok', false, 'reason', 'plan_campaigns'); END IF;
  SELECT * INTO n FROM web.wa_numbers WHERE num_id = p_id AND user_id = p_user AND deleted_at IS NULL;
  IF NOT FOUND THEN RETURN jsonb_build_object('ok', false, 'reason', 'not_found'); END IF;
  IF n.ad_account <> p_acct THEN RETURN jsonb_build_object('ok', false, 'reason', 'account_mismatch'); END IF;
  IF NOT n.enabled THEN RETURN jsonb_build_object('ok', false, 'reason', 'disabled'); END IF;
  IF n.status <> 'linked' THEN RETURN jsonb_build_object('ok', false, 'reason', 'not_linked'); END IF;
  IF n.phone_local IS NULL THEN RETURN jsonb_build_object('ok', false, 'reason', 'unsupported_country'); END IF;
  RETURN jsonb_build_object('ok', true, 'phone_local', n.phone_local);
END $$;

-- ===== عامل المضيف فقط (بلا GRANT لـweb_rt): طابور الفحص وتسجيل النتيجة =====
CREATE OR REPLACE FUNCTION web.wa_checks_claim(p_n int) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v jsonb;
BEGIN
  UPDATE web.wa_numbers SET check_state = 'requested' WHERE check_state = 'running' AND check_requested_at < now() - interval '10 minutes';
  -- إعادة فحص تلقائية للأرقام «غير مربوطة» (مفعّلة، أضيفت قبل أقل من ساعتين) كل 15 دقيقة: تصير «مربوط» لحالها بعد ما يربطها المالك بتيك توك
  UPDATE web.wa_numbers SET check_state = 'requested', check_requested_at = now() WHERE status = 'not_linked' AND check_state = 'idle' AND deleted_at IS NULL AND enabled
     AND created_at > now() - interval '2 hours' AND (checked_at IS NULL OR checked_at < now() - interval '15 minutes');
  WITH c AS (SELECT num_id FROM web.wa_numbers WHERE check_state = 'requested' AND deleted_at IS NULL ORDER BY check_requested_at LIMIT greatest(1, least(p_n, 20)) FOR UPDATE SKIP LOCKED),
       u AS (UPDATE web.wa_numbers n SET check_state = 'running' FROM c WHERE n.num_id = c.num_id RETURNING n.num_id, n.user_id, n.tenant_id, n.ad_account, n.phone)
  SELECT coalesce(jsonb_agg(jsonb_build_object('num_id', u.num_id, 'user_id', u.user_id, 'tenant_id', u.tenant_id, 'ad_account', u.ad_account, 'phone', u.phone)), '[]'::jsonb) INTO v FROM u;
  RETURN v;
END $$;

CREATE OR REPLACE FUNCTION web.wa_check_apply(p_num uuid, p_status text, p_detail text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF p_status NOT IN ('linked', 'not_linked', 'unsupported', 'check_failed') THEN RAISE EXCEPTION 'bad_status' USING ERRCODE = '22023'; END IF;
  UPDATE web.wa_numbers SET status = p_status, status_detail = left(coalesce(p_detail, ''), 200), checked_at = now(), check_state = 'idle' WHERE num_id = p_num AND deleted_at IS NULL; GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1;
END $$;

-- ===== لوحة الإدارة: عدّادات فقط (ما تكشف أرقاماً ولا أسراراً) =====
CREATE OR REPLACE FUNCTION web.wa_admin_overview(p_admin uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users WHERE user_id = p_admin AND is_admin AND status = 'active') THEN RETURN NULL; END IF;
  RETURN jsonb_build_object('enabled', (SELECT enabled FROM web.wa_cfg WHERE id),
    'max', (SELECT jsonb_build_object('p1', max_p1, 'p2', max_p2, 'p3', max_p3, 'none', max_none) FROM web.wa_cfg WHERE id),
    'total', (SELECT count(*) FROM web.wa_numbers WHERE deleted_at IS NULL),
    'by_status', coalesce((SELECT jsonb_object_agg(status, c) FROM (SELECT status, count(*) c FROM web.wa_numbers WHERE deleted_at IS NULL GROUP BY 1) s), '{}'::jsonb),
    'per_account', coalesce((SELECT jsonb_agg(jsonb_build_object('acct', ad_account, 'n', c, 'linked', l)) FROM (SELECT ad_account, count(*) c, count(*) FILTER (WHERE status = 'linked') l FROM web.wa_numbers WHERE deleted_at IS NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 20) p), '[]'::jsonb),
    'camp', (SELECT jsonb_build_object('p1', camp_p1, 'p2', camp_p2, 'p3', camp_p3, 'none', camp_none) FROM web.wa_cfg WHERE id),
    'acc', (SELECT jsonb_build_object('p1', acc_p1, 'p2', acc_p2, 'p3', acc_p3, 'none', acc_none) FROM web.wa_cfg WHERE id),
    'review_list', coalesce((SELECT jsonb_agg(jsonb_build_object('acct', ad_account, 'failed', f, 'unsupported', u)) FROM (SELECT ad_account, count(*) FILTER (WHERE status = 'check_failed') f, count(*) FILTER (WHERE status = 'unsupported') u FROM web.wa_numbers WHERE deleted_at IS NULL AND status IN ('check_failed', 'unsupported') GROUP BY 1 ORDER BY 2 DESC, 3 DESC LIMIT 20) r), '[]'::jsonb),
    'errors', coalesce((SELECT jsonb_agg(jsonb_build_object('detail', d, 'n', n)) FROM (SELECT status_detail d, count(*) n FROM web.wa_numbers WHERE deleted_at IS NULL AND status IN ('check_failed', 'unsupported') AND status_detail <> '' GROUP BY 1 ORDER BY 2 DESC LIMIT 5) e), '[]'::jsonb),
    'review', (SELECT count(DISTINCT ad_account) FROM web.wa_numbers WHERE deleted_at IS NULL AND status IN ('check_failed', 'unsupported')),
    'campaigns_wa', (SELECT count(*) FROM web.actions WHERE kind = 'tiktok_launch' AND status = 'done' AND params ? 'whatsapp_number'));
END $$;

ALTER FUNCTION web.wa_max(uuid) OWNER TO app_owner; ALTER FUNCTION web.wa_camp(uuid) OWNER TO app_owner; ALTER FUNCTION web.wa_acc(uuid) OWNER TO app_owner; ALTER FUNCTION web.wa_info(uuid) OWNER TO app_owner; ALTER FUNCTION web.wa_num_list(uuid) OWNER TO app_owner;
ALTER FUNCTION web.wa_num_add(uuid, text, text, text, text, text, text, text) OWNER TO app_owner; ALTER FUNCTION web.wa_num_edit(uuid, uuid, text, text) OWNER TO app_owner;
ALTER FUNCTION web.wa_num_enable(uuid, uuid, boolean) OWNER TO app_owner; ALTER FUNCTION web.wa_num_delete(uuid, uuid) OWNER TO app_owner; ALTER FUNCTION web.wa_num_recheck(uuid, uuid) OWNER TO app_owner;
ALTER FUNCTION web.wa_eligible(uuid, text) OWNER TO app_owner; ALTER FUNCTION web.wa_pick(uuid, uuid, text) OWNER TO app_owner; ALTER FUNCTION web.wa_checks_claim(int) OWNER TO app_owner;
ALTER FUNCTION web.wa_check_apply(uuid, text, text) OWNER TO app_owner; ALTER FUNCTION web.wa_admin_overview(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.wa_max(uuid), web.wa_camp(uuid), web.wa_acc(uuid), web.wa_info(uuid), web.wa_num_list(uuid), web.wa_num_add(uuid, text, text, text, text, text, text, text), web.wa_num_edit(uuid, uuid, text, text), web.wa_num_enable(uuid, uuid, boolean),
  web.wa_num_delete(uuid, uuid), web.wa_num_recheck(uuid, uuid), web.wa_eligible(uuid, text), web.wa_pick(uuid, uuid, text), web.wa_checks_claim(int), web.wa_check_apply(uuid, text, text), web.wa_admin_overview(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.wa_info(uuid), web.wa_num_list(uuid), web.wa_num_add(uuid, text, text, text, text, text, text, text), web.wa_num_edit(uuid, uuid, text, text), web.wa_num_enable(uuid, uuid, boolean),
  web.wa_num_delete(uuid, uuid), web.wa_num_recheck(uuid, uuid), web.wa_eligible(uuid, text), web.wa_pick(uuid, uuid, text), web.wa_admin_overview(uuid) TO web_rt;
