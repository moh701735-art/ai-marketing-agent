-- 126 (v107): قراءة معاملات رفعة تيك توك فاشلة لصاحبها فقط (لخيار «ارفعها كفيديو عادي» بموافقة العميل). ما ترجع أي شي لرفعة مستخدم ثاني أو لحالة غير failed.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.action_replay_src(p_user uuid, p_action uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('kind', a.kind, 'ad_account', a.ad_account, 'currency', a.currency, 'params', a.params, 'message', a.message, 'result', a.result)
  FROM web.actions a JOIN web.users u ON u.user_id = a.user_id AND u.status = 'active'
  WHERE a.action_id = p_action AND a.user_id = p_user AND a.kind = 'tiktok_launch' AND a.status = 'failed' $$;
ALTER FUNCTION web.action_replay_src(uuid, uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.action_replay_src(uuid, uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.action_replay_src(uuid, uuid) TO web_rt;
