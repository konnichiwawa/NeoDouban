-- Incremental migration. Executed within one transaction. No core rows deleted.
-- A batch identifies evidence bytes, not a claim of a new live crawl.
CREATE TABLE IF NOT EXISTS import_batches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset_sha256 TEXT NOT NULL UNIQUE CHECK (dataset_sha256 ~ '^[0-9a-f]{64}$'),
    dataset_name TEXT NOT NULL CHECK (length(btrim(dataset_name)) > 0),
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS movie_source_evidence (
    batch_id BIGINT REFERENCES import_batches(id) ON DELETE CASCADE,
    movie_id BIGINT REFERENCES movies(id) ON DELETE CASCADE,
    listing_url TEXT NOT NULL CHECK (length(btrim(listing_url)) > 0),
    listing_fetched_at TIMESTAMPTZ NOT NULL,
    archive_url TEXT NOT NULL CHECK (length(btrim(archive_url)) > 0),
    archive_line INTEGER NOT NULL CHECK (archive_line > 0),
    archive_movie_id TEXT NOT NULL CHECK (length(btrim(archive_movie_id)) > 0),
    synopsis_method TEXT NOT NULL CHECK (length(btrim(synopsis_method)) > 0),
    PRIMARY KEY (batch_id, movie_id),
    UNIQUE (batch_id, archive_url, archive_line)
);
CREATE TABLE IF NOT EXISTS review_source_evidence (
    batch_id BIGINT REFERENCES import_batches(id) ON DELETE CASCADE,
    review_id BIGINT REFERENCES reviews(id) ON DELETE CASCADE,
    archive_url TEXT NOT NULL CHECK (length(btrim(archive_url)) > 0),
    locator_kind TEXT NOT NULL CHECK (locator_kind IN ('jsonl','csv')),
    source_row INTEGER NOT NULL CHECK (source_row > 0),
    source_comment_id BIGINT CHECK (source_comment_id > 0),
    comment_date DATE NOT NULL,
    original_content_sha256 TEXT NOT NULL CHECK (original_content_sha256 ~ '^[0-9a-f]{64}$'),
    original_stars SMALLINT NOT NULL CHECK (original_stars BETWEEN 1 AND 5),
    match_basis TEXT NOT NULL CHECK (length(btrim(match_basis)) > 0),
    excerpt_method TEXT NOT NULL CHECK (length(btrim(excerpt_method)) > 0),
    PRIMARY KEY (batch_id, review_id),
    UNIQUE (batch_id, archive_url, source_row),
    CHECK ((locator_kind = 'jsonl' AND source_comment_id IS NOT NULL)
        OR (locator_kind = 'csv' AND source_comment_id IS NULL))
);
CREATE INDEX IF NOT EXISTS idx_movie_evidence_movie ON movie_source_evidence(movie_id);
CREATE INDEX IF NOT EXISTS idx_review_evidence_review ON review_source_evidence(review_id);
CREATE INDEX IF NOT EXISTS idx_watch_status_user_recent ON watch_status(user_id, updated_at DESC);

-- Prevent a direct SQL reassignment of a review author from circumventing the self-like rule.
CREATE OR REPLACE FUNCTION v2_reject_review_reassignment() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.user_id IS DISTINCT FROM OLD.user_id OR NEW.movie_id IS DISTINCT FROM OLD.movie_id THEN
        RAISE check_violation USING MESSAGE='Review author and movie are immutable';
    END IF;
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS v2_review_identity_guard ON reviews;
CREATE TRIGGER v2_review_identity_guard BEFORE UPDATE OF user_id, movie_id ON reviews
FOR EACH ROW EXECUTE FUNCTION v2_reject_review_reassignment();

-- Independent provenance statistics: keeps official five-star ranking semantics unchanged.
CREATE OR REPLACE VIEW movie_rating_origin_stats AS
SELECT m.id AS movie_id,
       count(r.stars) FILTER (WHERE u.is_imported) AS imported_count,
       round(avg(r.stars) FILTER (WHERE u.is_imported),2) AS imported_average,
       count(r.stars) FILTER (WHERE NOT u.is_imported) AS local_count,
       round(avg(r.stars) FILTER (WHERE NOT u.is_imported),2) AS local_average
FROM movies m LEFT JOIN ratings r ON r.movie_id=m.id
LEFT JOIN users u ON u.id=r.user_id GROUP BY m.id;

-- Analytic SQL: window ranking within each tag; ties receive the same rank.
CREATE OR REPLACE VIEW genre_rating_rank AS
SELECT t.id AS tag_id,t.name AS tag_name,m.id AS movie_id,m.title,
       s.average_rating,s.rating_count,
       dense_rank() OVER (PARTITION BY t.id ORDER BY s.average_rating DESC) AS genre_rank
FROM tags t JOIN movie_tags mt ON mt.tag_id=t.id
JOIN movies m ON m.id=mt.movie_id
JOIN movie_rating_stats s ON s.movie_id=m.id
WHERE s.rating_count>0;

CREATE OR REPLACE VIEW import_batch_summary AS
SELECT b.id,b.dataset_sha256,b.dataset_name,b.registered_at,
       (SELECT count(*) FROM movie_source_evidence e WHERE e.batch_id=b.id) AS movie_count,
       (SELECT count(*) FROM review_source_evidence e WHERE e.batch_id=b.id) AS review_count
FROM import_batches b;
