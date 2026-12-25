-- 153_web_rs_no_account_cap_down.sql : يرجّع v160 (حد 1..100 والافتراضي 30). الوكلاء بأكثر من 100 يُقصّون إلى 100.
\set ON_ERROR_STOP on
SET ROLE app_owner;
UPDATE web.resellers SET max_agency_accounts = 100 WHERE max_agency_accounts > 100;
ALTER TABLE web.resellers DROP CONSTRAINT IF EXISTS resellers_max_agency_accounts_chk;
ALTER TABLE web.resellers ADD CONSTRAINT resellers_max_agency_accounts_chk CHECK (max_agency_accounts BETWEEN 1 AND 100);
ALTER TABLE web.resellers ALTER COLUMN max_agency_accounts SET DEFAULT 30;
CREATE OR REPLACE FUNCTION web.rs_set_limits(p_user uuid, p_id uuid, p_agencies int, p_accounts int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  IF p_agencies IS NULL OR p_agencies NOT BETWEEN 1 AND 30 OR p_accounts IS NULL OR p_accounts NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'rs_invalid' USING ERRCODE = '22023'; END IF;
  UPDATE web.resellers r SET max_agencies = p_agencies, max_agency_accounts = p_accounts
   WHERE r.reseller_id = p_id AND r.owner_user_id = p_user AND r.revoked_at IS NULL AND EXISTS (SELECT 1 FROM web.users u WHERE u.user_id = p_user AND u.status = 'active');
  RETURN FOUND;
END $$;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.rs_set_limits(uuid, uuid, int, int) TO web_rt;
