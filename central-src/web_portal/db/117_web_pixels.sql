-- 117 (v79c): (أ) قراءة «بكسلات الحساب» (tiktok.read_pixels، قراءة فقط) ليختار العميل بكسله؛ المفتاح = رقم حساب تيك توك مفعّل للمستخدم.
--             (ب) حقل اختياري tt_pixel بمحتوى صفحة الهبوط = كود بكسل تيك توك (حروف كبيرة وأرقام فقط 8–32) يُحقَن بالصفحة العامة لإرسال أحداث تحويل حقيقية.
-- آخر هجرة تعيد تعريف web.read_request وweb.lp_clean (نسخ 113 و106 + الفرع/الحقل الجديد فقط)؛ آمنة لإعادة التطبيق.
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
  IF p_kind NOT IN ('campaigns','interests','pages','balance','bcbalance','menubal','snaptarget','snapmedia','meta_interests','page_videos','pixels') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind = 'bcbalance' THEN v_key := 'bc'; ELSIF p_kind = 'menubal' THEN v_key := 'all'; ELSIF v_key IN ('bc','all') THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
  IF p_kind IN ('bcbalance','menubal') THEN NULL;
  ELSIF p_kind = 'page_videos' THEN      -- v67: فيديوهات صفحة العميل (المفتاح = رقم صفحة من صفحاته المربوطة فقط)
    IF v_key !~ '^[0-9]{5,25}$' OR NOT EXISTS (SELECT 1 FROM api.list_pages(web.user_ctx(p_user)) p WHERE p.page_id::text = v_key) THEN RAISE EXCEPTION 'page_invalid' USING ERRCODE = '22023'; END IF;
  ELSIF p_kind IN ('snaptarget','snapmedia') THEN
    IF v_key !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' OR NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.platform::text = 'snapchat' AND a.external_id = v_key) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSIF p_kind IN ('campaigns','pages','balance','pixels') THEN      -- v79c: pixels = حساب تيك توك فقط
    IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.external_id = v_key
                   AND ((a.platform::text = 'tiktok' AND v_key ~ '^[0-9]{5,25}$') OR (p_kind = 'balance' AND a.platform::text = 'meta' AND v_key ~ '^act_[0-9]{5,25}$'))) THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
  ELSE
    v_key := lower(regexp_replace(v_key, '[[:cntrl:]]+', ' ', 'g'));
    IF char_length(v_key) < 2 OR char_length(v_key) > 40 THEN RAISE EXCEPTION 'bad_read' USING ERRCODE = '22023'; END IF;
    IF p_kind = 'meta_interests' AND NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_user)) a WHERE a.enabled AND a.platform::text = 'meta') THEN RAISE EXCEPTION 'account_invalid' USING ERRCODE = '22023'; END IF;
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

-- (ب) تنظيف محتوى صفحة الهبوط + حقل tt_pixel الاختياري (يُحفظ بالمحتوى فقط إذا موجود؛ الصفحات القديمة بلا تغيير)
CREATE OR REPLACE FUNCTION web.lp_clean(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SET search_path = pg_catalog, web AS $$
DECLARE
  v_title text; v_desc text; v_biz text; v_cta text; v_del text; v_phone text; v_price bigint; v_old bigint; v_tpl int;
  v_bul jsonb := '[]'::jsonb; v_govs jsonb := '[]'::jsonb; b text; g text; e jsonb; v_px text;
BEGIN
  IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_title := btrim(coalesce(p->>'title', '')); v_desc := btrim(coalesce(p->>'desc', '')); v_biz := btrim(coalesce(p->>'business', ''));
  v_cta := btrim(coalesce(nullif(btrim(p->>'cta'), ''), 'اطلب الآن')); v_del := btrim(coalesce(p->>'delivery', '')); v_phone := btrim(coalesce(p->>'phone', ''));
  IF (v_title || v_desc || v_biz || v_cta || v_del) ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF char_length(v_title) NOT BETWEEN 2 AND 80 OR char_length(v_desc) > 600 OR char_length(v_biz) NOT BETWEEN 2 AND 60
     OR char_length(v_cta) NOT BETWEEN 2 AND 30 OR char_length(v_del) > 120 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p->>'price', '') !~ '^[0-9]{1,9}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_price := (p->>'price')::bigint; IF v_price < 1 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF coalesce(p->>'old_price', '') <> '' THEN
    IF p->>'old_price' !~ '^[0-9]{1,9}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
    v_old := (p->>'old_price')::bigint; IF v_old <= v_price THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  END IF;
  IF coalesce(nullif(p->>'tpl', ''), '1') !~ '^[1-3]$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_tpl := coalesce(nullif(p->>'tpl', ''), '1')::int;
  IF v_phone <> '' AND v_phone !~ '^07[3-9][0-9]{8}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  v_px := btrim(coalesce(p->>'tt_pixel', ''));      -- v79c: كود بكسل تيك توك (حروف كبيرة وأرقام فقط)؛ فاضي = بدون بكسل
  IF v_px <> '' AND v_px !~ '^[A-Z0-9]{8,32}$' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
  IF p ? 'bullets' THEN
    IF jsonb_typeof(p->'bullets') <> 'array' OR jsonb_array_length(p->'bullets') > 5 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
    FOR e IN SELECT * FROM jsonb_array_elements(p->'bullets') LOOP
      IF jsonb_typeof(e) <> 'string' THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      b := btrim(e #>> '{}');
      IF b ~ '[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]' OR char_length(b) > 100 THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      IF b <> '' THEN v_bul := v_bul || to_jsonb(b); END IF;
    END LOOP;
  END IF;
  IF p ? 'govs' AND jsonb_typeof(p->'govs') = 'array' AND jsonb_array_length(p->'govs') > 0 THEN
    FOR e IN SELECT * FROM jsonb_array_elements(p->'govs') LOOP
      g := e #>> '{}';
      IF jsonb_typeof(e) <> 'string' OR NOT (g = ANY (web.lp_govs())) THEN RAISE EXCEPTION 'bad_content' USING ERRCODE = '22023'; END IF;
      IF NOT v_govs ? g THEN v_govs := v_govs || to_jsonb(g); END IF;
    END LOOP;
  ELSE
    SELECT jsonb_agg(x) INTO v_govs FROM unnest(web.lp_govs()) x;
  END IF;
  RETURN (jsonb_build_object('title', v_title, 'desc', v_desc, 'business', v_biz, 'cta', v_cta, 'delivery', v_del, 'phone', v_phone,
    'price', v_price, 'old_price', v_old, 'tpl', v_tpl, 'bullets', v_bul, 'govs', v_govs,
    'ask_district', coalesce(p->>'ask_district', 'true') = 'true', 'ask_notes', coalesce(p->>'ask_notes', 'true') = 'true')
    || CASE WHEN v_px <> '' THEN jsonb_build_object('tt_pixel', v_px) ELSE '{}'::jsonb END);
END $$;
ALTER FUNCTION web.lp_clean(jsonb) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.lp_clean(jsonb) FROM PUBLIC;
RESET ROLE;
