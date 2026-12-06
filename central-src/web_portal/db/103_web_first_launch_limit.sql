-- 103_web_first_launch_limit.sql : (v53) إلغاء تجربة الـ3 أيام ← «حملة أولى فقط» ثم اشتراك. ملف جديد؛ الهجرات القديمة ما تتغيّر ويُعاد تطبيقها قبله (يُطبَّق آخراً دائماً).
--  1) حد الحملة الأولى: حساب تجربة (features.trial=true) يرفع حملة وحدة فقط؛ المحاولة الثانية ترفض بخطأ trial_limit (إنشاء مسودة أو تأكيد).
--     الإيقاف/التشغيل (campaign_status) والحارس ما يتأثرون (أمان فلوس). المشترك (بدون trial) بلا حد.
--  2) web.launch_quota: {limited, used, max} لصفحات الموقع.
--  3) web.signup_create: بدون سقف «تجارب فعّالة بتاريخ انتهاء» (ما عاد في تاريخ انتهاء)؛ بدله سقف 150 تسجيل بآخر 24 ساعة (حماية من السبام).
--  4) web.fb_pages: يرجّع مع كل صفحة ig (هل لها إنستغرام مربوط) لخيار «فيسبوك/إنستغرام/الاثنين»؛ المصدر web.page_ig (يكتبها الرابط web-linker وتُملأ من core.pages وقت التطبيق).
--  5) قراءة جديدة meta_interests (بحث الاستهداف التفصيلي لفيسبوك) + web.meta_interest_valid (معرّفات من بحث المستخدم نفسه خلال 24 ساعة فقط).
-- فقط مخطط web. التراجع: 103_web_first_launch_limit_down.sql
\set ON_ERROR_STOP on
-- (كـpostgres، قبل SET ROLE) جدول علم إنستغرام لكل صفحة + علم «حساب مجاني» للمستخدم. جداول core.* عليها RLS فلا تُقرأ مباشرة من دوال web (تُقرأ بمسار api.* بسياق فقط)، لهذا نخزّن نسخة web للعلمين.
CREATE TABLE IF NOT EXISTS web.page_ig (tenant_id uuid NOT NULL, page_id text NOT NULL CHECK (page_id ~ '^[0-9]{5,25}$'), ig boolean NOT NULL DEFAULT false, updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (tenant_id, page_id));
ALTER TABLE web.page_ig OWNER TO app_owner;
REVOKE ALL ON web.page_ig FROM PUBLIC;
ALTER TABLE web.users ADD COLUMN IF NOT EXISTS free boolean NOT NULL DEFAULT false;
UPDATE web.users SET free = true, trial_ends_at = NULL WHERE trial_ends_at IS NOT NULL;      -- إلغاء تجربة الـ3 أيام: كل حساب تجربة صار «مجاني (حملة واحدة)» بلا تاريخ انتهاء (لمرة وحدة؛ الحسابات اللي صارت مشتركة ما عندها trial_ends_at)
DO $bf$
BEGIN
  IF to_regclass('core.pages') IS NOT NULL THEN      -- تعبئة أولية من الربط الحالي (إعادة التطبيق تحدّث فقط)
    INSERT INTO web.page_ig (tenant_id, page_id, ig) SELECT cp.tenant_id, cp.page_id::text, bool_or(cp.ig_business_id IS NOT NULL AND btrim(cp.ig_business_id::text) <> '') FROM core.pages cp WHERE cp.page_id::text ~ '^[0-9]{5,25}$' GROUP BY cp.tenant_id, cp.page_id::text
      ON CONFLICT (tenant_id, page_id) DO UPDATE SET ig = EXCLUDED.ig, updated_at = now();
  END IF;
END $bf$;
SET ROLE app_owner;

CREATE OR REPLACE FUNCTION web.trial_limit_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
BEGIN
  IF NEW.kind IN ('tiktok_launch','meta_launch','snap_launch') AND (TG_OP = 'INSERT' OR (NEW.status = 'confirmed' AND OLD.status IS DISTINCT FROM 'confirmed')) THEN
    IF web.is_trial(NEW.user_id) AND EXISTS (SELECT 1 FROM web.actions a WHERE a.tenant_id = NEW.tenant_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch')
                                              AND a.status IN ('confirmed','processing','done') AND a.action_id <> NEW.action_id) THEN
      RAISE EXCEPTION 'trial_limit' USING ERRCODE = '54000';
    END IF;
  END IF;
  RETURN NEW;
