-- 个人项目/模拟数据验证 · 指标视图（SQLite 语法）
-- 约定：campaign_id != 'all' 且 ad_group_id = 'all' 为活动级汇总行；
--       ad_group_id != 'all' 为明细行（搜索词/定向/关键词）。

DROP VIEW IF EXISTS v_campaign_daily;
DROP VIEW IF EXISTS v_detail_daily;
DROP VIEW IF EXISTS v_daily_total;
DROP VIEW IF EXISTS v_search_term_total;
DROP VIEW IF EXISTS v_weekly_total;

CREATE VIEW v_campaign_daily AS
SELECT
  date, platform, campaign_type, campaign_id, campaign_name, placement, targeting, budget,
  SUM(impressions) AS impressions, SUM(clicks) AS clicks,
  ROUND(SUM(spend), 2) AS spend, SUM(orders) AS orders, ROUND(SUM(sales), 2) AS sales,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(sales), 0), 4) AS acos,
  ROUND(1.0 * SUM(sales) / NULLIF(SUM(spend), 0), 4) AS roas,
  ROUND(1.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 4) AS ctr,
  ROUND(1.0 * SUM(orders) / NULLIF(SUM(clicks), 0), 4) AS cvr,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(clicks), 0), 4) AS cpc,
  ROUND(1.0 * SUM(sales) / NULLIF(SUM(orders), 0), 4) AS aov,
  ROUND(1.0 * SUM(spend) / NULLIF(MAX(budget), 0), 4) AS budget_usage
FROM ads_clean
WHERE campaign_id != 'all' AND ad_group_id = 'all'
GROUP BY date, platform, campaign_type, campaign_id, campaign_name, placement, targeting, budget;

CREATE VIEW v_detail_daily AS
SELECT
  date, platform, campaign_type, campaign_id, campaign_name, ad_group_id, ad_group_name,
  keyword, search_term, match_type, placement, targeting,
  SUM(impressions) AS impressions, SUM(clicks) AS clicks,
  ROUND(SUM(spend), 2) AS spend, SUM(orders) AS orders, ROUND(SUM(sales), 2) AS sales,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(sales), 0), 4) AS acos,
  ROUND(1.0 * SUM(sales) / NULLIF(SUM(spend), 0), 4) AS roas,
  ROUND(1.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 4) AS ctr,
  ROUND(1.0 * SUM(orders) / NULLIF(SUM(clicks), 0), 4) AS cvr,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(clicks), 0), 4) AS cpc
FROM ads_clean
WHERE campaign_id != 'all' AND ad_group_id != 'all'
GROUP BY date, platform, campaign_type, campaign_id, campaign_name, ad_group_id, ad_group_name,
         keyword, search_term, match_type, placement, targeting;

CREATE VIEW v_daily_total AS
SELECT
  date,
  SUM(impressions) AS impressions, SUM(clicks) AS clicks,
  ROUND(SUM(spend), 2) AS spend, SUM(orders) AS orders, ROUND(SUM(sales), 2) AS sales,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(sales), 0), 4) AS acos,
  ROUND(1.0 * SUM(sales) / NULLIF(SUM(spend), 0), 4) AS roas,
  ROUND(1.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 4) AS ctr,
  ROUND(1.0 * SUM(orders) / NULLIF(SUM(clicks), 0), 4) AS cvr
FROM v_campaign_daily
GROUP BY date;

CREATE VIEW v_search_term_total AS
SELECT
  campaign_id, campaign_name, search_term, keyword, match_type, platform,
  SUM(impressions) AS impressions, SUM(clicks) AS clicks,
  ROUND(SUM(spend), 2) AS spend, SUM(orders) AS orders, ROUND(SUM(sales), 2) AS sales,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(sales), 0), 4) AS acos,
  ROUND(1.0 * SUM(orders) / NULLIF(SUM(clicks), 0), 4) AS cvr,
  ROUND(1.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 4) AS ctr,
  COUNT(DISTINCT date) AS active_days
FROM v_detail_daily
WHERE search_term != 'all'
GROUP BY campaign_id, campaign_name, search_term, keyword, match_type, platform;

CREATE VIEW v_weekly_total AS
SELECT
  date(date, 'weekday 0', '-6 days') AS week_start,
  platform,
  SUM(impressions) AS impressions, SUM(clicks) AS clicks,
  ROUND(SUM(spend), 2) AS spend, SUM(orders) AS orders, ROUND(SUM(sales), 2) AS sales,
  ROUND(1.0 * SUM(spend) / NULLIF(SUM(sales), 0), 4) AS acos,
  ROUND(1.0 * SUM(sales) / NULLIF(SUM(spend), 0), 4) AS roas,
  ROUND(1.0 * SUM(clicks) / NULLIF(SUM(impressions), 0), 4) AS ctr,
  ROUND(1.0 * SUM(orders) / NULLIF(SUM(clicks), 0), 4) AS cvr
FROM v_campaign_daily
GROUP BY date(date, 'weekday 0', '-6 days'), platform;
