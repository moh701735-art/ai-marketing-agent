-- 144_web_reseller_adopt.sql : (v153.2) المالك يربط وكالة موجودة أصلاً بحسابه (حساباتها مربوطة) بوكيل باسم وكالة، بضغطة وحدة (بدل ما الوكيل يربطها بتفويض).
-- rs_adopt(owner, reseller, agency, accounts[]): يخصّص الحسابات (أو يسمّي المخصّص أصلاً بلا وكالة) لهذا الوكيل. المالك فقط (الدالة تتأكد إن الوكيل تابع له).
-- لا يكتب web.reseller_linked (أصلها المالك مو الوكيل) فالوكيل ما يعيد تفويضها ولا يرث حساب مخصّص لوكيل ثاني بالتفويض. idempotent. التراجع: 144_web_reseller_adopt_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.rs_adopt(p_owner uuid, p_rs uuid, p_agency text, p_accounts text[]) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, private, web AS $$
DECLARE r web.resellers; v_ag text := btrim(coalesce(p_agency, '')); a text; n int := 0; room int;
BEGIN
  SELECT * INTO r FROM web.resellers WHERE reseller_id = p_rs AND owner_user_id = p_owner AND revoked_at IS NULL
    AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_owner AND u.status = 'active');
  IF NOT FOUND THEN RETURN 0; END IF;
  IF char_length(v_ag) NOT BETWEEN 1 AND 40 OR v_ag ~ '[|<>[:cntrl:]]' THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  IF NOT EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency = v_ag)
     AND (SELECT count(DISTINCT agency) FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency IS NOT NULL) >= r.max_agencies THEN RAISE EXCEPTION 'agency_limit' USING ERRCODE = '54000'; END IF;
  FOREACH a IN ARRAY coalesce(p_accounts, ARRAY[]::text[]) LOOP
    IF a !~ '^[0-9]{5,25}$' THEN CONTINUE; END IF;
    IF NOT EXISTS (SELECT 1 FROM api.list_ad_accounts(web.user_ctx(p_owner)) x WHERE x.platform::text = 'tiktok' AND x.external_id = a AND x.enabled) THEN CONTINUE; END IF;
    IF EXISTS (SELECT 1 FROM web.reseller_linked l WHERE l.owner_user_id = p_owner AND l.ad_account = a AND l.reseller_id <> p_rs) THEN CONTINUE; END IF;      -- أصله وكيل ثاني (ربطه بتفويضه)
    SELECT count(*) INTO room FROM web.reseller_accounts WHERE reseller_id = p_rs AND agency = v_ag AND ad_account <> a;
    IF room >= r.max_agency_accounts THEN CONTINUE; END IF;
    IF EXISTS (SELECT 1 FROM web.reseller_accounts WHERE reseller_id = p_rs AND ad_account = a) THEN UPDATE web.reseller_accounts SET agency = v_ag WHERE reseller_id = p_rs AND ad_account = a;
    ELSE INSERT INTO web.reseller_accounts (reseller_id, ad_account, agency) VALUES (p_rs, a, v_ag); END IF;
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;
REVOKE ALL ON FUNCTION web.rs_adopt(uuid, uuid, text, text[]) FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_adopt(uuid, uuid, text, text[]) TO web_rt;