END $$;
ALTER FUNCTION web.trial_limit_guard() OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.trial_limit_guard() FROM PUBLIC;
DROP TRIGGER IF EXISTS web_trial_limit ON web.actions;
CREATE TRIGGER web_trial_limit BEFORE INSERT OR UPDATE OF status ON web.actions FOR EACH ROW EXECUTE FUNCTION web.trial_limit_guard();

CREATE OR REPLACE FUNCTION web.launch_quota(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
  SELECT jsonb_build_object('limited', web.is_trial(u.user_id), 'max', 1,
           'used', (SELECT count(*) FROM web.actions a WHERE a.tenant_id = u.tenant_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status IN ('confirmed','processing','done')))
  FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' $$;
ALTER FUNCTION web.launch_quota(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.launch_quota(uuid) FROM PUBLIC;

-- الجلسة: (أصل الدالة من 86) + trial (= web.users.free، رخيص بلا قراءة core) + launches_used (عدد الحملات المرفوعة) لشريط «حملتك الأولى»
CREATE OR REPLACE FUNCTION web.session_get(p_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('user_id', u.user_id, 'email', u.email, 'tenant_id', u.tenant_id, 'slug', coalesce(u.tenant_slug, ''), 'name', coalesce(u.tenant_name, u.tenant_slug, ''),
         'trial_ends_at', u.trial_ends_at, 'trial_expired', (u.trial_ends_at IS NOT NULL AND u.trial_ends_at <= now()),
         'trial', u.free,
         'launches_used', (SELECT count(*) FROM web.actions a WHERE a.tenant_id = u.tenant_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status IN ('confirmed','processing','done')))
  FROM web.sessions s JOIN web.users u ON u.user_id = s.user_id AND u.status = 'active'
  WHERE s.session_hash = p_hash AND s.expires_at > now() $$;
ALTER FUNCTION web.session_get(text) OWNER TO app_owner;

-- (أصل الدالة من 86 مع تعديل سطر السقف فقط)
CREATE OR REPLACE FUNCTION web.signup_create(p_name text, p_email text, p_pwd text, p_ip text, p_token text, p_phone text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_email text := lower(btrim(coalesce(p_email, ''))); v_name text := btrim(coalesce(p_name, '')); v_phone text := btrim(coalesce(p_phone, ''));
BEGIN
  IF v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_phone' USING ERRCODE = '22023'; END IF;
  IF char_length(v_name) NOT BETWEEN 2 AND 60 OR v_name ~ '[[:cntrl:]]' THEN RAISE EXCEPTION 'bad_name' USING ERRCODE = '22023'; END IF;
  IF char_length(v_email) NOT BETWEEN 5 AND 120 OR v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' THEN RAISE EXCEPTION 'bad_email' USING ERRCODE = '22023'; END IF;
  IF p_ip IS NULL OR p_ip !~ '^[0-9a-f]{64}$' OR p_token IS NULL OR p_token !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'bad_request' USING ERRCODE = '22023'; END IF;
  IF EXISTS (SELECT 1 FROM web.users WHERE lower(email) = v_email) OR EXISTS (SELECT 1 FROM web.signup_requests WHERE lower(email) = v_email AND status IN ('pending','processing','done')) THEN RAISE EXCEPTION 'email_taken' USING ERRCODE = '23505'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE ip_hash = p_ip AND created_at > now() - interval '1 hour') >= 3 THEN RAISE EXCEPTION 'signup_rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'signup_busy' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.signup_requests WHERE created_at > now() - interval '24 hours') >= 150 OR (SELECT count(*) FROM web.signup_requests WHERE status IN ('pending','processing')) >= 100 THEN RAISE EXCEPTION 'signup_closed' USING ERRCODE = '53400'; END IF;
  INSERT INTO web.signup_requests (token_hash, name, email, pwd, ip_hash, phone) VALUES (p_token, v_name, v_email, p_pwd, p_ip, v_phone);
END $$;
ALTER FUNCTION web.signup_create(text, text, text, text, text, text) OWNER TO app_owner;

CREATE OR REPLACE FUNCTION web.fb_pages(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_ctx text; v_out jsonb; v_tid uuid;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RETURN '[]'::jsonb; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN '[]'::jsonb; END IF;
  SELECT coalesce(jsonb_agg(jsonb_build_object('id', p.page_id::text, 'name', p.name::text, 'ig', coalesce((SELECT g.ig FROM web.page_ig g WHERE g.tenant_id = v_tid AND g.page_id = p.page_id::text), false)) ORDER BY p.name), '[]'::jsonb)
    INTO v_out FROM api.list_pages(v_ctx) p WHERE p.page_id::text ~ '^[0-9]{5,25}$';
  RETURN v_out;
END $$;
ALTER FUNCTION web.fb_pages(uuid) OWNER TO app_owner;

-- نظرة المالك (أصلها من 84 ديناميكية): نضيف علم free لكل مستخدم (حساب مجاني = tenant فيه trial). نعدّل نص الدالة الحالي مرة وحدة (آمن لإعادة التطبيق).
DO $do$
DECLARE d text;
BEGIN
  d := pg_get_functiondef('web.admin_overview(uuid)'::regprocedure);
  IF position($$'free'$$ IN d) = 0 AND position($$'trial_ends_at', u.trial_ends_at,$$ IN d) > 0 THEN
    EXECUTE replace(d, $$'trial_ends_at', u.trial_ends_at,$$, $$'trial_ends_at', u.trial_ends_at, 'free', u.free,$$);
  END IF;
END $do$;

-- قراءة بحث اهتمامات فيسبوك (مثل بحث تيك توك: المفتاح = الكلمة المكتوبة، الحساب يُختار بالعامل من حسابات ميتا المفعّلة للعميل)
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos','pixels'));

CREATE OR REPLACE FUNCTION web.read_request(p_user uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_key text := btrim(coalesce(p_key, '')); v_id uuid; v_st text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind = 'bcbalance' THEN v_key := 'bc'; ELSIF p_kind = 'menubal' THEN v_key := 'all'; ELSIF v_key IN ('bc','all') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind IN ('bcbalance','menubal') THEN NULL;
  ELSIF p_kind IN ('snaptarget','snapmedia') THEN
    IF v_key !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' OR NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.platform::text = 'snapchat' AND a.external_id = v_key) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSIF p_kind IN ('campaigns','pages','balance') THEN
    IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.external_id = v_key
                   AND ((a.platform::text = 'tiktok' AND v_key ~ '^[0-9]{5,25}$') OR (p_kind = 'balance' AND a.platform::text = 'meta' AND v_key ~ '^act_[0-9]{5,25}$'))) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSE
    v_key := lower(regexp_replace(v_key, '[[:cntrl:]]+', ' ', 'g'));
    IF char_length(v_key) < 2 OR char_length(v_key) > 40 THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
    IF p_kind = 'meta_interests' AND NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.platform::text = 'meta') THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  END IF;
  SELECT r.read_id, r.status INTO v_id, v_st FROM web.reads r WHERE r.user_id = p_user AND r.kind = p_kind AND r.key = v_key
     AND ((r.status = 'done' AND r.updated_at > now() - make_interval(secs => greatest(p_ttl, 0))) OR (r.status IN ('pending','processing') AND r.created_at > now() - interval '2 minutes')) ORDER BY r.created_at DESC LIMIT 1;
  IF v_id IS NOT NULL THEN RETURN jsonb_build_object('read_id', v_id, 'status', v_st, 'reused', true); END IF;
  DELETE FROM web.reads WHERE user_id = p_user AND created_at < now() - interval '2 days';
  IF (SELECT count(*) FROM web.reads WHERE user_id = p_user AND created_at > now() - interval '10 minutes') >= 30 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.reads (user_id, tenant_id, kind, key) VALUES (p_user, v_tid, p_kind, v_key) RETURNING read_id INTO v_id;
  RETURN jsonb_build_object('read_id', v_id, 'status', 'pending', 'reused', false);
END $$;
ALTER FUNCTION web.read_request(uuid, text, text, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.read_request(uuid, text, text, int) FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.meta_interest_valid(p_user uuid, p_ids text[]) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(DISTINCT jsonb_build_object('id', x->>'id', 'name', left(coalesce(x->>'name', ''), 80))), '[]'::jsonb)
  FROM web.reads r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active', jsonb_array_elements(CASE WHEN jsonb_typeof(r.result->'items') = 'array' THEN r.result->'items' ELSE '[]'::jsonb END) x
  WHERE r.user_id = p_user AND r.kind = 'meta_interests' AND r.status = 'done' AND r.updated_at > now() - interval '24 hours'
    AND array_length(p_ids, 1) BETWEEN 1 AND 60 AND (x->>'id') = ANY(p_ids) $$;
ALTER FUNCTION web.meta_interest_valid(uuid, text[]) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.meta_interest_valid(uuid, text[]) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.session_get(text), web.launch_quota(uuid), web.fb_pages(uuid), web.read_request(uuid, text, text, int), web.meta_interest_valid(uuid, text[]) TO web_rt;
