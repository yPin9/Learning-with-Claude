-- name: 哪些決定沒有連到任何洞察
SELECT d.id, COALESCE(d.backlog, '') AS backlog, d.title
FROM decisions d LEFT JOIN decision_insights di ON di.decision = d.id
WHERE di.insight IS NULL;

-- name: 哪些決定靠的是過期的洞察
SELECT d.id, d.title, i.id AS insight, i.review_by, d.decided_on
FROM decisions d JOIN decision_insights di ON di.decision = d.id JOIN insights i ON i.id = di.insight
WHERE i.review_by < :today;

-- name: 哪些洞察有反對的觀察
SELECT i.id, i.statement, o.id AS obs, o.observation
FROM insights i JOIN evidence e ON e.insight = i.id AND e.stance = '反對' JOIN observations o ON o.id = e.observation;

-- name: 每個洞察的支持有多厚
SELECT i.id,
       COUNT(DISTINCT CASE WHEN o.quality = '具體' THEN substr(o.source, 1, 3) END) AS sources,
       COUNT(DISTINCT CASE WHEN o.quality = '具體' THEN o.kind END) AS kinds,
       i.statement
FROM insights i JOIN evidence e ON e.insight = i.id AND e.stance = '支持' JOIN observations o ON o.id = e.observation
GROUP BY i.id ORDER BY sources, i.id;

-- name: 哪些洞察還沒有影響任何決定
SELECT i.id, i.statement
FROM insights i LEFT JOIN decision_insights di ON di.insight = i.id
WHERE di.decision IS NULL;

-- name: 開新研究之前，先查代訂
SELECT o.id, o.date, o.segment, o.observation, COALESCE(o.quote, '') AS quote
FROM observations o WHERE o.tag = '代訂' ORDER BY o.date;

-- name: BL-03 上線後，哪些洞察要重新確認
SELECT id, statement FROM insights WHERE ' ' || recheck_when || ' ' LIKE '% BL-03 %';

-- name: 原始資料過了保存期限還沒刪
SELECT id, source, raw_delete_by FROM observations WHERE raw_delete_by < :today;

-- name: 淑芬撤回同意，刪掉 I03 之後哪些洞察變薄
SELECT i.id, i.statement,
       COUNT(*) AS before_n, SUM(o.source NOT LIKE 'I03-%') AS after_n
FROM insights i JOIN evidence e ON e.insight = i.id AND e.stance = '支持' JOIN observations o ON o.id = e.observation
GROUP BY i.id HAVING after_n < before_n;
