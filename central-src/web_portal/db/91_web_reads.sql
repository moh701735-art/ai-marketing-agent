-- 91_web_reads.sql : قراءات حية من تيك توك لصفحة الحساب (حملات الحساب مثل Ads Manager، وبحث الاهتمامات لاحقاً). الموقع (المكشوف) يكتب «طلب قراءة» فقط ويقرأ نتيجته؛
-- عامل المضيف (web-actions) ينفّذ القراءة عبر Broker (عمليات قراءة فقط) ويكتب النتيجة. النتيجة تنعاد استعمالها خلال ttl (حتى ما نضغط على Broker/تيك توك).
-- حدود: 30 قراءة جديدة/10 دقايق لكل مستخدم، الحساب لازم من حسابات العميل نفسه (مفعّل). فقط مخطط web. التراجع: 91_web_reads_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE TABLE IF NOT EXISTS web.reads (
  read_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES web.users(user_id) ON DELETE CASCADE,
  tenant_id uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('campaigns','interests')),
  key text NOT NULL CHECK (char_length(key) BETWEEN 1 AND 80),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','processing','done','failed')),
  result jsonb,
  message text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now());
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos','pixels'));   -- 'balance' (هجرة 95) هنا أيضاً: install يعيد تطبيق 91 كل مرة، والصفوف الموجودة لازم تبقى مقبولة
CREATE INDEX IF NOT EXISTS web_reads_queue_idx ON web.reads (status, created_at) WHERE status IN ('pending','processing');
CREATE INDEX IF NOT EXISTS web_reads_user_idx ON web.reads (user_id, kind, key, created_at DESC);
REVOKE ALL ON web.reads FROM PUBLIC;

-- طلب قراءة: يرجّع القراءة الحديثة (done خلال ttl، أو قيد التنفيذ آخر دقيقتين) بدل ما يعمل ثانية.
CREATE OR REPLACE FUNCTION web.read_request(p_user uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_key text := btrim(coalesce(p_key, '')); v_id uuid; v_st text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','interests','pages') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind IN ('campaigns','pages') THEN
    IF v_key !~ '^[0-9]{5,25}$' OR NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.platform::text = 'tiktok' AND a.external_id = v_key AND a.enabled) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSE
    v_key := lower(regexp_replace(v_key, '[[:cntrl:]]+', ' ', 'g'));
    IF char_length(v_key) < 2 OR char_length(v_key) > 40 THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  END IF;
  SELECT r.read_id, r.status INTO v_id, v_st FROM web.reads r WHERE r.user_id = p_user AND r.kind = p_kind AND r.key = v_key
     AND ((r.status = 'done' AND r.updated_at > now() - make_interval(secs => greatest(p_ttl, 0))) OR (r.status IN ('pending','processing') AND r.created_at > now() - interval '2 minutes')) ORDER BY r.created_at DESC LIMIT 1;
  IF v_id IS NOT NULL THEN RETURN jsonb_build_object('read_id', v_id, 'status', v_st, 'reused', true); END IF;
  DELETE FROM web.reads WHERE user_id = p_user AND created_at < now() - interval '2 days';
  IF (SELECT count(*) FROM web.reads WHERE user_id = p_user AND created_at > now() - interval '10 minutes') >= 30 THEN RAISE EXCEPTION 'rate_limited' USING ERRCODE = '54000'; END IF;
  INSERT INTO web.reads (user_id, tenant_id, kind, key) VALUES (p_user, v_tid, p_kind, v_key) RETURNING read_id INTO v_id;
  RETURN jsonb_build_object('read_id', v_id, 'status', 'pending', 'reused', false);
END $$;

-- نتيجة قراءة المستخدم نفسه فقط.
CREATE OR REPLACE FUNCTION web.read_get(p_user uuid, p_read uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('kind', r.kind, 'status', r.status, 'message', r.message, 'result', r.result, 'updated_at', r.updated_at) FROM web.reads r JOIN web.users u ON u.user_id = r.user_id AND u.status = 'active' WHERE r.read_id = p_read AND r.user_id = p_user $$;

ALTER FUNCTION web.read_request(uuid, text, text, int) OWNER TO app_owner;
ALTER FUNCTION web.read_get(uuid, uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.read_request(uuid, text, text, int), web.read_get(uuid, uuid) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.read_request(uuid, text, text, int), web.read_get(uuid, uuid) TO web_rt;
-- العامل يستلم الطلبات ويكتب النتائج بصلاحية postgres (docker exec) مثل بقية العمال.
