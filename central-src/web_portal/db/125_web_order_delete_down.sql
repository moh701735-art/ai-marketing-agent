-- تراجع 125
\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.order_delete(uuid, uuid);
