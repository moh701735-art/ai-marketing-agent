\set ON_ERROR_STOP on
SET ROLE app_owner;
DROP FUNCTION IF EXISTS web.latest_report(uuid), web.review_overview(uuid), web.assistant_note_add(uuid, text, text, text), web.assistant_note_set(uuid, bigint, boolean), web.assistant_notes_list(uuid);
DROP TABLE IF EXISTS web.proposals, web.review_state, web.assistant_notes;
ALTER TABLE web.actions DROP CONSTRAINT IF EXISTS actions_replaces_check;
ALTER TABLE web.actions DROP COLUMN IF EXISTS replaces_campaign;
RESET ROLE;
