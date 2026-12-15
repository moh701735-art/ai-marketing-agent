-- 133_web_delegates.sql : (v122) «الوكيل»: رابط وصول مقيّد بحساب إعلاني تيك توك واحد، يعطيه المروّج لعميله بدون إيميل ولا رمز.
-- دور مشاهد (يشوف الحملات ويوقف/يشغّل) أو أدمن (يرفع حملات أيضاً) وبسقف ميزانية (allowance) يحدده المالك لكل وكيل.
-- العزل بالقاعدة: الوكيل ليس مستخدماً؛ كل دالة تأخذ delegate_id من جلسته (لا من النموذج) وتفرض حسابه الواحد وسقفه، وتنفّذ باسم المالك عبر دوال الرفع الموجودة.
-- الرمز يُخزَّن مهشّراً فقط (sha256). الجداول لا تُقرأ مباشرة من الموقع (web_rt بلا صلاحية). idempotent. التراجع: 133_web_delegates_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.delegates (
  delegate_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  ad_account text NOT NULL CHECK (ad_account ~ '^[0-9]{5,25}$'),
  label text NOT NULL CHECK (char_length(label) BETWEEN 1 AND 60),
  role text NOT NULL CHECK (role IN ('viewer','admin')),
  allowance_usd numeric(10,2) NOT NULL DEFAULT 0 CHECK (allowance_usd >= 0 AND allowance_usd <= 100000),
  token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  pwd text CHECK (pwd IS NULL OR pwd ~ '^scrypt[$][0-9]{1,2}[$][0-9]{1,2}[$][0-9]{1,2}[$][A-Za-z0-9+/=_-]{8,64}[$][A-Za-z0-9+/=_-]{32,128}$'),
  failed int NOT NULL DEFAULT 0,
  locked_until timestamptz,
  expires_at timestamptz,
  revoked_at timestamptz,
  last_seen_at timestamptz,
  uses int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS web_delegates_owner_idx ON web.delegates (owner_user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS web.delegate_sessions (
  session_hash text PRIMARY KEY CHECK (session_hash ~ '^[0-9a-f]{64}$'),
  delegate_id uuid NOT NULL REFERENCES web.delegates(delegate_id) ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL);
CREATE INDEX IF NOT EXISTS web_delegate_sessions_idx ON web.delegate_sessions (delegate_id);
CREATE TABLE IF NOT EXISTS web.delegate_log (
  id bigserial PRIMARY KEY,
  delegate_id uuid NOT NULL REFERENCES web.delegates(delegate_id) ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  event text NOT NULL CHECK (char_length(event) BETWEEN 1 AND 30),
  detail text CHECK (detail IS NULL OR char_length(detail) <= 200));
CREATE INDEX IF NOT EXISTS web_delegate_log_idx ON web.delegate_log (delegate_id, id DESC);
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS delegate_id uuid;
CREATE INDEX IF NOT EXISTS web_actions_delegate_idx ON web.actions (delegate_id, created_at DESC) WHERE delegate_id IS NOT NULL;
REVOKE ALL ON web.delegates, web.delegate_sessions, web.delegate_log FROM PUBLIC;

-- سجل داخلي (يحتفظ بآخر 200 حدث لكل وكيل)
CREATE OR REPLACE FUNCTION web.dg_log(p_id uuid, p_event text, p_detail text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  INSERT INTO web.delegate_log (delegate_id, event, detail) VALUES (p_id, left(p_event, 30), left(p_detail, 200));
  DELETE FROM web.delegate_log WHERE delegate_id = p_id AND id < (SELECT min(id) FROM (SELECT id FROM web.delegate_log WHERE delegate_id = p_id ORDER BY id DESC LIMIT 200) t);
END $$;

-- المصروف من سقف الوكيل = مجموع ميزانيات رفعاته المؤكدة (فشلها لا يُحسب)
CREATE OR REPLACE FUNCTION web.dg_spent(p_id uuid) RETURNS numeric
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(sum(a.usd_total), 0) FROM web.actions a WHERE a.delegate_id = p_id AND a.kind = 'tiktok_launch' AND a.status IN ('confirmed','processing','done') $$;

-- ===== جهة المالك (p_user = المستخدم المسجّل) =====
CREATE OR REPLACE FUNCTION web.dg_create(p_user uuid, p_label text, p_account text, p_role text, p_allow numeric, p_days int, p_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_tid uuid; v_label text := btrim(coalesce(p_label, '')); v_id uuid; v_allow numeric := coalesce(p_allow, 0);
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF char_length(v_label) NOT BETWEEN 1 AND 60 OR p_role NOT IN ('viewer','admin') OR p_account !~ '^[0-9]{5,25}$' OR p_hash !~ '^[0-9a-f]{64}$' OR v_allow < 0 OR v_allow > 100000 OR p_days IS NULL OR p_days NOT BETWEEN 0 AND 365 THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  IF p_role = 'viewer' THEN v_allow := 0; END IF;
  IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.platform::text = 'tiktok' AND a.external_id = p_account AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  IF (SELECT count(*) FROM web.delegates WHERE owner_user_id = p_user AND revoked_at IS NULL) >= 30 THEN RAISE EXCEPTION 'dg_limit' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.delegates (owner_user_id, tenant_id, ad_account, label, role, allowance_usd, token_hash, expires_at)
  VALUES (p_user, v_tid, p_account, v_label, p_role, v_allow, p_hash, CASE WHEN p_days > 0 THEN now() + make_interval(days => p_days) END) RETURNING delegate_id INTO v_id;
  PERFORM web.dg_log(v_id, 'created', p_role);
  RETURN jsonb_build_object('delegate_id', v_id);
END $$;

CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

-- تعديل: الدور/السقف/الصلاحية. days: NULL = بدون تغيير، 0 = بلا انتهاء، N = ينتهي بعد N يوم
CREATE OR REPLACE FUNCTION web.dg_update(p_user uuid, p_id uuid, p_role text, p_allow numeric, p_days int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_role text;
BEGIN
  IF p_role NOT IN ('viewer','admin') OR p_allow IS NULL OR p_allow < 0 OR p_allow > 100000 OR (p_days IS NOT NULL AND p_days NOT BETWEEN 0 AND 365) THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  v_role := p_role;
  UPDATE web.delegates d SET role = v_role, allowance_usd = CASE WHEN v_role = 'viewer' THEN 0 ELSE p_allow END,
         expires_at = CASE WHEN p_days IS NULL THEN d.expires_at WHEN p_days = 0 THEN NULL ELSE now() + make_interval(days => p_days) END
   WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND d.revoked_at IS NULL AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  IF NOT FOUND THEN RETURN false; END IF;
  PERFORM web.dg_log(p_id, 'updated', v_role || ' ' || p_allow::text);
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION web.dg_revoke(p_user uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.delegates d SET revoked_at = now() WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; PERFORM web.dg_log(p_id, 'revoked', NULL);
  RETURN true;
END $$;

-- رابط جديد (الرمز القديم يبطل فوراً وكل جلسات الوكيل تنتهي)
CREATE OR REPLACE FUNCTION web.dg_rotate(p_user uuid, p_id uuid, p_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.delegates d SET token_hash = p_hash, failed = 0, locked_until = NULL WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; PERFORM web.dg_log(p_id, 'rotated', NULL);
  RETURN true;
END $$;

-- المالك يمسح كلمة سر الوكيل (لو نسيها)
CREATE OR REPLACE FUNCTION web.dg_pwd_clear(p_user uuid, p_id uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  UPDATE web.delegates d SET pwd = NULL, failed = 0, locked_until = NULL WHERE d.delegate_id = p_id AND d.owner_user_id = p_user AND d.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id; PERFORM web.dg_log(p_id, 'pwd_cleared', NULL);
  RETURN true;
END $$;

-- ===== جهة الوكيل (قبل الجلسة): فحص الرابط =====
-- يرجع NULL لرمز مجهول؛ state: ok|revoked|expired|locked. pwd (هاش scrypt) يُرجع للخدمة لتتحقق منه ولا يظهر بأي صفحة.
CREATE OR REPLACE FUNCTION web.dg_lookup(p_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'role', d.role, 'pwd', d.pwd, 'has_pwd', d.pwd IS NOT NULL,
         'state', CASE WHEN d.revoked_at IS NOT NULL OR NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = d.owner_user_id AND u.status = 'active') THEN 'revoked'
                       WHEN d.expires_at IS NOT NULL AND d.expires_at < now() THEN 'expired'
                       WHEN d.locked_until IS NOT NULL AND d.locked_until > now() THEN 'locked' ELSE 'ok' END)
  FROM web.delegates d WHERE d.token_hash = p_hash $$;

CREATE OR REPLACE FUNCTION web.dg_login_fail(p_id uuid) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.delegates SET failed = failed + 1, locked_until = CASE WHEN failed + 1 >= 5 THEN now() + interval '15 minutes' ELSE locked_until END WHERE delegate_id = p_id $$;

-- جلسة جديدة بعد فتح الرابط (وكلمة السر إن وُجدت): يصفّر العداد ويسجّل الدخول
CREATE OR REPLACE FUNCTION web.dg_session_create(p_id uuid, p_session_hash text, p_ttl_h int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_session_hash !~ '^[0-9a-f]{64}$' OR p_ttl_h IS NULL OR p_ttl_h NOT BETWEEN 1 AND 720 THEN RAISE EXCEPTION 'dg_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.delegate_id = p_id AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now())) THEN RETURN false; END IF;
  INSERT INTO web.delegate_sessions (session_hash, delegate_id, expires_at) VALUES (p_session_hash, p_id, now() + make_interval(hours => p_ttl_h));
  DELETE FROM web.delegate_sessions WHERE delegate_id = p_id AND expires_at < now();
  UPDATE web.delegates SET failed = 0, locked_until = NULL, last_seen_at = now(), uses = uses + 1 WHERE delegate_id = p_id;
  PERFORM web.dg_log(p_id, 'login', NULL);
  RETURN true;
END $$;

-- حالة الجلسة: NULL لو الجلسة/الوكيل منتهي أو ملغى أو المالك غير فعّال
CREATE OR REPLACE FUNCTION web.dg_session_get(p_session_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('delegate_id', d.delegate_id, 'owner_user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'ad_account', d.ad_account, 'label', d.label, 'role', d.role,
         'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id), 'has_pwd', d.pwd IS NOT NULL, 'owner_name', coalesce(u.tenant_name, ''))
  FROM web.delegate_sessions s JOIN web.delegates d ON d.delegate_id = s.delegate_id JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active'
  WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now()) $$;

CREATE OR REPLACE FUNCTION web.dg_session_delete(p_session_hash text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$ DELETE FROM web.delegate_sessions WHERE session_hash = p_session_hash $$;

-- الوكيل يضع كلمة سر لرابطه بنفسه (اختياري): الخدمة تحسب scrypt؛ تنتهي كل جلساته الأخرى
CREATE OR REPLACE FUNCTION web.dg_set_pwd(p_session_hash text, p_pwd text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_id uuid;
BEGIN
  SELECT d.delegate_id INTO v_id FROM web.delegate_sessions s JOIN web.delegates d ON d.delegate_id = s.delegate_id
   WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now());
  IF v_id IS NULL THEN RETURN false; END IF;
  UPDATE web.delegates SET pwd = p_pwd, failed = 0, locked_until = NULL WHERE delegate_id = v_id;
  DELETE FROM web.delegate_sessions WHERE delegate_id = v_id AND session_hash <> p_session_hash; PERFORM web.dg_log(v_id, 'pwd_set', NULL);
  RETURN true;
END $$;

-- ===== جهة الوكيل (بعد الجلسة): كل دالة تأخذ delegate_id من جلسته وتفحص الحالة =====
CREATE OR REPLACE FUNCTION web.dg_active(p_id uuid) RETURNS boolean
LANGUAGE sql SECURITY DEFINER STABLE SET search_path = pg_catalog, web AS $$
  SELECT EXISTS (SELECT 1 FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.delegate_id = p_id AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now())) $$;

-- مسودة رفع بسقف الوكيل: أدمن فقط، حسابه فقط، تيك توك فقط، والمبلغ ضمن المتبقي. التنفيذ باسم المالك بدالة الرفع الموجودة (كل حدودها تنطبق)
CREATE OR REPLACE FUNCTION web.dg_action_create(p_id uuid, p_account text, p_kind text, p_params jsonb, p_card jsonb, p_usd numeric, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v_r jsonb;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF d.role <> 'admin' THEN RAISE EXCEPTION 'dg_role' USING ERRCODE = '42501'; END IF;
  IF p_kind <> 'tiktok_launch' OR p_account IS DISTINCT FROM d.ad_account THEN RAISE EXCEPTION 'dg_account' USING ERRCODE = '42501'; END IF;
  IF p_usd IS NULL OR p_usd > d.allowance_usd - web.dg_spent(p_id) THEN RAISE EXCEPTION 'dg_allowance' USING ERRCODE = '54000'; END IF;
  v_r := web.action_create(d.owner_user_id, d.ad_account, 'tiktok_launch', p_params, p_card, p_usd, p_cur, p_idem, p_confirm_hash);
  UPDATE web.actions SET delegate_id = p_id WHERE action_id = (v_r->>'action_id')::uuid;
  PERFORM web.dg_log(p_id, 'launch_draft', p_usd::text || '$');
  RETURN v_r;
END $$;

CREATE OR REPLACE FUNCTION web.dg_action_confirm(p_id uuid, p_action uuid, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; a web.actions; v_r jsonb;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF d.role <> 'admin' THEN RAISE EXCEPTION 'dg_role' USING ERRCODE = '42501'; END IF;
  SELECT * INTO a FROM web.actions WHERE action_id = p_action AND delegate_id = p_id AND kind = 'tiktok_launch' AND ad_account = d.ad_account;
  IF NOT FOUND THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF a.status = 'draft' AND a.usd_total > d.allowance_usd - web.dg_spent(p_id) THEN RAISE EXCEPTION 'dg_allowance' USING ERRCODE = '54000'; END IF;
  v_r := web.action_confirm(d.owner_user_id, p_action, p_confirm_hash);
  PERFORM web.dg_log(p_id, 'launch_confirm', a.usd_total::text || '$');
  RETURN v_r;
END $$;

-- إيقاف/تشغيل حملة بحساب الوكيل (مشاهد وأدمن). رقم الحملة تتحقق منه الخدمة من القراءة الحية لنفس الحساب، وتيك توك نفسه يرفض أي حملة ليست بهذا المعلن
CREATE OR REPLACE FUNCTION web.dg_status(p_id uuid, p_cid text, p_status text, p_name text, p_cur text, p_idem text, p_confirm_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v_id uuid;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id FOR UPDATE;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF p_status NOT IN ('PAUSED','ACTIVE') OR p_cid !~ '^[0-9]{5,25}$' OR p_idem !~ '^wa-[0-9a-f]{30}$' OR p_confirm_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'action_invalid' USING ERRCODE = '22023'; END IF;
  IF p_status = 'ACTIVE' AND NOT web.launch_enabled(d.owner_user_id) THEN RAISE EXCEPTION 'launch_disabled' USING ERRCODE = '42501'; END IF;
  IF (SELECT count(*) FROM web.actions WHERE delegate_id = p_id AND kind = 'campaign_status' AND created_at > now() - interval '1 hour') >= 40 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.actions (user_id, tenant_id, kind, ad_account, currency, params, card, usd_total, idem, confirm_hash, status, expires_at, delegate_id)
  VALUES (d.owner_user_id, d.tenant_id, 'campaign_status', d.ad_account, CASE WHEN upper(p_cur) = 'IQD' THEN 'IQD' ELSE 'USD' END,
          jsonb_build_object('platform', 'tiktok', 'campaign_id', p_cid, 'status', p_status, 'name', left(coalesce(p_name, ''), 80), 'delegate', p_id), '[]'::jsonb, 0, p_idem, p_confirm_hash, 'confirmed', now() + interval '15 minutes', p_id)
  RETURNING action_id INTO v_id;
  PERFORM web.dg_log(p_id, CASE WHEN p_status = 'PAUSED' THEN 'pause' ELSE 'resume' END, left(coalesce(p_name, ''), 80));
  RETURN jsonb_build_object('action_id', v_id, 'name', left(coalesce(p_name, ''), 80));
END $$;

-- رفعات الوكيل وأوامره (آخر N)
CREATE OR REPLACE FUNCTION web.dg_actions(p_id uuid, p_n int) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'status', a.status, 'message', left(coalesce(a.message, ''), 200), 'usd_total', a.usd_total, 'created_at', a.created_at,
           'name', coalesce(a.params->>'campaign_name', a.params->>'name')) AS x
    FROM web.actions a WHERE a.delegate_id = p_id AND a.status <> 'draft' AND web.dg_active(p_id) ORDER BY a.created_at DESC LIMIT least(greatest(p_n, 1), 30)) s $$;

CREATE OR REPLACE FUNCTION web.dg_action_get(p_id uuid, p_action uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('action_id', a.action_id, 'kind', a.kind, 'ad_account', a.ad_account, 'currency', a.currency, 'status', a.status, 'message', a.message, 'result', a.result, 'card', a.card,
                            'usd_total', a.usd_total, 'created_at', a.created_at, 'expires_at', a.expires_at)
  FROM web.actions a WHERE a.action_id = p_action AND a.delegate_id = p_id AND web.dg_active(p_id) $$;

-- قراءات تيك توك الحية (طابور web.reads) تُطلب باسم المالك لحساب الوكيل فقط (الحساب من الجلسة، مو من النموذج): تستعمل web.read_request الموجودة
CREATE OR REPLACE FUNCTION web.dg_read_request(p_id uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v_key text;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RAISE EXCEPTION 'dg_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','pages','pixels','interests') THEN RAISE EXCEPTION 'dg_account' USING ERRCODE = '42501'; END IF;
  v_key := CASE WHEN p_kind = 'interests' THEN p_key ELSE d.ad_account END;      -- حملات/بكسلات/صفحات الهبوط: دائماً حساب الوكيل
  IF p_kind <> 'interests' AND p_key IS DISTINCT FROM d.ad_account THEN RAISE EXCEPTION 'dg_account' USING ERRCODE = '42501'; END IF;
  RETURN web.read_request(d.owner_user_id, p_kind, v_key, p_ttl);
END $$;

CREATE OR REPLACE FUNCTION web.dg_read_get(p_id uuid, p_read uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE d web.delegates; v jsonb;
BEGIN
  SELECT * INTO d FROM web.delegates WHERE delegate_id = p_id;
  IF NOT FOUND OR d.revoked_at IS NOT NULL OR (d.expires_at IS NOT NULL AND d.expires_at < now()) THEN RETURN NULL; END IF;
  v := web.read_get(d.owner_user_id, p_read);
  IF v IS NULL OR (v->>'kind') NOT IN ('campaigns','pages','pixels','interests') THEN RETURN NULL; END IF;      -- الوكيل ما يقرأ إلا أنواع قراءاته (مو أرصدة المالك)
  RETURN v;
END $$;

DO $$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_log(uuid, text, text)', 'web.dg_spent(uuid)', 'web.dg_create(uuid, text, text, text, numeric, int, text)', 'web.dg_list(uuid)', 'web.dg_update(uuid, uuid, text, numeric, int)', 'web.dg_revoke(uuid, uuid)',
    'web.dg_rotate(uuid, uuid, text)', 'web.dg_pwd_clear(uuid, uuid)', 'web.dg_lookup(text)', 'web.dg_login_fail(uuid)', 'web.dg_session_create(uuid, text, int)', 'web.dg_session_get(text)', 'web.dg_session_delete(text)',
    'web.dg_set_pwd(text, text)', 'web.dg_active(uuid)', 'web.dg_action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text)', 'web.dg_action_confirm(uuid, uuid, text)',
    'web.dg_status(uuid, text, text, text, text, text, text)', 'web.dg_actions(uuid, int)', 'web.dg_action_get(uuid, uuid)', 'web.dg_read_request(uuid, text, text, int)', 'web.dg_read_get(uuid, uuid)'] LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
  END LOOP;
END $$;
RESET ROLE;
-- web_rt: فقط دوال الواجهة (دوال الداخل web.dg_log/dg_spent/dg_active ما تُمنح)
GRANT EXECUTE ON FUNCTION web.dg_create(uuid, text, text, text, numeric, int, text), web.dg_list(uuid), web.dg_update(uuid, uuid, text, numeric, int), web.dg_revoke(uuid, uuid), web.dg_rotate(uuid, uuid, text), web.dg_pwd_clear(uuid, uuid),
  web.dg_lookup(text), web.dg_login_fail(uuid), web.dg_session_create(uuid, text, int), web.dg_session_get(text), web.dg_session_delete(text), web.dg_set_pwd(text, text),
  web.dg_action_create(uuid, text, text, jsonb, jsonb, numeric, text, text, text), web.dg_action_confirm(uuid, uuid, text), web.dg_status(uuid, text, text, text, text, text, text),
  web.dg_actions(uuid, int), web.dg_action_get(uuid, uuid), web.dg_read_request(uuid, text, text, int), web.dg_read_get(uuid, uuid) TO web_rt;
