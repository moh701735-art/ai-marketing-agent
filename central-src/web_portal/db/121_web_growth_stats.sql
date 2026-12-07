-- 121_web_growth_stats.sql : (v84c) قياس النمو + (v84d) مصدر بيانات الملخص اليومي. مستقل: جدول growth_signups ودوال growth_* فقط؛ لا يعدّل أي جدول/دالة قائمة (signup_create وPROVISION ما تتغير).
-- القياس بلا بيانات شخصية: معرّف زائر عشوائي (gv) + مصدر التسجيل (referral|report|check|other) + تاريخ أول اشتراك مدفوع (يرصده عامل web-growth). يُطبَّق بعد 120. التراجع: 121_web_growth_stats_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.growth_signups (
  token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),                          -- هاش رمز التسجيل (مفتاح الربط بطلب signup)
  gv text CHECK (gv IS NULL OR gv ~ '^[0-9a-f]{32}$'),
  src text NOT NULL CHECK (src IN ('referral', 'report', 'check', 'other')),
  user_id uuid REFERENCES web.users(user_id) ON DELETE SET NULL,                                -- يُملأ بعد تجهيز الحساب (العامل)
  paid_at timestamptz,                                                                          -- أول مرة انرصد فيها مشتركاً مدفوعاً (أنت فعّلت الاشتراك)
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_growth_su_created_idx ON web.growth_signups (created_at);
CREATE INDEX IF NOT EXISTS web_growth_su_open_idx ON web.growth_signups (created_at) WHERE paid_at IS NULL;
REVOKE ALL ON web.growth_signups FROM PUBLIC;

-- بعد نجاح التسجيل (بعد attach الإحالة): يصنّف المصدر بالأولوية: إحالة > فتح تقرير مشارك > استعمل الفحص > غيره. يُهمل بصمت لو كل ميزات النمو مطفية.
CREATE OR REPLACE FUNCTION web.growth_signup_note(p_token_hash text, p_gv text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_src text; v_gv text := nullif(p_gv, '');
BEGIN
  IF p_token_hash IS NULL OR p_token_hash !~ '^[0-9a-f]{64}$' THEN RETURN; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.growth_cfg c WHERE c.id AND (c.analyzer_on OR c.reports_on OR c.referrals_on)) THEN RETURN; END IF;
  IF v_gv IS NOT NULL AND v_gv !~ '^[0-9a-f]{32}$' THEN v_gv := NULL; END IF;
  v_src := CASE WHEN EXISTS (SELECT 1 FROM web.growth_ref_attr a WHERE a.token_hash = p_token_hash) THEN 'referral'
                WHEN v_gv IS NOT NULL AND EXISTS (SELECT 1 FROM web.growth_events e WHERE e.gv = v_gv AND e.ev = 'report_view') THEN 'report'
                WHEN v_gv IS NOT NULL AND EXISTS (SELECT 1 FROM web.growth_analyses a WHERE a.gv = v_gv) THEN 'check'
                ELSE 'other' END;
  INSERT INTO web.growth_signups (token_hash, gv, src) VALUES (p_token_hash, v_gv, v_src) ON CONFLICT (token_hash) DO NOTHING;
END $$;

