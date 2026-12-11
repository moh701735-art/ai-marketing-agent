-- 125 (v105): حذف الطلبات (طلب المالك). صاحب الطلب فقط (user_id)، حساب فعّال، حذف نهائي. يخدم طلبات صفحات الهبوط والمحل (web.orders).
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE OR REPLACE FUNCTION web.order_delete(p_user uuid, p_order uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, web AS $$
BEGIN
  DELETE FROM web.orders o USING web.users u WHERE u.user_id = o.user_id AND u.status = 'active' AND o.order_id = p_order AND o.user_id = p_user;
  RETURN FOUND;
END $$;
ALTER FUNCTION web.order_delete(uuid, uuid) OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.order_delete(uuid, uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION web.order_delete(uuid, uuid) TO web_rt;
