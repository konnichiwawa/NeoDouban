-- 站内评分（含确有来源星级的导入记录）与豆瓣来源十分制评分独立。
CREATE VIEW movie_rating_stats AS
SELECT m.id AS movie_id,
       round(avg(r.stars), 2) AS average_rating,
       count(r.stars) AS rating_count,
       count(*) FILTER (WHERE r.stars = 1) AS stars_1,
       count(*) FILTER (WHERE r.stars = 2) AS stars_2,
       count(*) FILTER (WHERE r.stars = 3) AS stars_3,
       count(*) FILTER (WHERE r.stars = 4) AS stars_4,
       count(*) FILTER (WHERE r.stars = 5) AS stars_5
FROM movies m LEFT JOIN ratings r ON r.movie_id = m.id
GROUP BY m.id;
CREATE VIEW review_like_stats AS
SELECT r.id AS review_id, count(l.user_id) AS like_count
FROM reviews r LEFT JOIN review_likes l ON l.review_id = r.id
GROUP BY r.id;
