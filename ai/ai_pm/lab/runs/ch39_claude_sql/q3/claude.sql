WITH cohort AS (
    SELECT user_id, date(signup_date) AS signup_day
    FROM users
    WHERE date(signup_date) BETWEEN '2026-10-01' AND '2026-10-31'
),
retained AS (
    SELECT c.user_id
    FROM cohort AS c
    WHERE EXISTS (
        SELECT 1
        FROM events AS e
        WHERE e.user_id = c.user_id
          AND e.name = 'booking_page_viewed'
          AND julianday(date(e.ts)) - julianday(c.signup_day) BETWEEN 7 AND 13
    )
)
SELECT
    (SELECT COUNT(*) FROM cohort)   AS cohort_users,
    (SELECT COUNT(*) FROM retained) AS retained_users,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM retained)
              / NULLIF((SELECT COUNT(*) FROM cohort), 0),
        1
    ) AS retention_pct;
