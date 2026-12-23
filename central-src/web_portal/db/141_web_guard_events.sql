-- 141_web_guard_events.sql : (v148) سجل الحارس الذكي للمعلنين — **للمدير فقط** (لوحة /admin). ما يظهر للمشتركين ولا للوكلاء ولا للمعلنين.
-- جدول منفصل عن web.delegate_log (لأن dg_list يعرض آخر 5 من delegate_log لصاحب الحساب). العامل (postgres) يكتب عبر web.guard_event؛
-- القراءة الوحيدة web.guard_events_admin(p_admin) وترجع NULL لغير المدير. idempotent. التراجع: 141_web_guard_events_down.sql.
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.guard_events (
  id bigserial PRIMARY KEY,
  delegate_id uuid NOT NULL REFERENCES web.delegates(delegate_id) ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  event text NOT NULL CHECK (char_length(event) BETWEEN 1 AND 30),
  detail text NOT NULL DEFAULT '' CHECK (char_length(detail) <= 300)
);
CREATE INDEX IF NOT EXISTS web_guard_events_at_idx ON web.guard_events (at DESC);
CREATE INDEX IF NOT EXISTS web_guard_events_dg_idx ON web.guard_events (delegate_id, id DESC);
REVOKE ALL ON web.guard_events FROM PUBLIC;
GRANT USAGE, SELECT ON SEQUENCE web.guard_events_id_seq TO app_owner;

CREATE OR REPLACE FUNCTION web.guard_event(p_id uuid, p_event text, p_detail text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.delegates WHERE delegate_id = p_id) THEN RETURN; END IF;
  INSERT INTO web.guard_events (delegate_id, event, detail) VALUES (p_id, left(coalesce(nullif(p_event, ''), 'event'), 30), left(coalesce(p_detail, ''), 300));
  DELETE FROM web.guard_events WHERE delegate_id = p_id AND id < (SELECT min(id) FROM (SELECT id FROM web.guard_events WHERE delegate_id = p_id ORDER BY id DESC LIMIT 300) t);
  IF random() < 0.02 THEN DELETE FROM web.guard_events WHERE at < now() - interval '90 days'; END IF;
END $$;

CREATE OR REPLACE FUNCTION web.guard_events_admin(p_admin uuid, p_lim int DEFAULT 40) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_admin AND u.status = 'active' AND u.is_admin) THEN RETURN NULL; END IF;
  RETURN (SELECT coalesce(jsonb_agg(x ORDER BY (x->>'id')::bigint DESC), '[]'::jsonb) FROM (
    SELECT jsonb_build_object('id', e.id, 'at', e.at, 'event', e.event, 'detail', e.detail, 'label', d.label, 'ad_account', d.ad_account,
           'owner', coalesce(nullif(u.tenant_name, ''), u.email), 'reseller', coalesce(r.name, '')) AS x
    FROM web.guard_events e JOIN web.delegates d ON d.delegate_id = e.delegate_id JOIN web.users u ON u.user_id = d.owner_user_id LEFT JOIN web.resellers r ON r.reseller_id = d.reseller_id
    ORDER BY e.id DESC LIMIT greatest(1, least(coalesce(p_lim, 40), 100))) s);
END $$;

DO $o$ DECLARE f text; BEGIN
  FOREACH f IN ARRAY ARRAY['web.guard_event(uuid, text, text)', 'web.guard_events_admin(uuid, int)']
  LOOP EXECUTE format('ALTER FUNCTION %s OWNER TO app_owner', f); EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP;
END $o$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.guard_events_admin(uuid, int) TO web_rt;
