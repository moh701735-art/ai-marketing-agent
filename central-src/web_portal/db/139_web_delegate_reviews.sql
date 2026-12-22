-- 139_web_delegate_reviews.sql : (v145) بطاقة «حالة حملاتي» للمعلن: بعد الرفع تظهر «قيد المراجعة» ثم «نشطة» أو «مرفوضة» (من حالة مجموعة الإعلان بتيك توك).
-- العامل (postgres) يقرأ الحالة كل ~دقيقتين ويحفظها بعمود reviews؛ الواجهة تقرأها عبر dg_list/dg_session_get. idempotent. التراجع: 139_web_delegate_reviews_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
ALTER TABLE web.delegates ADD COLUMN IF NOT EXISTS reviews jsonb;

-- للعامل فقط: المعلنون الأدمن الفعّالون اللي رفعوا حملات آخر 14 يوم (آخر 15 حملة لكل واحد) + حالاتها المحفوظة
CREATE OR REPLACE FUNCTION web.dg_review_targets() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'owner_user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'ad_account', d.ad_account, 'label', d.label,
           'reviews', coalesce(d.reviews, '{}'::jsonb),
           'launches', (SELECT coalesce(jsonb_agg(jsonb_build_object('cid', l.cid, 'name', l.nm, 'usd', l.usd, 'age_s', l.age) ORDER BY l.ts DESC), '[]'::jsonb) FROM (
                SELECT a.result->>'campaign_id' AS cid, coalesce(a.params->>'campaign_name', a.params->>'name', '') AS nm, a.usd_total AS usd, extract(epoch FROM now() - a.created_at)::bigint AS age, a.created_at AS ts
                FROM web.actions a WHERE a.delegate_id = d.delegate_id AND a.kind = 'tiktok_launch' AND a.status = 'done' AND (a.result->>'campaign_id') ~ '^[0-9]{5,25}$' AND a.created_at > now() - interval '14 days'
                ORDER BY a.created_at DESC LIMIT 15) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active'
    WHERE d.role = 'admin' AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now())
      AND EXISTS (SELECT 1 FROM web.actions a WHERE a.delegate_id = d.delegate_id AND a.kind = 'tiktok_launch' AND a.status = 'done' AND (a.result->>'campaign_id') ~ '^[0-9]{5,25}$' AND a.created_at > now() - interval '14 days')
    ORDER BY d.created_at LIMIT 200) s $$;

CREATE OR REPLACE FUNCTION web.dg_review_save(p_id uuid, p_reviews jsonb) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  UPDATE web.delegates SET reviews = p_reviews WHERE delegate_id = p_id AND jsonb_typeof(p_reviews) = 'object' $$;

CREATE OR REPLACE FUNCTION web.dg_list(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(x ORDER BY x->>'created_at' DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('delegate_id', d.delegate_id, 'label', d.label, 'ad_account', d.ad_account, 'role', d.role, 'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id),
           'has_pwd', d.pwd IS NOT NULL, 'expires_at', d.expires_at, 'revoked', d.revoked_at IS NOT NULL, 'expired', d.expires_at IS NOT NULL AND d.expires_at < now(), 'last_seen_at', d.last_seen_at, 'uses', d.uses, 'created_at', d.created_at,
           'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'fee_exempt', d.fee_exempt, 'auto_renew', d.auto_renew, 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL,
           'log', (SELECT coalesce(jsonb_agg(jsonb_build_object('at', l.at, 'event', l.event, 'detail', l.detail) ORDER BY l.id DESC), '[]'::jsonb) FROM (SELECT * FROM web.delegate_log g WHERE g.delegate_id = d.delegate_id ORDER BY g.id DESC LIMIT 5) l)) AS x
    FROM web.delegates d JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active' WHERE d.owner_user_id = p_user ORDER BY d.created_at DESC LIMIT 100) s $$;

CREATE OR REPLACE FUNCTION web.dg_session_get(p_session_hash text) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('delegate_id', d.delegate_id, 'owner_user_id', d.owner_user_id, 'tenant_id', d.tenant_id, 'ad_account', d.ad_account, 'label', d.label, 'role', d.role,
         'allowance', d.allowance_usd, 'spent', web.dg_spent(d.delegate_id), 'has_pwd', d.pwd IS NOT NULL, 'stat', d.stat, 'reviews', d.reviews, 'spend_out', d.spend_out_at IS NOT NULL, 'daily_limit', d.daily_limit, 'today_used', web.dg_today_used(d.delegate_id), 'owner_name', coalesce(u.tenant_name, ''))
  FROM web.delegate_sessions s JOIN web.delegates d ON d.delegate_id = s.delegate_id JOIN web.users u ON u.user_id = d.owner_user_id AND u.status = 'active'
  WHERE s.session_hash = p_session_hash AND s.expires_at > now() AND d.revoked_at IS NULL AND (d.expires_at IS NULL OR d.expires_at > now()) $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.dg_review_targets()', 'web.dg_review_save(uuid, jsonb)', 'web.dg_list(uuid)', 'web.dg_session_get(text)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.dg_list(uuid), web.dg_session_get(text) TO web_rt;
