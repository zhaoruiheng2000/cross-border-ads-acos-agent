# -*- coding: utf-8 -*-
"""生成模拟 Amazon SP/SD/SB 与 TikTok 广告报表（个人项目/模拟数据验证）。

固定随机种子，保证结果可复现；所有数值均为模拟，不代表真实店铺表现。
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
SEED = 20261224
START = date(2026, 12, 1)
DAYS = 14

# 活动基础配置（模拟参数）
# term = (明细标识, 关键词, 匹配方式, 广告位, 点击权重, CVR系数, CPC系数)
CAMPAIGNS = [
    {
        "id": "SP-01", "name": "核心品类-精准防守", "platform": "AMZ_SP", "type": "SP",
        "ad_group": "AG-SP-01-CORE", "targeting": "关键词", "placement": "搜索顶部",
        "base_clicks": 420, "cpc": 0.80, "ctr": 0.035, "cvr": 0.100, "aov": 32.0, "budget": 420.0,
        "terms": [
            ("auraseal case", "auraseal case", "精准", "搜索顶部", 0.35, 1.15, 1.00),
            ("magnetic phone case", "magnetic phone case", "精准", "搜索顶部", 0.30, 1.10, 1.00),
            ("waterproof case iphone", "waterproof case", "词组", "商品页", 0.20, 0.95, 0.95),
            ("shockproof phone cover", "shockproof cover", "词组", "搜索顶部", 0.10, 0.80, 1.05),
            ("phone case", "phone case", "广泛", "商品页", 0.05, 0.50, 1.00),
        ],
    },
    {
        "id": "SP-02", "name": "核心品类-广泛拓词", "platform": "AMZ_SP", "type": "SP",
        "ad_group": "AG-SP-02-BROAD", "targeting": "关键词", "placement": "商品页",
        "base_clicks": 252, "cpc": 0.85, "ctr": 0.028, "cvr": 0.160, "aov": 30.0, "budget": 300.0,
        "terms": [
            ("best phone case 2026", "best phone case", "词组", "搜索顶部", 0.32, 1.10, 1.00),
            ("phone case compatible magsafe", "magsafe case", "词组", "搜索顶部", 0.22, 1.40, 0.95),
            ("waterproof magnetic case", "waterproof magnetic case", "精准", "商品页", 0.04, 4.00, 0.90),
            ("cheap phone case wholesale", "phone case", "广泛", "商品页", 0.16, 0.00, 1.10),
            ("free phone case sample", "phone case", "广泛", "商品页", 0.14, 0.00, 1.00),
            ("diy phone case tutorial", "phone case", "广泛", "搜索顶部", 0.12, 0.00, 0.95),
        ],
    },
    {
        "id": "SP-03", "name": "新品推广-自动", "platform": "AMZ_SP", "type": "SP",
        "ad_group": "AG-SP-03-AUTO", "targeting": "关键词", "placement": "搜索顶部",
        "base_clicks": 144, "cpc": 0.55, "ctr": 0.024, "cvr": 0.110, "aov": 26.0, "budget": 140.0,
        "terms": [
            ("new arrival phone case", "new phone case", "自动", "搜索顶部", 0.45, 1.10, 1.00),
            ("matte case for iphone", "matte case", "自动", "商品页", 0.35, 1.00, 1.00),
            ("case for new model", "new model case", "自动", "首页", 0.20, 0.90, 1.00),
        ],
    },
    {
        "id": "SD-01", "name": "商品页再营销", "platform": "AMZ_SD", "type": "SD",
        "ad_group": "AG-SD-01-RETARGET", "targeting": "再营销", "placement": "商品页",
        "base_clicks": 180, "cpc": 0.70, "ctr": 0.012, "cvr": 0.090, "aov": 30.0, "budget": 180.0,
        "terms": [
            ("再营销-加购未购", "ALL", "ALL", "商品页", 0.60, 1.20, 1.00),
            ("再营销-浏览未加购", "ALL", "ALL", "详情页", 0.40, 0.80, 1.00),
        ],
    },
    {
        "id": "SD-02", "name": "竞品ASIN定向", "platform": "AMZ_SD", "type": "SD",
        "ad_group": "AG-SD-02-ASIN", "targeting": "商品定向", "placement": "详情页",
        "base_clicks": 121, "cpc": 0.75, "ctr": 0.011, "cvr": 0.080, "aov": 28.0, "budget": 150.0,
        "terms": [
            ("竞品ASIN-A", "ALL", "ALL", "详情页", 0.60, 0.90, 1.00),
            ("竞品ASIN-B", "ALL", "ALL", "商品页", 0.40, 0.70, 1.05),
        ],
    },
    {
        "id": "SB-01", "name": "品牌词防守", "platform": "AMZ_SB", "type": "SB",
        "ad_group": "AG-SB-01-BRAND", "targeting": "关键词", "placement": "搜索顶部",
        "base_clicks": 300, "cpc": 0.90, "ctr": 0.060, "cvr": 0.140, "aov": 34.0, "budget": 360.0,
        "terms": [
            ("auraseal", "auraseal", "精准", "搜索顶部", 0.60, 1.20, 1.00),
            ("auraseal official", "auraseal official", "精准", "搜索顶部", 0.40, 1.10, 1.00),
        ],
    },
    {
        "id": "SB-02", "name": "竞品词投放", "platform": "AMZ_SB", "type": "SB",
        "ad_group": "AG-SB-02-COMPETITOR", "targeting": "关键词", "placement": "搜索顶部",
        "base_clicks": 144, "cpc": 0.65, "ctr": 0.018, "cvr": 0.060, "aov": 28.0, "budget": 160.0,
        "terms": [
            ("竞品品牌词-X", "竞品品牌词-X", "精准", "搜索顶部", 0.50, 1.00, 1.00),
            ("竞品品牌词-Y", "竞品品牌词-Y", "词组", "搜索顶部", 0.30, 0.80, 1.00),
            ("高端防护壳对比", "高端防护壳", "词组", "搜索顶部", 0.20, 0.90, 1.00),
        ],
    },
    {
        "id": "TT-01", "name": "短视频种草对照", "platform": "TIKTOK", "type": "TIKTOK",
        "ad_group": "AG-TT-01-AUDIENCE", "targeting": "受众", "placement": "信息流",
        "base_clicks": 200, "cpc": 0.50, "ctr": 0.010, "cvr": 0.050, "aov": 25.0, "budget": 160.0,
        "terms": [
            ("受众-数码爱好者", "ALL", "ALL", "信息流", 0.60, 1.10, 1.00),
            ("受众-新婚家庭", "ALL", "ALL", "信息流", 0.40, 0.80, 1.00),
        ],
    },
]

FIELDS = [
    "date", "platform", "campaign_type", "campaign_id", "campaign_name",
    "ad_group_id", "ad_group_name", "keyword", "search_term", "match_type",
    "placement", "targeting", "impressions", "clicks", "spend", "orders", "sales", "budget",
]

HEADERS_CN = {
    "date": "统计日期", "platform": "平台", "campaign_type": "推广类型",
    "campaign_id": "活动编号", "campaign_name": "活动名称",
    "ad_group_id": "广告组编号", "ad_group_name": "广告组名称",
    "keyword": "关键词", "search_term": "实际搜索词", "match_type": "匹配方式",
    "placement": "广告位", "targeting": "定向类型", "impressions": "曝光量",
    "clicks": "点击量", "spend": "花费(USD模拟)", "orders": "广告订单数",
    "sales": "广告销售额(USD模拟)", "budget": "日预算(USD模拟)",
}


def anomaly_multipliers(cid: str, d: date):
    """返回 (cpc倍数, cvr倍数, ctr倍数, 点击倍数, 订单强制归零)。"""
    cpc_m, cvr_m, ctr_m, clicks_m, zero_orders = 1.0, 1.0, 1.0, 1.0, False
    day = d.day
    if cid == "SP-02" and day in (10, 11, 12):
        cpc_m, cvr_m = 2.20, 0.40          # A1: 竞价抬升 + 转化回落
    if cid == "SD-01" and day == 12:
        ctr_m, clicks_m = 0.30, 0.42       # A2: 曝光涨、点击率骤降（素材更换）
    if cid == "SP-03" and day == 13:
        zero_orders = True                 # A3: 模拟断货导致零订单
    if cid == "SP-01" and day in (11, 12, 13, 14):
        clicks_m, cpc_m = 1.25, 0.92       # A6: 预算触顶且 ACOS 健康
    if cid == "SB-02" and day in (13, 14):
        cpc_m, cvr_m = 1.55, 0.55          # E7: 竞品词抢占、ACOS 恶化
    return cpc_m, cvr_m, ctr_m, clicks_m, zero_orders


def build_rows():
    rng = random.Random(SEED)
    detail_rows = []
    campaign_rows = []
    budget_rows = []
    for i in range(DAYS):
        d = START + timedelta(days=i)
        ds = d.isoformat()
        season = 1.0 + 0.06 * math.sin(i * 0.9) + (0.08 if d.weekday() >= 5 else 0.0)
        for c in CAMPAIGNS:
            cid = c["id"]
            cpc_m, cvr_m, ctr_m, clicks_m, zero_orders = anomaly_multipliers(cid, d)
            budget = c["budget"]
            budget_rows.append({"date": ds, "campaign_id": cid, "campaign_name": c["name"],
                                "platform": c["platform"], "budget": f"{budget:.2f}"})
            day_detail = []
            for term, kw, match, placement, weight, cvr_f, cpc_f in c["terms"]:
                noise_c = rng.uniform(0.92, 1.08)
                clicks = max(1, round(c["base_clicks"] * weight * season * clicks_m * noise_c))
                # 异常 2 的曝光放大：保持点击按 ctr_m 缩减
                imp_factor = 1.60 if (cid == "SD-01" and d.day == 12) else 1.0
                impressions = max(clicks, round(clicks / (c["ctr"] * ctr_m) * imp_factor * rng.uniform(0.95, 1.05)))
                spend_noise = rng.uniform(0.99, 1.01) if (cid == "SP-01" and d.day in (11, 12, 13, 14)) else rng.uniform(0.96, 1.04)
                spend = clicks * c["cpc"] * cpc_f * cpc_m * spend_noise
                orders = 0 if zero_orders else round(clicks * c["cvr"] * cvr_f * cvr_m * rng.uniform(0.88, 1.12))
                sales = orders * c["aov"] * rng.uniform(0.97, 1.03)
                row = {
                    "date": ds, "platform": c["platform"], "campaign_type": c["type"],
                    "campaign_id": cid, "campaign_name": c["name"],
                    "ad_group_id": c["ad_group"], "ad_group_name": c["ad_group"] + "-" + c["name"],
                    "keyword": kw,
                    "search_term": term if c["type"] == "SP" else "ALL",
                    "match_type": match, "placement": placement, "targeting": c["targeting"],
                    "impressions": impressions, "clicks": clicks,
                    "spend": round(spend, 2), "orders": orders, "sales": round(sales, 2),
                    "budget": f"{budget:.2f}",
                }
                day_detail.append(row)
            detail_rows.extend(day_detail)
            # 活动级 = 明细汇总，保证上下层口径完全一致
            campaign_rows.append({
                "date": ds, "platform": c["platform"], "campaign_type": c["type"],
                "campaign_id": cid, "campaign_name": c["name"],
                "ad_group_id": "ALL", "ad_group_name": "ALL",
                "keyword": "ALL", "search_term": "ALL", "match_type": "ALL",
                "placement": c["placement"], "targeting": c["targeting"],
                "impressions": sum(r["impressions"] for r in day_detail),
                "clicks": sum(r["clicks"] for r in day_detail),
                "spend": round(sum(r["spend"] for r in day_detail), 2),
                "orders": sum(r["orders"] for r in day_detail),
                "sales": round(sum(r["sales"] for r in day_detail), 2),
                "budget": f"{budget:.2f}",
            })
    return detail_rows, campaign_rows, budget_rows


def inject_dirty(rows, rng):
    """注入模拟脏数据：重复、汇总行、空值、货币符号、日期格式、空格、非法数值。"""
    out = [dict(r) for r in rows]
    # 1) 2% 完全重复行
    dups = rng.sample(out, max(1, int(len(out) * 0.02)))
    out.extend(dict(r) for r in dups)
    # 2) 10% 日期格式混用
    for r in out:
        if rng.random() < 0.10:
            r["date"] = r["date"].replace("-", "/")
    # 3) 3% 花费带货币符号或千分位
    for r in out:
        if rng.random() < 0.03:
            r["spend"] = "$" + format(float(r["spend"]), ",.2f")
    # 4) 明细行 1.5% 空值 / N/A（避免活动级汇总行缺失导致整日活动不可观测）
    for r in out:
        if r.get("ad_group_id") != "all" and rng.random() < 0.015:
            r[rng.choice(["clicks", "spend", "orders", "sales"])] = rng.choice(["", "N/A"])
    # 5) 搜索词首尾空格
    for r in out:
        if r["search_term"] != "ALL" and rng.random() < 0.05:
            r["search_term"] = "  " + r["search_term"].upper() + " "
    # 6) 汇总行混入
    sample = dict(out[0])
    sample.update({"campaign_name": "TOTAL", "campaign_id": "TOTAL", "search_term": "ALL"})
    out.append(sample)
    # 7) 显式非法行：负花费、曝光=0但点击>0
    bad1 = dict(out[0]); bad1["spend"] = "-12.50"; bad1["date"] = START.isoformat()
    bad2 = dict(out[0]); bad2["impressions"] = 0; bad2["clicks"] = 17; bad2["date"] = START.isoformat()
    out.extend([bad1, bad2])
    rng.shuffle(out)
    return out


def write_csv(path: Path, rows, fieldnames=FIELDS):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def main():
    rng = random.Random(SEED + 1)
    detail_rows, campaign_rows, budget_rows = build_rows()

    files = {
        "sp_campaign_raw.csv": [r for r in campaign_rows if r["platform"] == "AMZ_SP"],
        "sp_search_term_raw.csv": [r for r in detail_rows if r["platform"] == "AMZ_SP"],
        "sd_campaign_raw.csv": [r for r in campaign_rows if r["platform"] == "AMZ_SD"],
        "sd_targeting_raw.csv": [r for r in detail_rows if r["platform"] == "AMZ_SD"],
        "sb_campaign_raw.csv": [r for r in campaign_rows if r["platform"] == "AMZ_SB"],
        "sb_keyword_raw.csv": [r for r in detail_rows if r["platform"] == "AMZ_SB"],
        "tiktok_campaign_raw.csv": [r for r in campaign_rows if r["platform"] == "TIKTOK"],
        "tiktok_targeting_raw.csv": [r for r in detail_rows if r["platform"] == "TIKTOK"],
    }
    for name, rows in files.items():
        dirty = inject_dirty(rows, rng)
        write_csv(RAW / name, dirty)
        print(f"[生成] {name}: 干净 {len(rows)} 行 -> 含脏数据 {len(dirty)} 行")

    write_csv(RAW / "budget_plan.csv", budget_rows,
              fieldnames=["date", "campaign_id", "campaign_name", "platform", "budget"])

    events = [
        {"date": "2026-12-10", "campaign_id": "SP-02", "event_type": "竞价调整",
         "event_desc": "广泛匹配竞价上调 + 搜索置顶溢价提高（模拟事件）"},
        {"date": "2026-12-12", "campaign_id": "SD-01", "event_type": "素材更换",
         "event_desc": "展示广告主图/素材更换（模拟事件）"},
        {"date": "2026-12-13", "campaign_id": "SP-03", "event_type": "库存异常",
         "event_desc": "新品关键 SKU 模拟断货，广告继续投放"},
        {"date": "2026-12-13", "campaign_id": "SB-02", "event_type": "竞争变化",
         "event_desc": "竞品加大品牌词投放（模拟事件）"},
        {"date": "2026-12-14", "campaign_id": "SP-01", "event_type": "预算调整",
         "event_desc": "优质词预算接近触顶，暂未上调（模拟事件）"},
    ]
    with (RAW / "ops_events.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "campaign_id", "event_type", "event_desc"])
        w.writeheader()
        w.writerows(events)

    meta = {
        "label": "个人项目/模拟数据验证",
        "seed": SEED,
        "date_range": [START.isoformat(), (START + timedelta(days=DAYS - 1)).isoformat()],
        "days": DAYS,
        "campaigns": len(CAMPAIGNS),
        "headers_cn": HEADERS_CN,
        "injected_anomalies": {
            "A1": "SP-02 12-10~12-12 CPC抬升+转化回落",
            "A2": "SD-01 12-12 CTR骤降",
            "A3": "SP-03 12-13 断货零订单",
            "A4": "SP-02 高花费零转化搜索词",
            "A5": "SP-02 高转化低曝光词",
            "A6": "SP-01 12-11~12-14 预算触顶且ACOS健康",
            "A7": "SB-02 12-13~12-14 竞品词抢占",
        },
    }
    (RAW / "模拟数据元信息.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[完成] 模拟数据生成完毕：{RAW}")


if __name__ == "__main__":
    main()
