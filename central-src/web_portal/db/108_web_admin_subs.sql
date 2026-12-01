-- 108_web_admin_subs.sql : (v56c) لوحة المالك المتطورة: إدارة اشتراكات المستخدمين من /admin (تجديد شهر، إيقاف/تفعيل، تغيير الباقة) بنمط الطابور:
--   الموقع (دور web_rt) يكتب أمراً فقط بـweb.admin_cmd_create (للمدير فقط)، وعامل المضيف web-actions (postgres) هو اللي ينفّذ (set_subscription + features + حالة المستخدم).
--   web.users.sub_ends_at = نسخة عرض لنهاية الاشتراك (نفس التاريخ اللي ينكتب بـapi_admin.set_subscription). null = ما انسجّل تاريخ (مشتركون قبل v56c).
--   web.admin_subs: قراءة للمدير فقط (قائمة المستخدمين + الباقة + نهاية الاشتراك + آخر العمليات). فقط مخطط web. التراجع: 108_web_admin_subs_down.sql
\set ON_ERROR_STOP on
ALTER TABLE web.users ADD COLUMN IF NOT EXISTS sub_ends_at timestamptz;
CREATE TABLE IF NOT EXISTS web.admin_cmds (
  cmd_id bigserial PRIMARY KEY,
  admin_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  email text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('renew', 'suspend', 'resume', 'set_plan')),
  arg text NOT NULL DEFAULT '' CHECK (arg IN ('', '1', '2', '3', 'none')),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'done', 'failed')),
  message text CHECK (message IS NULL OR char_length(message) <= 200),
  created_at timestamptz NOT NULL DEFAULT now(),
  done_at timestamptz);
CREATE INDEX IF NOT EXISTS web_admin_cmds_status_idx ON web.admin_cmds (status, cmd_id);
ALTER TABLE web.admin_cmds OWNER TO app_owner;
REVOKE ALL ON web.admin_cmds FROM PUBLIC;
SET ROLE app_owner;

-- أمر إدارة اشتراك (مدير فقط). renew: arg = '' (نفس الباقة) أو 1|2|3 (يغيّرها)، set_plan: 1|2|3|none، suspend/resume: بلا arg. الإيقاف ما ينطبق على مدير أو على نفسك.
CREATE OR REPLACE FUNCTION web.admin_cmd_create(p_admin uuid, p_email text, p_kind text, p_arg text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_uid uuid; v_em text; v_adm boolean; v_arg text := btrim(coalesce(p_arg, '')); v_id bigint;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF p_kind IS NULL OR p_kind NOT IN ('renew', 'suspend', 'resume', 'set_plan') THEN RAISE EXCEPTION 'bad_command' USING ERRCODE = '22023'; END IF;
  IF (p_kind = 'renew' AND v_arg NOT IN ('', '1', '2', '3')) OR (p_kind = 'set_plan' AND v_arg NOT IN ('1', '2', '3', 'none')) OR (p_kind IN ('suspend', 'resume') AND v_arg <> '') THEN RAISE EXCEPTION 'bad_command' USING ERRCODE = '22023'; END IF;
  SELECT u.user_id, u.email, u.is_admin INTO v_uid, v_em, v_adm FROM web.users u WHERE lower(u.email) = lower(btrim(coalesce(p_email, '')));
  IF v_uid IS NULL THEN RAISE EXCEPTION 'user_not_found' USING ERRCODE = '22023'; END IF;
  IF p_kind = 'suspend' AND (v_uid = p_admin OR v_adm) THEN RAISE EXCEPTION 'cannot_suspend_admin' USING ERRCODE = '42501'; END IF;
  IF (SELECT count(*) FROM web.admin_cmds WHERE admin_id = p_admin AND created_at > now() - interval '1 hour') >= 120 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  SELECT cmd_id INTO v_id FROM web.admin_cmds WHERE user_id = v_uid AND kind = p_kind AND arg = v_arg AND status IN ('pending', 'processing') ORDER BY cmd_id DESC LIMIT 1;
  IF v_id IS NOT NULL THEN RETURN jsonb_build_object('cmd_id', v_id, 'dup', true); END IF;      -- ضغطة مكررة ما تسوي أمر ثاني (تجديد مرتين)
  INSERT INTO web.admin_cmds (admin_id, user_id, email, kind, arg) VALUES (p_admin, v_uid, v_em, p_kind, v_arg) RETURNING cmd_id INTO v_id;
  RETURN jsonb_build_object('cmd_id', v_id, 'dup', false);
END $$;

-- قراءة المدير: المستخدمون (حتى 300 الأحدث) مع الباقة ونهاية الاشتراك، وآخر 15 أمراً
CREATE OR REPLACE FUNCTION web.admin_subs(p_admin uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN jsonb_build_object(
    'users', coalesce((SELECT jsonb_agg(x ORDER BY x->>'created_at' DESC) FROM (
        SELECT jsonb_build_object('email', u.email, 'name', coalesce(u.tenant_name, ''), 'phone', u.phone, 'status', u.status, 'is_admin', u.is_admin, 'free', u.free, 'tier', web.plan_tier(u.user_id),
               'sub_ends_at', u.sub_ends_at, 'trial_ends_at', u.trial_ends_at, 'created_at', u.created_at, 'last_login_at', u.last_login_at,
               'launches', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'done'),
               'failed', (SELECT count(*) FROM web.actions a WHERE a.user_id = u.user_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status = 'failed'),
               'pages', (SELECT count(*) FROM web.landing_pages l WHERE l.user_id = u.user_id AND l.deleted_at IS NULL),
               'orders', (SELECT count(*) FROM web.orders o WHERE o.user_id = u.user_id)) AS x
        FROM web.users u ORDER BY u.created_at DESC LIMIT 300) s), '[]'::jsonb),
    'cmds', coalesce((SELECT jsonb_agg(c ORDER BY c->>'cmd_id' DESC) FROM (
        SELECT jsonb_build_object('cmd_id', lpad(m.cmd_id::text, 12, '0'), 'email', m.email, 'kind', m.kind, 'arg', m.arg, 'status', m.status, 'message', m.message, 'created_at', m.created_at) AS c
        FROM web.admin_cmds m ORDER BY m.cmd_id DESC LIMIT 15) q), '[]'::jsonb));
EXCEPTION WHEN undefined_table OR undefined_column THEN
  RETURN jsonb_build_object('users', '[]'::jsonb, 'cmds', '[]'::jsonb, 'note', 'schema_incomplete');
END $$;

ALTER FUNCTION web.admin_cmd_create(uuid, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.admin_subs(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.admin_cmd_create(uuid, text, text, text), web.admin_subs(uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.admin_cmd_create(uuid, text, text, text), web.admin_subs(uuid) TO web_rt;
