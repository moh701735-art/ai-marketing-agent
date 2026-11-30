-- 102_web_review.sql : مراجعة الحملات الساعية والاقتراحات للموظف الذكي (v51). ملف جديد فقط.
-- الجداول يكتبها عامل المضيف (postgres)؛ الموقع (web_rt) ما يلمسها مباشرة، ويقرأ ملخص المالك بدالة للمدير فقط.
-- web.actions.replaces_campaign: رفعة «بدّل الحملة»: القديمة تنوقّف تلقائياً فقط بعد نجاح الجديدة (حملة الموقع نفسه).
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.actions ADD COLUMN IF NOT EXISTS replaces_campaign text;
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_replaces_check;
ALTER TABLE web.actions ADD CONSTRAINT actions_replaces_check CHECK (replaces_campaign IS NULL OR replaces_campaign ~ '^([0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$');

CREATE TABLE IF NOT EXISTS web.proposals (
  proposal_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  seq int NOT NULL CHECK (seq BETWEEN 1 AND 999),
  kind text NOT NULL CHECK (kind IN ('relaunch','repeat')),
  platform text NOT NULL CHECK (platform IN ('tiktok','meta','snapchat')),
  ad_account text NOT NULL,
  campaign_id text NOT NULL CHECK (campaign_id ~ '^([0-9]{5,25}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$'),
  source_action uuid NOT NULL REFERENCES web.actions(action_id) ON DELETE CASCADE,
  variants jsonb NOT NULL DEFAULT '[]'::jsonb,
  verdict text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','declined','expired','done','failed')),
  message text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '24 hours');
CREATE UNIQUE INDEX IF NOT EXISTS web_proposals_open_uq ON web.proposals (user_id, campaign_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS web_proposals_user_idx ON web.proposals (user_id, status, created_at DESC);
CREATE TABLE IF NOT EXISTS web.review_state (
  user_id uuid PRIMARY KEY REFERENCES web.users(user_id) ON DELETE CASCADE,
  last_review_at timestamptz,
  last_digest text NOT NULL DEFAULT '');
REVOKE ALL ON web.proposals, web.review_state FROM PUBLIC;

-- ملخص المالك (للمدير فقط، غيره NULL): الاقتراحات حسب الحالة وآخر مراجعة.
CREATE OR REPLACE FUNCTION web.review_overview(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN jsonb_build_object(
    'proposals', coalesce((SELECT jsonb_object_agg(status, n) FROM (SELECT status, count(*)::int n FROM web.proposals WHERE created_at > now() - interval '30 days' GROUP BY status) x), '{}'::jsonb),
    'reviewed_users', (SELECT count(*)::int FROM web.review_state WHERE last_review_at > now() - interval '2 hours'),
    'last_review_at', (SELECT max(last_review_at) FROM web.review_state));
END $$;

-- «تعليم الموظف» (v51): ملاحظات/نصائح يكتبها المالك بصياغته؛ تُحقن بسياق الذكاء الاصطناعي (تؤثر على الصياغة فقط، ما تنفّذ شي). إدارة للمدير فقط.
CREATE TABLE IF NOT EXISTS web.assistant_notes (
  note_id bigserial PRIMARY KEY,
  title text NOT NULL CHECK (length(title) BETWEEN 1 AND 80),
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 600),
  tags text NOT NULL DEFAULT '' CHECK (length(tags) <= 120),
  active boolean NOT NULL DEFAULT true,
  created_by uuid REFERENCES web.users(user_id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.assistant_notes FROM PUBLIC;
CREATE OR REPLACE FUNCTION web.assistant_note_add(p_user uuid, p_title text, p_body text, p_tags text) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_id bigint;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  IF (SELECT count(*) FROM web.assistant_notes WHERE active) >= 60 THEN RAISE EXCEPTION 'too_many_notes' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.assistant_notes (title, body, tags, created_by) VALUES (btrim(p_title), btrim(p_body), btrim(coalesce(p_tags, '')), p_user) RETURNING note_id INTO v_id;
  RETURN v_id;
END $$;
CREATE OR REPLACE FUNCTION web.assistant_note_set(p_user uuid, p_id bigint, p_active boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE n int;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  UPDATE web.assistant_notes SET active = p_active, updated_at = now() WHERE note_id = p_id; GET DIAGNOSTICS n = ROW_COUNT; RETURN n = 1;
END $$;
CREATE OR REPLACE FUNCTION web.assistant_notes_list(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN coalesce((SELECT jsonb_agg(jsonb_build_object('id', note_id, 'title', title, 'body', body, 'tags', tags, 'active', active) ORDER BY active DESC, note_id DESC) FROM web.assistant_notes), '[]'::jsonb);
END $$;
ALTER FUNCTION web.assistant_note_add(uuid, text, text, text) OWNER TO app_owner;
ALTER FUNCTION web.assistant_note_set(uuid, bigint, boolean) OWNER TO app_owner;
ALTER FUNCTION web.assistant_notes_list(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.assistant_note_add(uuid, text, text, text), web.assistant_note_set(uuid, bigint, boolean), web.assistant_notes_list(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.assistant_note_add(uuid, text, text, text), web.assistant_note_set(uuid, bigint, boolean), web.assistant_notes_list(uuid) TO web_rt;
-- آخر تقرير ساعي للموظف الذكي لهذا المستخدم فقط (آخر 3 أيام): يظهر ببطاقة بأعلى لوحة العميل.
CREATE OR REPLACE FUNCTION web.latest_report(p_user uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') THEN RETURN NULL; END IF;
  RETURN (SELECT jsonb_build_object('body', m.body, 'created_at', m.created_at) FROM web.chat_messages m
           WHERE m.user_id = p_user AND m.role = 'assistant' AND m.payload->>'kind' = 'report' AND m.created_at > now() - interval '3 days' ORDER BY m.msg_id DESC LIMIT 1);
END $$;
ALTER FUNCTION web.latest_report(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.latest_report(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.latest_report(uuid) TO web_rt;
ALTER FUNCTION web.review_overview(uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.review_overview(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.review_overview(uuid) TO web_rt;
RESET ROLE;
