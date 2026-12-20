-- PK/UNIQUE 已创建索引，不重复创建。以下为初步查询索引。
-- 普通 B-tree 不能直接加速任意子串 ILIKE 任意子串模式；后续考虑 pg_trgm 并实测。
CREATE INDEX idx_movies_title ON movies(title);
CREATE INDEX idx_movie_tags_tag ON movie_tags(tag_id, movie_id);
CREATE INDEX idx_ratings_movie ON ratings(movie_id);
CREATE INDEX idx_ratings_user_recent ON ratings(user_id, updated_at DESC);
CREATE INDEX idx_reviews_movie_recent ON reviews(movie_id, created_at DESC);
CREATE INDEX idx_reviews_user_recent ON reviews(user_id, updated_at DESC);
CREATE INDEX idx_watch_status_movie ON watch_status(movie_id);
CREATE INDEX idx_collections_user ON collections(user_id);
CREATE INDEX idx_collection_items_movie ON collection_items(movie_id);
CREATE INDEX idx_review_likes_review ON review_likes(review_id);
CREATE INDEX idx_follows_followed ON follows(followed_id, follower_id);
