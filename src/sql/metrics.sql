-- 个人项目/模拟数据验证 · 标准指标查询（与 Python 聚合口径一致）

-- Q1 每日总览
SELECT * FROM v_daily_total ORDER BY date;

-- Q2 活动级每日指标
SELECT date, platform, campaign_id, campaign_name, impressions, clicks, spend, orders, sales,
       acos, roas, ctr, cvr, cpc, budget_usage
FROM v_campaign_daily ORDER BY date, campaign_id;

-- Q3 高花费零转化搜索词（否定词候选，口径 N1）
SELECT campaign_id, search_term, match_type, spend, clicks, orders, active_days
FROM v_search_term_total
WHERE orders = 0 AND spend >= 15.0 AND clicks >= 15
ORDER BY spend DESC;

-- Q4 高转化低曝光词（增量机会候选，口径 O1）
SELECT campaign_id, search_term, impressions, clicks, orders, cvr, ctr, acos
FROM v_search_term_total
WHERE orders >= 2 AND cvr >= 0.08 AND ctr >= 0.01 AND acos <= 0.30
ORDER BY cvr DESC;

-- Q5 平台周度汇总
SELECT * FROM v_weekly_total ORDER BY week_start, platform;
