-- 112 (v65): الحساب المجاني = أول 3 حملات (مجموع تيك توك + فيسبوك/إنستغرام + سناب) + أول صفحة هبوط واحدة.
-- يستبدل دوال 103/107 بنفس التواقيع (CREATE OR REPLACE، idempotent)؛ الصلاحيات تبقى. السقوف المالية للتجربة (50$/رفعة، 100$/يوم) ما تتغير.
\set ON_ERROR_STOP on
SET ROLE app_owner;

CREATE OR REPLACE FUNCTION web.trial_limit_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
BEGIN
  IF NEW.kind IN ('tiktok_launch','meta_launch','snap_launch') AND (TG_OP = 'INSERT' OR (NEW.status = 'confirmed' AND OLD.status IS DISTINCT FROM 'confirmed')) THEN
    IF web.is_trial(NEW.user_id) AND (SELECT count(*) FROM web.actions a WHERE a.tenant_id = NEW.tenant_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch')
                                              AND a.status IN ('confirmed','processing','done') AND a.action_id <> NEW.action_id) >= 3 THEN
      RAISE EXCEPTION 'trial_limit' USING ERRCODE = '54000';
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION web.launch_quota(p_user uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
  SELECT jsonb_build_object('limited', web.is_trial(u.user_id), 'max', 3,
           'used', (SELECT count(*) FROM web.actions a WHERE a.tenant_id = u.tenant_id AND a.kind IN ('tiktok_launch','meta_launch','snap_launch') AND a.status IN ('confirmed','processing','done')))
  FROM web.users u WHERE u.user_id = p_user AND u.status = 'active' $$;

-- صفحات الهبوط: حساب التجربة = صفحة وحدة مجاناً؛ الباقات وغيرها بدون تغيير
CREATE OR REPLACE FUNCTION web.plan_pages(p_user uuid) RETURNS int
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT CASE WHEN web.plan_tier(p_user) = '' AND web.is_trial(p_user) THEN 1
              ELSE CASE web.plan_tier(p_user) WHEN 'p1' THEN 0 WHEN 'p2' THEN 3 WHEN 'p3' THEN 15 ELSE 10 END END $$;
