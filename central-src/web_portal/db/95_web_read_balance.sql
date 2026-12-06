-- 95_web_read_balance.sql : نوع قراءة جديد «balance» (رصيد حساب تيك توك الإعلاني لقائمة الموقع). نفس طابور القراءات (91): الموقع يكتب طلباً فقط، العامل يقرأ tiktok.read_advertiser (قراءة فقط) ويكتب النتيجة.
-- الحساب لازم من حسابات العميل نفسه (مفعّل). فقط مخطط web. يُطبَّق بعد 91. التراجع: 95_web_read_balance_down.sql (ثم أعد تطبيق 91 لإرجاع دالة read_request الأصلية).
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.reads DROP CONSTRAINT IF EXISTS reads_kind_check;
ALTER TABLE web.reads ADD CONSTRAINT reads_kind_check CHECK (kind IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos','pixels'));

CREATE OR REPLACE FUNCTION web.read_request(p_user uuid, p_kind text, p_key text, p_ttl int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
DECLARE v_tid uuid; v_key text := btrim(coalesce(p_key, '')); v_id uuid; v_st text;
BEGIN
  SELECT u.tenant_id INTO v_tid FROM web.users u WHERE u.user_id = p_user AND u.status = 'active';
  IF v_tid IS NULL THEN RAISE EXCEPTION 'user_inactive' USING ERRCODE = '28000'; END IF;
  IF p_kind NOT IN ('campaigns','interests','pages','balance') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind IN ('campaigns','pages','balance') THEN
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
ALTER FUNCTION web.read_request(uuid, text, text, int) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.read_request(uuid, text, text, int) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.read_request(uuid, text, text, int) TO web_rt;
