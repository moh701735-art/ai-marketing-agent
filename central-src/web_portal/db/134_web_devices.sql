-- 134_web_devices.sql : (v123) حد الأجهزة: كل اشتراك يفتح من موبايل واحد + لابتوب واحد فقط. الجهاز = كوكي طويل `dv` (هاشه فقط هنا) ونوعه من User-Agent.
-- جهاز ثاني من نفس النوع يُرفض إذا جلسة الأول فعّالة (غير منتهية وآخر استعمال خلال 24 ساعة)؛ نفس الجهاز يبدّل جلسته؛ الأدمن (is_admin) معفى.
-- الجلسات القديمة (بلا نوع) ما تحجز شيء. تسجيل الخروج/«نسيت كلمة السر» (تحذف كل الجلسات) يفكّان الحجز. idempotent. التراجع: 134_web_devices_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.sessions ADD COLUMN IF NOT EXISTS device_kind text CHECK (device_kind IN ('mobile', 'desktop'));
ALTER TABLE web.sessions ADD COLUMN IF NOT EXISTS device_hash text CHECK (device_hash ~ '^[0-9a-f]{64}$');
ALTER TABLE web.sessions ADD COLUMN IF NOT EXISTS device_label text CHECK (char_length(device_label) <= 60);
ALTER TABLE web.sessions ADD COLUMN IF NOT EXISTS last_seen_at timestamptz;
CREATE INDEX IF NOT EXISTS web_sessions_dev_idx ON web.sessions (user_id, device_kind);

CREATE OR REPLACE FUNCTION web.session_create_dev(p_user uuid, p_hash text, p_ttl_h int, p_kind text, p_dev text, p_label text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_admin boolean; b record;
BEGIN
  IF p_ttl_h IS NULL OR p_ttl_h NOT BETWEEN 1 AND 720 THEN RAISE EXCEPTION 'bad_ttl' USING ERRCODE = '22023'; END IF;
  IF p_kind IS NULL OR p_kind NOT IN ('mobile', 'desktop') OR p_dev IS NULL OR p_dev !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'bad_device' USING ERRCODE = '22023'; END IF;
  SELECT u.is_admin INTO v_admin FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' FOR UPDATE;      -- يقفل صف المستخدم: دخولان متزامنان ما يفلتان من الحد
  IF NOT FOUND THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  DELETE FROM web.sessions WHERE expires_at <= now();
  DELETE FROM web.sessions WHERE user_id = p_user AND device_hash = p_dev;                                          -- نفس الجهاز: الجلسة الجديدة تبدّل القديمة
  IF NOT coalesce(v_admin, false) THEN
    SELECT s.device_label AS lab, coalesce(s.last_seen_at, s.created_at) AS seen INTO b FROM web.sessions s
     WHERE s.user_id = p_user AND s.device_kind = p_kind AND s.device_hash IS DISTINCT FROM p_dev AND coalesce(s.last_seen_at, s.created_at) > now() - interval '24 hours'
     ORDER BY coalesce(s.last_seen_at, s.created_at) DESC LIMIT 1;
    IF FOUND THEN RETURN jsonb_build_object('ok', false, 'kind', p_kind, 'label', coalesce(b.lab, ''), 'seen', b.seen); END IF;
  END IF;
  INSERT INTO web.sessions (session_hash, user_id, expires_at, device_kind, device_hash, device_label, last_seen_at)
  VALUES (p_hash, p_user, now() + make_interval(hours => p_ttl_h), p_kind, p_dev, left(coalesce(p_label, ''), 60), now());
  DELETE FROM web.sessions WHERE user_id = p_user AND session_hash NOT IN (SELECT session_hash FROM web.sessions WHERE user_id = p_user ORDER BY created_at DESC LIMIT 5);
  RETURN jsonb_build_object('ok', true);
END $$;

CREATE OR REPLACE FUNCTION web.session_touch(p_hash text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.sessions SET last_seen_at = now() WHERE session_hash = p_hash AND (last_seen_at IS NULL OR last_seen_at < now() - interval '5 minutes') $$;

ALTER FUNCTION web.session_create_dev(uuid, text, int, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.session_touch(text) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.session_create_dev(uuid, text, int, text, text, text), web.session_touch(text) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.session_create_dev(uuid, text, int, text, text, text), web.session_touch(text) TO web_rt;