-- إحصاءات المالك (آخر p_days يوم، 1..365): قمع الزوار ← فحص ← تسجيل ← اشتراك، حسب المصدر، والاحتفاظ بعد 30 يوم. أرقام فقط بلا هوية.
CREATE OR REPLACE FUNCTION web.growth_stats(p_admin uuid, p_days int) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE d int := least(greatest(coalesce(p_days, 30), 1), 365); t timestamptz; r jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  t := now() - make_interval(days => d);
  SELECT jsonb_build_object('days', d,
    'visitors', (SELECT count(DISTINCT gv) FROM web.growth_events WHERE ev IN ('landing_view', 'check_view') AND created_at > t),
    'check_view', (SELECT count(DISTINCT gv) FROM web.growth_events WHERE ev = 'check_view' AND created_at > t),
    'check_start', (SELECT count(DISTINCT gv) FROM web.growth_events WHERE ev = 'check_start' AND created_at > t),
    'check_done', (SELECT count(*) FROM web.growth_analyses WHERE created_at > t),
    'shares', (SELECT count(*) FROM web.growth_events WHERE ev IN ('share_click', 'copy_click', 'png_click') AND created_at > t),
    'report_views', (SELECT count(*) FROM web.growth_events WHERE ev = 'report_view' AND created_at > t),
    'report_visitors', (SELECT count(DISTINCT gv) FROM web.growth_events WHERE ev = 'report_view' AND created_at > t),
    'ref_clicks', (SELECT count(*) FROM web.growth_events WHERE ev = 'ref_click' AND created_at > t),
    'signups', (SELECT count(*) FROM web.growth_signups WHERE created_at > t),
    'paid', (SELECT count(*) FROM web.growth_signups WHERE created_at > t AND paid_at IS NOT NULL),
    'sources', coalesce((SELECT jsonb_agg(jsonb_build_object('src', src, 'signups', n, 'paid', p) ORDER BY p DESC, n DESC) FROM (SELECT src, count(*) n, count(paid_at) p FROM web.growth_signups WHERE created_at > t GROUP BY src) s), '[]'::jsonb),
    'retention', (SELECT jsonb_build_object('eligible', count(*), 'active', count(*) FILTER (WHERE u.user_id IS NOT NULL AND NOT u.free AND u.sub_ends_at > now()))
                    FROM web.growth_signups g LEFT JOIN web.users u ON u.user_id = g.user_id WHERE g.paid_at IS NOT NULL AND g.paid_at <= now() - interval '30 days'),
    'ref', jsonb_build_object('rewards_pending', (SELECT count(*) FROM web.growth_rewards WHERE status IN ('pending', 'approved')), 'qualified', (SELECT count(*) FROM web.growth_ref_attr WHERE status = 'qualified' AND created_at > t))) INTO r;
  RETURN r;
END $$;

-- مصدر الملخص اليومي (v84d): آخر دفعة تقرير ساعي للمستخدم (رسائل report بفارق <30د = دفعة) + الدفعة السابقة الأقرب لـ24 ساعة قبلها (بين 12 و36). البطاقات نفسها اللي عرضها الموظف. NULL لو الميزة مطفية.
CREATE OR REPLACE FUNCTION web.growth_digest_src(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.growth_cfg c WHERE c.id AND c.digest_on) OR NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN NULL; END IF;
  RETURN (WITH m0 AS (SELECT msg_id, created_at, payload->'rcard' c, CASE WHEN created_at - lag(created_at) OVER (ORDER BY created_at, msg_id) > interval '30 minutes' THEN 1 ELSE 0 END brk
                        FROM web.chat_messages WHERE user_id = p_user AND role = 'assistant' AND payload->>'kind' = 'report' AND payload ? 'rcard' AND created_at > now() - interval '3 days'),
               m AS (SELECT *, sum(brk) OVER (ORDER BY created_at, msg_id) gid FROM m0),
               b AS (SELECT gid, max(created_at) t, jsonb_agg(c ORDER BY msg_id) cards FROM m GROUP BY gid),
               n AS (SELECT * FROM b ORDER BY t DESC LIMIT 1),
               pv AS (SELECT b.t, b.cards FROM b, n WHERE b.t <= n.t - interval '12 hours' AND b.t >= n.t - interval '36 hours' ORDER BY abs(extract(epoch FROM (n.t - interval '24 hours' - b.t))) LIMIT 1)
          SELECT jsonb_build_object('now', (SELECT jsonb_build_object('age_s', extract(epoch FROM now() - n.t)::bigint, 'cards', n.cards) FROM n),
                                    'prev', (SELECT jsonb_build_object('gap_s', extract(epoch FROM n.t - pv.t)::bigint, 'cards', pv.cards) FROM pv, n)));
END $$;

DO $$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.growth_signup_note(text,text)', 'web.growth_stats(uuid,int)', 'web.growth_digest_src(uuid)'] LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP; END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.growth_signup_note(text,text) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_stats(uuid,int) TO web_rt;
GRANT EXECUTE ON FUNCTION web.growth_digest_src(uuid) TO web_rt;
