-- 119_web_growth.sql : أساس منظومة النمو (v84a): الفحص الإعلاني المجاني للزائر + تقارير قابلة للمشاركة + قياس + سجل تدقيق + إعدادات يتحكم بها المالك.
-- مستقلة تماماً: جداول وأسماء growth_* فقط، لا تعدّل أي دالة/جدول قائم، كل الميزات مطفية افتراضياً (growth_cfg). الموقع (web_rt) يكتب/يقرأ فقط عبر دوال SECURITY DEFINER؛ الجداول بلا صلاحيات مباشرة.
-- الزائر مجهول: لا نخزّن IP الخام (ip_hash فقط)، ولا اسم/هاتف/إيميل. المدخلات أرقام الحملة فقط. يُطبَّق بعد 118. التراجع: 119_web_growth_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

-- ---------- إعدادات (صف واحد) — مطفية افتراضياً ----------
CREATE TABLE IF NOT EXISTS web.growth_cfg (
  id boolean PRIMARY KEY DEFAULT true CHECK (id),
  analyzer_on boolean NOT NULL DEFAULT false,      -- الفحص المجاني العام
  reports_on boolean NOT NULL DEFAULT false,       -- الروابط العامة للتقارير + بطاقة الصورة
  referrals_on boolean NOT NULL DEFAULT false,     -- (v84b) الإحالات
  digest_on boolean NOT NULL DEFAULT false,        -- (v84d) ملخص الموظف اليومي
  ai_on boolean NOT NULL DEFAULT true,             -- سردية الذكاء الاصطناعي فوق التقرير الحتمي
  free_per_day int NOT NULL DEFAULT 3 CHECK (free_per_day BETWEEN 1 AND 50),             -- فحوصات لكل زائر (ip_hash) كل 24 ساعة
  global_per_day int NOT NULL DEFAULT 500 CHECK (global_per_day BETWEEN 10 AND 20000),   -- سقف كل الزوار كل 24 ساعة
  ai_per_day int NOT NULL DEFAULT 100 CHECK (ai_per_day BETWEEN 0 AND 5000),             -- سقف استدعاءات الذكاء الاصطناعي اليومي (حتى ما نزاحم عملاءك)
  ai_per_hour int NOT NULL DEFAULT 20 CHECK (ai_per_hour BETWEEN 0 AND 1000),
  ai_cost_usd numeric(8,4) NOT NULL DEFAULT 0 CHECK (ai_cost_usd >= 0 AND ai_cost_usd <= 10),   -- تكلفة تقديرية للاستدعاء (تضبطها أنت؛ سجل Broker ما يقيس الدولار)
  updated_at timestamptz NOT NULL DEFAULT now());
INSERT INTO web.growth_cfg (id) VALUES (true) ON CONFLICT DO NOTHING;
REVOKE ALL ON web.growth_cfg FROM PUBLIC;
-- إعدادات الإحالات (v84b) تعيش هنا حتى تتحكم فيها من نفس اللوحة: كلها صفر/افتراضية آمنة = ما في مكافأة قبل ما تضبطها أنت (ما في أرقام مثبتة بالكود).
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_days int NOT NULL DEFAULT 0 CHECK (ref_days BETWEEN 0 AND 365);                       -- أيام اشتراك مجانية لصاحب الدعوة
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_credit_usd numeric(8,2) NOT NULL DEFAULT 0 CHECK (ref_credit_usd BETWEEN 0 AND 1000);   -- رصيد إعلاني مستحق (يُنفَّذ يدوياً)
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_discount_pct int NOT NULL DEFAULT 0 CHECK (ref_discount_pct BETWEEN 0 AND 100);       -- خصم على التجديد (يُطبَّق يدوياً)
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_hold_days int NOT NULL DEFAULT 7 CHECK (ref_hold_days BETWEEN 0 AND 90);              -- ينتظر بعد أول اشتراك مدفوع قبل ما تتأهل الإحالة
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_per_ip_day int NOT NULL DEFAULT 3 CHECK (ref_per_ip_day BETWEEN 1 AND 50);            -- تسجيلات بالإحالة لكل ip_hash باليوم
ALTER TABLE web.growth_cfg ADD COLUMN IF NOT EXISTS ref_max_per_user int NOT NULL DEFAULT 100 CHECK (ref_max_per_user BETWEEN 1 AND 10000);   -- أقصى إحالات لكل مشترك

