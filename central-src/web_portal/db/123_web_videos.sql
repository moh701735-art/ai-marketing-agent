-- 123 (v89): فيديوهات الشرح بالموقع (يوتيوب غير مدرج). المالك يضيف/يخفي بـctl، والصفحات (حتى الضيف) تقرأ المعتمد فقط عبر دالة بلا أي بيانات مستخدم.
-- جدول + دالة SECURITY DEFINER لـweb_rt فقط. آمنة لإعادة التطبيق. فقط مخطط web؛ ما تلمس أي جدول/دالة قائمة. التراجع: 123_web_videos_down.sql
\set ON_ERROR_STOP on
SET ROLE app_owner;
CREATE TABLE IF NOT EXISTS web.tutorial_videos (
  id bigserial PRIMARY KEY,
  title text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 80),
  descr text NOT NULL DEFAULT '' CHECK (char_length(descr) <= 200),
  yt_id text NOT NULL CHECK (yt_id ~ '^[A-Za-z0-9_-]{11}$'),
  sort int NOT NULL DEFAULT 100 CHECK (sort BETWEEN 0 AND 100000),
  status text NOT NULL DEFAULT 'approved' CHECK (status IN ('approved','hidden')),
  created_at timestamptz NOT NULL DEFAULT now());
REVOKE ALL ON web.tutorial_videos FROM PUBLIC;

CREATE OR REPLACE FUNCTION web.videos_list() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, web AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object('id', v.id, 'title', v.title, 'descr', v.descr, 'yt_id', v.yt_id) ORDER BY v.sort, v.id), '[]'::jsonb)
  FROM (SELECT * FROM web.tutorial_videos WHERE status = 'approved' ORDER BY sort, id LIMIT 12) v $$;
ALTER FUNCTION web.videos_list() OWNER TO app_owner;
REVOKE ALL ON FUNCTION web.videos_list() FROM PUBLIC;
RESET ROLE;
GRANT EXECUTE ON FUNCTION web.videos_list() TO web_rt;
