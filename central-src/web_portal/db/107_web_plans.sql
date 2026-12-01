-- 107_web_plans.sql : (v56) باقات الاشتراك الثلاث. المفتاح: core.tenants.features.plan_tier = 'p1' | 'p2' | 'p3'. بدون المفتاح = كامل (كل المشتركين الحاليين والتجربة بلا تغيير).
--   p1: تيك توك + فيسبوك (بدون إنستغرام) + سناب | بدون الموظف الذكي (محادثة/تقرير ساعي/اقتراحات) | بدون واتساب | 0 صفحات هبوط
--   p2: تيك توك + فيسبوك + إنستغرام (بدون سناب) | موظف ذكي | واتساب (تقرير يومي + تنبيهات إيقاف/تحذير) | 3 صفحات هبوط
--   p3: كل المنصات (تيك توك، فيسبوك، إنستغرام، سناب) | موظف ذكي | واتساب | 15 صفحة هبوط
-- حارس الصرف (الإيقاف التلقائي) يبقى شغّال لكل الباقات (أمان فلوس). فقط مخطط web. التراجع: 107_web_plans_down.sql
\set ON_ERROR_STOP on
ALTER TABLE web.chat_messages ADD COLUMN IF NOT EXISTS wa_sent_at timestamptz;
ALTER TABLE web.chat_messages ADD COLUMN IF NOT EXISTS wa_tries smallint NOT NULL DEFAULT 0;
SET ROLE app_owner;

CREATE OR REPLACE FUNCTION web.plan_tier(p_user uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; t text;
BEGIN
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN ''; END IF;
  t := coalesce(api.readiness_facts(v_ctx)->'features'->>'plan_tier', '');
  RETURN CASE WHEN t IN ('p1', 'p2', 'p3') THEN t ELSE '' END;
END $$;

-- feat: tiktok | meta | snapchat | instagram | chat | wa
CREATE OR REPLACE FUNCTION web.plan_allows(p_user uuid, p_feat text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE t text := web.plan_tier(p_user);
BEGIN
  IF t = '' THEN RETURN true; END IF;
  RETURN CASE p_feat
    WHEN 'tiktok' THEN true WHEN 'meta' THEN true
    WHEN 'snapchat' THEN t IN ('p1', 'p3')
    WHEN 'instagram' THEN t IN ('p2', 'p3')
    WHEN 'chat' THEN t IN ('p2', 'p3')
    WHEN 'wa' THEN t IN ('p2', 'p3')
    ELSE false END;
END $$;

CREATE OR REPLACE FUNCTION web.plan_pages(p_user uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE web.plan_tier(p_user) WHEN 'p1' THEN 0 WHEN 'p2' THEN 3 WHEN 'p3' THEN 15 ELSE 10 END $$;

CREATE OR REPLACE FUNCTION web.plan_info(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT jsonb_build_object('tier', web.plan_tier(p_user), 'pages', web.plan_pages(p_user), 'snapchat', web.plan_allows(p_user, 'snapchat'), 'instagram', web.plan_allows(p_user, 'instagram'),
                            'chat', web.plan_allows(p_user, 'chat'), 'wa', web.plan_allows(p_user, 'wa'))
  WHERE EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active') $$;

-- المحادثة/الموظف الذكي (والتقرير الساعي وكل رسائل الموظف لأنها تمر بنفس الدالة): نفس منطق 86 + شرط الباقة
CREATE OR REPLACE FUNCTION web.chat_enabled(p_user uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE v_ctx text; v_facts jsonb;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' AND (u.trial_ends_at IS NULL OR u.trial_ends_at > now())) THEN RETURN false; END IF;
  v_ctx := web.user_ctx(p_user); IF v_ctx IS NULL THEN RETURN false; END IF;
  v_facts := api.readiness_facts(v_ctx);
  IF coalesce(v_facts->'features'->>'plan_tier', '') = 'p1' THEN RETURN false; END IF;
  RETURN (coalesce(v_facts->>'status', '') = 'READY' AND coalesce(v_facts->'features'->>'web_launch', '') <> 'false') OR coalesce(v_facts->'features'->>'web_chat', '') = 'true';
END $$;

-- حارس الباقة على الرفع: منصة خارج الباقة أو إنستغرام بباقة 1 ← ترفض (مسودة أو تأكيد)
CREATE OR REPLACE FUNCTION web.plan_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE t text; plat text;
BEGIN
  IF NEW.kind IN ('tiktok_launch', 'meta_launch', 'snap_launch') AND (TG_OP = 'INSERT' OR (NEW.status = 'confirmed' AND OLD.status IS DISTINCT FROM 'confirmed')) THEN
    t := web.plan_tier(NEW.user_id);
    IF t <> '' THEN
      plat := CASE NEW.kind WHEN 'tiktok_launch' THEN 'tiktok' WHEN 'meta_launch' THEN 'meta' ELSE 'snapchat' END;
      IF NOT web.plan_allows(NEW.user_id, plat) THEN RAISE EXCEPTION 'plan_platform' USING ERRCODE = '54000'; END IF;
      IF plat = 'meta' AND NOT web.plan_allows(NEW.user_id, 'instagram')
         AND (jsonb_typeof(NEW.params->'placements') IS DISTINCT FROM 'array' OR NEW.params->>'placements' ILIKE '%instagram%') THEN
        RAISE EXCEPTION 'plan_instagram' USING ERRCODE = '54000';
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS web_plan_guard ON web.actions;
CREATE TRIGGER web_plan_guard BEFORE INSERT OR UPDATE OF status ON web.actions FOR EACH ROW EXECUTE FUNCTION web.plan_guard();

ALTER FUNCTION web.plan_tier(uuid) OWNER TO app_owner;
ALTER FUNCTION web.plan_allows(uuid, text) OWNER TO app_owner;
ALTER FUNCTION web.plan_pages(uuid) OWNER TO app_owner;
ALTER FUNCTION web.plan_info(uuid) OWNER TO app_owner;
ALTER FUNCTION web.chat_enabled(uuid) OWNER TO app_owner;
ALTER FUNCTION web.plan_guard() OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.plan_tier(uuid), web.plan_allows(uuid, text), web.plan_pages(uuid), web.plan_info(uuid), web.chat_enabled(uuid), web.plan_guard() FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.plan_info(uuid), web.chat_enabled(uuid) TO web_rt;