-- ---------- التحليلات (بدون هوية) ----------
CREATE TABLE IF NOT EXISTS web.growth_analyses (
  an_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),    -- مفتاح صاحب التحليل (صفحته الكاملة)
  share_hash text NOT NULL UNIQUE CHECK (share_hash ~ '^[0-9a-f]{64}$'),    -- مفتاح الرابط العام (نسخة آمنة للمشاركة)
  ip_hash text NOT NULL CHECK (ip_hash ~ '^[0-9a-f]{64}$'),
  gv text CHECK (gv IS NULL OR gv ~ '^[0-9a-f]{32}$'),                      -- معرّف زائر عشوائي (كوكي) بلا PII
  platform text NOT NULL CHECK (platform IN ('tiktok', 'facebook', 'instagram', 'snapchat')),
  objective text NOT NULL CHECK (objective IN ('messages', 'traffic', 'views', 'engagement', 'sales', 'leads', 'other')),
  input jsonb NOT NULL CHECK (jsonb_typeof(input) = 'object' AND octet_length(input::text) <= 4000),
  result jsonb NOT NULL CHECK (jsonb_typeof(result) = 'object' AND octet_length(result::text) <= 20000),
  result_pub jsonb NOT NULL CHECK (jsonb_typeof(result_pub) = 'object' AND octet_length(result_pub::text) <= 20000),
  show_nums boolean NOT NULL DEFAULT false,
  ai_status text NOT NULL DEFAULT 'none' CHECK (ai_status IN ('none', 'pending', 'processing', 'done', 'capped', 'failed')),
  ai_text text CHECK (ai_text IS NULL OR length(ai_text) <= 2500),
  ai_at timestamptz,
  png bytea CHECK (png IS NULL OR octet_length(png) BETWEEN 100 AND 1500000),
  png_status text NOT NULL DEFAULT 'none' CHECK (png_status IN ('none', 'pending', 'done', 'failed')),
  png_tries int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_growth_an_ip_idx ON web.growth_analyses (ip_hash, created_at);
CREATE INDEX IF NOT EXISTS web_growth_an_created_idx ON web.growth_analyses (created_at);
CREATE INDEX IF NOT EXISTS web_growth_an_ai_idx ON web.growth_analyses (created_at) WHERE ai_status IN ('pending', 'processing');
CREATE INDEX IF NOT EXISTS web_growth_an_png_idx ON web.growth_analyses (created_at) WHERE png_status = 'pending';
REVOKE ALL ON web.growth_analyses FROM PUBLIC;

-- ---------- أحداث القياس (بلا بيانات شخصية) ----------
CREATE TABLE IF NOT EXISTS web.growth_events (
  ev_id bigserial PRIMARY KEY,
  ev text NOT NULL CHECK (ev IN ('check_view', 'check_start', 'check_done', 'report_view', 'share_click', 'copy_click', 'png_click', 'cta_signup', 'cta_plans', 'ref_click', 'signup', 'paid', 'digest_view', 'landing_view')),
  gv text CHECK (gv IS NULL OR gv ~ '^[0-9a-f]{32}$'),
  src text CHECK (src IS NULL OR src ~ '^[a-z0-9_-]{1,24}$'),
  an_id uuid,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_growth_ev_idx ON web.growth_events (ev, created_at);
CREATE INDEX IF NOT EXISTS web_growth_ev_gv_idx ON web.growth_events (gv, ev, created_at);
REVOKE ALL ON web.growth_events FROM PUBLIC;

-- ---------- سجل التدقيق (يُضاف فقط) ----------
CREATE TABLE IF NOT EXISTS web.growth_audit (
  aud_id bigserial PRIMARY KEY,
  actor text NOT NULL,
  action text NOT NULL,
  detail jsonb NOT NULL DEFAULT '{}'::jsonb,
  at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_growth_aud_idx ON web.growth_audit (at);
REVOKE ALL ON web.growth_audit FROM PUBLIC;

-- ---------- دوال الموقع ----------
-- الإعدادات العامة (بدون أي سر): يقرأها الموقع لإظهار/إخفاء الميزة.
CREATE OR REPLACE FUNCTION web.growth_cfg_public() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('analyzer_on', c.analyzer_on, 'reports_on', c.reports_on, 'referrals_on', c.referrals_on, 'digest_on', c.digest_on, 'ai_on', c.ai_on, 'free_per_day', c.free_per_day) FROM web.growth_cfg c WHERE c.id
$$;

-- فحص جديد: الموقع يحسب التقرير الحتمي ويمرّره (النتيجتان: الكاملة لصاحبها والآمنة للمشاركة). الحدود كلها هنا.
CREATE OR REPLACE FUNCTION web.growth_submit(p_token_hash text, p_share_hash text, p_ip_hash text, p_gv text, p_platform text, p_objective text, p_input jsonb, p_result jsonb, p_result_pub jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.growth_cfg; v_ai text := 'none'; v_id uuid; v_day int; v_hr int;
BEGIN
  SELECT * INTO c FROM web.growth_cfg WHERE id;
  IF NOT coalesce(c.analyzer_on, false) THEN RAISE EXCEPTION 'growth_off' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.growth_analyses a WHERE a.ip_hash = p_ip_hash AND a.created_at > now() - interval '24 hours') >= c.free_per_day THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  IF (SELECT count(*) FROM web.growth_analyses a WHERE a.created_at > now() - interval '24 hours') >= c.global_per_day THEN RAISE EXCEPTION 'growth_busy' USING ERRCODE = '53400'; END IF;
  IF c.ai_on THEN
    SELECT count(*) FILTER (WHERE a.created_at > now() - interval '24 hours'), count(*) FILTER (WHERE a.created_at > now() - interval '1 hour')
      INTO v_day, v_hr FROM web.growth_analyses a WHERE a.ai_status IN ('pending', 'processing', 'done') AND a.created_at > now() - interval '24 hours';
    v_ai := CASE WHEN v_day < c.ai_per_day AND v_hr < c.ai_per_hour THEN 'pending' ELSE 'capped' END;
  END IF;
  INSERT INTO web.growth_analyses (token_hash, share_hash, ip_hash, gv, platform, objective, input, result, result_pub, ai_status, png_status)
    VALUES (p_token_hash, p_share_hash, p_ip_hash, nullif(p_gv, ''), p_platform, p_objective, p_input, p_result, p_result_pub, v_ai, CASE WHEN c.reports_on THEN 'pending' ELSE 'none' END) RETURNING an_id INTO v_id;
  INSERT INTO web.growth_events (ev, gv, an_id) VALUES ('check_done', nullif(p_gv, ''), v_id);
  RETURN jsonb_build_object('ai_status', v_ai);
END $$;

-- صفحة صاحب التحليل (kind=owner) أو الرابط العام الآمن (kind=share، فقط إذا الروابط العامة مفعّلة).
CREATE OR REPLACE FUNCTION web.growth_get(p_hash text, p_kind text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE a web.growth_analyses; c web.growth_cfg;
BEGIN
  IF p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$' THEN RETURN NULL; END IF;
  SELECT * INTO c FROM web.growth_cfg WHERE id;
  IF p_kind = 'owner' THEN
    IF NOT coalesce(c.analyzer_on, false) THEN RETURN NULL; END IF;
    SELECT * INTO a FROM web.growth_analyses WHERE token_hash = p_hash;
    IF NOT FOUND THEN RETURN NULL; END IF;
    RETURN jsonb_build_object('platform', a.platform, 'objective', a.objective, 'input', a.input, 'result', a.result, 'show_nums', a.show_nums, 'ai_status', a.ai_status, 'ai_text', a.ai_text,
      'png_status', a.png_status, 'reports_on', c.reports_on, 'created_at', a.created_at, 'age_s', extract(epoch FROM now() - a.created_at)::bigint);
  ELSIF p_kind = 'share' THEN
    IF NOT (coalesce(c.analyzer_on, false) AND coalesce(c.reports_on, false)) THEN RETURN NULL; END IF;
    SELECT * INTO a FROM web.growth_analyses WHERE share_hash = p_hash;
    IF NOT FOUND THEN RETURN NULL; END IF;
    RETURN jsonb_build_object('platform', a.platform, 'objective', a.objective, 'result', a.result_pub, 'ai_text', CASE WHEN a.ai_status = 'done' THEN a.ai_text END, 'png_status', a.png_status, 'created_at', a.created_at);
  END IF;
  RETURN NULL;
END $$;

-- صاحب التحليل يقرر يظهّر الأرقام المطلقة بالرابط العام أو لا (الافتراضي مخفية). النسخة الآمنة تُحسب بالموقع وتُمرَّر هنا.
CREATE OR REPLACE FUNCTION web.growth_share_set(p_token_hash text, p_show boolean, p_result_pub jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' OR jsonb_typeof(p_result_pub) IS DISTINCT FROM 'object' OR octet_length(p_result_pub::text) > 20000 THEN RETURN false; END IF;
  UPDATE web.growth_analyses SET show_nums = coalesce(p_show, false), result_pub = p_result_pub, png = NULL, png_status = CASE WHEN (SELECT reports_on FROM web.growth_cfg WHERE id) THEN 'pending' ELSE 'none' END, png_tries = 0, updated_at = now()
    WHERE token_hash = p_token_hash;
  GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1;
END $$;

-- بطاقة الصورة (PNG) للرابط العام.
CREATE OR REPLACE FUNCTION web.growth_png(p_share_hash text) RETURNS TABLE (mime text, data bytea)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT 'image/png'::text, a.png FROM web.growth_analyses a, web.growth_cfg c
   WHERE c.id AND c.analyzer_on AND c.reports_on AND a.share_hash = p_share_hash AND a.png_status = 'done' AND a.png IS NOT NULL
$$;

-- حدث قياس: يُهمل بصمت لو الميزة مطفية أو الزائر بلا معرّف أو تجاوز حد الإغراق (60 حدث/ساعة لنفس النوع).
CREATE OR REPLACE FUNCTION web.growth_event(p_ev text, p_gv text, p_src text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_gv IS NULL OR p_gv !~ '^[0-9a-f]{32}$' THEN RETURN; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.growth_cfg c WHERE c.id AND (c.analyzer_on OR c.reports_on OR c.referrals_on OR c.digest_on)) THEN RETURN; END IF;
  IF (SELECT count(*) FROM web.growth_events e WHERE e.gv = p_gv AND e.ev = p_ev AND e.created_at > now() - interval '1 hour') >= 60 THEN RETURN; END IF;
  INSERT INTO web.growth_events (ev, gv, src) VALUES (p_ev, p_gv, CASE WHEN p_src ~ '^[a-z0-9_-]{1,24}$' THEN p_src END);
EXCEPTION WHEN check_violation THEN RETURN;
END $$;

-- ---------- لوحة المالك ----------
CREATE OR REPLACE FUNCTION web.growth_admin_get(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE c web.growth_cfg; r jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  SELECT * INTO c FROM web.growth_cfg WHERE id;
  SELECT jsonb_build_object(
    'cfg', to_jsonb(c) - 'id' - 'updated_at',
    'checks_7d', (SELECT count(*) FROM web.growth_analyses WHERE created_at > now() - interval '7 days'),
    'checks_30d', (SELECT count(*) FROM web.growth_analyses WHERE created_at > now() - interval '30 days'),
    'ai_done_7d', (SELECT count(*) FROM web.growth_analyses WHERE ai_status = 'done' AND created_at > now() - interval '7 days'),
    'ai_capped_7d', (SELECT count(*) FROM web.growth_analyses WHERE ai_status = 'capped' AND created_at > now() - interval '7 days'),
    'ai_failed_7d', (SELECT count(*) FROM web.growth_analyses WHERE ai_status = 'failed' AND created_at > now() - interval '7 days'),
    'ai_calls_30d', (SELECT count(*) FROM web.growth_analyses WHERE ai_status IN ('done', 'failed') AND created_at > now() - interval '30 days'),
    'visitors_7d', (SELECT count(DISTINCT gv) FROM web.growth_events WHERE ev = 'check_view' AND created_at > now() - interval '7 days'),
    'events_7d', coalesce((SELECT jsonb_object_agg(ev, n) FROM (SELECT ev, count(*) n FROM web.growth_events WHERE created_at > now() - interval '7 days' GROUP BY ev) x), '{}'::jsonb),
    'daily', coalesce((SELECT jsonb_agg(jsonb_build_object('d', d::date, 'views', v, 'starts', s, 'done', k) ORDER BY d) FROM (
        SELECT g.d, count(DISTINCT e.gv) FILTER (WHERE e.ev = 'check_view') v, count(DISTINCT e.gv) FILTER (WHERE e.ev = 'check_start') s, count(*) FILTER (WHERE e.ev = 'check_done') k
          FROM generate_series(date_trunc('day', now()) - interval '13 days', date_trunc('day', now()), interval '1 day') g(d)
          LEFT JOIN web.growth_events e ON e.created_at >= g.d AND e.created_at < g.d + interval '1 day' GROUP BY g.d) y), '[]'::jsonb),
    'audit', coalesce((SELECT jsonb_agg(jsonb_build_object('actor', actor, 'action', action, 'at', at) ORDER BY at DESC) FROM (SELECT * FROM web.growth_audit ORDER BY at DESC LIMIT 20) z), '[]'::jsonb)) INTO r;
  RETURN r;
END $$;

-- تغيير إعداد واحد (مفتاح من قائمة بيضاء + قيمة تُتحقق بقيود الجدول) + سطر تدقيق.
CREATE OR REPLACE FUNCTION web.growth_admin_set(p_admin uuid, p_key text, p_val text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_type text; v_old text; v_new text;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  v_type := CASE WHEN p_key IN ('analyzer_on', 'reports_on', 'referrals_on', 'digest_on', 'ai_on') THEN 'boolean'
                 WHEN p_key IN ('free_per_day', 'global_per_day', 'ai_per_day', 'ai_per_hour', 'ref_days', 'ref_discount_pct', 'ref_hold_days', 'ref_per_ip_day', 'ref_max_per_user') THEN 'int'
                 WHEN p_key IN ('ai_cost_usd', 'ref_credit_usd') THEN 'numeric' END;
  IF v_type IS NULL THEN RAISE EXCEPTION 'bad_key' USING ERRCODE = '22023'; END IF;
  EXECUTE format('SELECT %I::text FROM web.growth_cfg WHERE id', p_key) INTO v_old;
  BEGIN
    EXECUTE format('UPDATE web.growth_cfg SET %I = %L::%s, updated_at = now() WHERE id', p_key, p_val, v_type);
  EXCEPTION WHEN check_violation OR invalid_text_representation OR numeric_value_out_of_range THEN RAISE EXCEPTION 'bad_value' USING ERRCODE = '22023'; END;
  EXECUTE format('SELECT %I::text FROM web.growth_cfg WHERE id', p_key) INTO v_new;
  INSERT INTO web.growth_audit (actor, action, detail) VALUES (p_admin::text, 'cfg_set', jsonb_build_object('key', p_key, 'old', v_old, 'new', v_new));
  RETURN (SELECT to_jsonb(c) - 'id' - 'updated_at' FROM web.growth_cfg c WHERE c.id);
END $$;

DO $$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.growth_cfg_public()', 'web.growth_submit(text,text,text,text,text,text,jsonb,jsonb,jsonb)', 'web.growth_get(text,text)', 'web.growth_share_set(text,boolean,jsonb)',
                           'web.growth_png(text)', 'web.growth_event(text,text,text)', 'web.growth_admin_get(uuid)', 'web.growth_admin_set(uuid,text,text)'] LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP; END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.growth_cfg_public() TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_submit(text,text,text,text,text,text,jsonb,jsonb,jsonb) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_get(text,text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_share_set(text,boolean,jsonb) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_png(text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_event(text,text,text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_admin_get(uuid) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_admin_set(uuid,text,text) TO web_rt;
