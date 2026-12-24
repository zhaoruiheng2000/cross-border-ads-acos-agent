# -*- coding: utf-8 -*-
"""指标计算、异常识别、归因路径、否定词与增量机会建议（个人项目/模拟数据验证）。"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RULES = json.loads((ROOT / "src" / "rules.json").read_text(encoding="utf-8"))
LABEL = RULES["project_label"]


def add_metrics(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["acos"] = d["spend"] / d["sales"].replace(0, np.nan)
    d["roas"] = d["sales"] / d["spend"].replace(0, np.nan)
    d["ctr"] = d["clicks"] / d["impressions"].replace(0, np.nan)
    d["cvr"] = d["orders"] / d["clicks"].replace(0, np.nan)
    d["cpc"] = d["spend"] / d["clicks"].replace(0, np.nan)
    d["aov"] = d["sales"] / d["orders"].replace(0, np.nan)
    if "budget" in d.columns:
        d["budget_usage"] = d["spend"] / d["budget"].replace(0, np.nan)
    return d


def agg(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    num = ["impressions", "clicks", "spend", "orders", "sales"]
    g = df.groupby(keys, as_index=False)[num].sum()
    if "budget" in df.columns:
        b = df.groupby(keys, as_index=False)["budget"].max()
        g = g.merge(b, on=keys, how="left")
    return add_metrics(g)


def ratio_str(v, pct=True):
    if v is None or pd.isna(v):
        return "无有效值"
    return f"{v * 100:.2f}%" if pct else f"{v:.2f}"


def to_records(df: pd.DataFrame):
    """转为严格 JSON 安全的记录列表（NaN/Inf -> None，numpy 标量 -> Python 标量）。"""
    import math
    out = []
    for rec in df.to_dict("records"):
        clean = {}
        for k, v in rec.items():
            if v is None:
                clean[k] = None
            elif isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                clean[k] = None
            elif hasattr(v, "item"):
                clean[k] = v.item()
            else:
                clean[k] = v
        out.append(clean)
    return out


def main():
    df = pd.read_csv(PROC / "ads_clean.csv", encoding="utf-8-sig")
    events = pd.read_csv(ROOT / "data" / "raw" / "ops_events.csv", encoding="utf-8-sig")
    events["date"] = pd.to_datetime(events["date"]).dt.strftime("%Y-%m-%d")
    events["campaign_id"] = events["campaign_id"].str.lower()

    camp_rows = df[(df["campaign_id"] != "all") & (df["ad_group_id"] == "all")].copy()
    detail_rows = df[(df["campaign_id"] != "all") & (df["ad_group_id"] != "all")].copy()

    campaign_daily = agg(camp_rows, ["date", "platform", "campaign_type", "campaign_id",
                                     "campaign_name", "placement", "targeting", "budget"])
    daily_total = agg(campaign_daily, ["date"]).sort_values("date")
    detail_daily = agg(detail_rows, ["date", "platform", "campaign_type", "campaign_id",
                                     "campaign_name", "ad_group_id", "ad_group_name", "keyword",
                                     "search_term", "match_type", "placement", "targeting"])
    search_term = agg(detail_rows[detail_rows["search_term"] != "all"],
                      ["platform", "campaign_id", "campaign_name", "search_term", "keyword", "match_type"])
    st_days = (detail_rows[detail_rows["search_term"] != "all"]
               .groupby(["campaign_id", "search_term"], as_index=False)["date"].nunique()
               .rename(columns={"date": "active_days"}))
    search_term = search_term.merge(st_days, on=["campaign_id", "search_term"], how="left")
    placement_summary = agg(detail_rows, ["campaign_id", "campaign_name", "placement"])

    for name, data in [("daily_metrics.csv", daily_total),
                       ("campaign_daily.csv", campaign_daily),
                       ("detail_daily.csv", detail_daily),
                       ("search_term_metrics.csv", search_term),
                       ("placement_summary.csv", placement_summary)]:
        data.to_csv(PROC / name, index=False, encoding="utf-8-sig")

    # ---------- 异常识别与归因 ----------
    anomalies = []
    campaign_daily = campaign_daily.sort_values(["campaign_id", "date"]).reset_index(drop=True)
    for idx, row in campaign_daily.iterrows():
        cid, ds = row["campaign_id"], row["date"]
        hist = campaign_daily[(campaign_daily["campaign_id"] == cid) &
                              (campaign_daily["date"] < ds)].tail(RULES["baseline_window_days"])
        base = None
        if len(hist) >= RULES["min_baseline_days"]:
            base = agg(hist, ["campaign_id"]).iloc[0]
        peer = campaign_daily[(campaign_daily["date"] == ds) &
                              (campaign_daily["platform"] == row["platform"]) &
                              (campaign_daily["campaign_id"] != cid)]
        peer_agg = agg(peer, ["date"]).iloc[0] if len(peer) else None

        signals = []
        spend, sales = float(row["spend"]), float(row["sales"])
        acos = row["acos"]
        acos_high = False
        if spend >= RULES["min_spend_for_anomaly"]:
            if sales == 0:
                acos_high = True
                signals.append("ACOS_有花费无销售")
            elif acos is not None and pd.notna(acos):
                if base is not None and pd.notna(base["acos"]) and base["acos"] > 0:
                    # 相对基线突增才判异常；长期偏高的活动按 1.5 倍偏离判定，避免慢性偏高天天误报
                    if acos >= base["acos"] * RULES["acos_baseline_ratio"] and acos >= RULES["target_acos"]:
                        acos_high = True
                        signals.append("ACOS_超7日基线1.5倍")
                        if acos >= RULES["acos_abs_high"]:
                            signals.append("ACOS_超绝对高危线")
                elif acos >= RULES["acos_abs_high"]:
                    acos_high = True
                    signals.append("ACOS_超绝对高危线")

        ctr_drop = False
        if row["impressions"] >= RULES["min_impressions_for_ctr"] and base is not None and pd.notna(base["ctr"]) and base["ctr"] > 0:
            if row["ctr"] <= base["ctr"] * RULES["ctr_baseline_drop_ratio"]:
                ctr_drop = True
                signals.append("CTR_骤降")
        cvr_drop = False
        if row["clicks"] >= RULES["min_clicks_for_cvr"]:
            if sales == 0 and spend >= RULES["min_spend_for_anomaly"]:
                cvr_drop = True
                signals.append("CVR_归零")
            elif base is not None and pd.notna(base["cvr"]) and base["cvr"] > 0:
                if row["cvr"] <= base["cvr"] * RULES["cvr_baseline_drop_ratio"]:
                    cvr_drop = True
                    signals.append("CVR_骤降")

        budget_cap = (pd.notna(row["budget_usage"]) and
                      row["budget_usage"] >= RULES["budget_usage_high"] and
                      pd.notna(acos) and acos <= RULES["target_acos"])
        competitor_high = (row["campaign_type"] == "SB" and "竞品" in str(row["campaign_name"])
                           and spend >= RULES["min_spend_for_anomaly"]
                           and pd.notna(acos) and acos >= RULES["acos_abs_high"])
        if budget_cap:
            signals.append("预算触顶且ACOS达标")
        if competitor_high:
            signals.append("SB竞品词ACOS高危")

        # 归因主类型判定
        primary, severity, cause, confidence = None, None, None, "中"
        ev = events[(events["date"] == ds) & (events["campaign_id"] == cid)]
        ev_desc = "；".join((ev["event_type"].astype(str) + ":" + ev["event_desc"].astype(str)).tolist()) if len(ev) else "无同期运营事件记录"
        has_stock_event = any(k in ev_desc for k in ("库存", "断货"))

        if sales == 0 and spend >= RULES["min_spend_for_anomaly"]:
            primary, severity = "E3_零订单异常", "高危"
            cause = "库存/落地转化异常（优先核对断货与价格）" if has_stock_event else "有花费无销售，需人工核查商品侧"
            confidence = "高" if has_stock_event else "中"
        elif acos_high and base is not None and pd.notna(base["cpc"]) and base["cpc"] > 0 and row["cpc"] >= base["cpc"] * RULES["cpc_baseline_rise_ratio"]:
            primary, severity = "E1_ACOS突增", "高危"
            cause = "点击成本抬升（竞价/广告位溢价）"
            confidence = "高" if "竞价" in ev_desc else "中"
        elif acos_high and cvr_drop:
            primary, severity = "E1_ACOS突增", "高危"
            cause = "转化率下滑叠加成本压力（商品侧/流量质量）"
            confidence = "高" if ("素材" in ev_desc or "库存" in ev_desc) else "中"
        elif acos_high:
            primary, severity = "E1_ACOS突增", "高危"
            cause = "多因素叠加，需人工复核" if not competitor_high else "竞品词竞争加剧、转化不足"
            confidence = "中"
        elif ctr_drop:
            primary, severity = "E2_CTR骤降", "高危"
            cause = "曝光效率下滑（素材/主图/排名/定向偏差）"
            confidence = "高" if "素材" in ev_desc else "中"
        elif cvr_drop:
            primary, severity = "E3_CVR骤降", "高危"
            cause = "落地转化异常（断货/价格/评价/详情页）"
            confidence = "高" if "库存" in ev_desc else "中"
        elif competitor_high:
            primary, severity = "E7_竞品词恶化", "中危"
            cause = "竞品词投放成本高于目标且转化不足"
        elif budget_cap:
            primary, severity = "E6_预算触顶机会", "提示"
            cause = "优质流量受预算上限约束（正向信号）"
            confidence = "高"

        # 下钻花费最高的广告位
        pl = detail_daily[(detail_daily["date"] == ds) & (detail_daily["campaign_id"] == cid)]
        top_pl = ""
        if len(pl):
            pg = agg(pl, ["placement"]).sort_values("spend", ascending=False).iloc[0]
            share_pct = (pg["spend"] / spend * 100) if spend > 0 else 0.0
            top_pl = f"{pg['placement']}（花费占比 {share_pct:.1f}%，CPC {ratio_str(pg['cpc'], False)}）"

        if primary:
            evidence = {
                "当日": {"花费": round(spend, 2), "销售额": round(sales, 2), "ACOS": ratio_str(acos),
                         "ROAS": ratio_str(row["roas"], False), "CTR": ratio_str(row["ctr"]),
                         "CVR": ratio_str(row["cvr"]), "CPC": ratio_str(row["cpc"], False),
                         "预算使用率": ratio_str(row["budget_usage"])},
                "7日基线": None if base is None else {
                    "ACOS": ratio_str(base["acos"]), "CTR": ratio_str(base["ctr"]),
                    "CVR": ratio_str(base["cvr"]), "CPC": ratio_str(base["cpc"], False),
                    "AOV": ratio_str(base["aov"], False)},
                "同平台兄弟活动均值": None if peer_agg is None else {
                    "ACOS": ratio_str(peer_agg["acos"]), "CTR": ratio_str(peer_agg["ctr"]),
                    "CVR": ratio_str(peer_agg["cvr"])},
                "主导广告位": top_pl,
                "同期运营事件": ev_desc,
                "命中信号": signals,
            }
            if primary == "E6_预算触顶机会":
                action = "建议小幅上调日预算（+10%~20%），观察 ACOS 是否仍达标；需人工确认"
            elif "点击成本" in cause:
                action = "建议核查竞价与广告位溢价，适度下调溢价/竞价；需人工确认"
            elif "素材" in cause:
                action = "建议核查主图/素材与广告位排名，必要时恢复旧素材；需人工确认"
            elif "库存" in cause or "商品侧" in cause:
                action = "优先核查库存与价格，商品侧恢复后再评估广告调整；需人工确认"
            else:
                action = "建议下钻搜索词与广告位，定位拖累项后再决策；需人工确认"
            anomalies.append({
                "日期": ds, "异常编号": primary, "严重度": severity,
                "平台": row["platform"], "活动编号": cid, "活动名称": row["campaign_name"],
                "命中信号": " | ".join(signals), "归因结论": cause,
                "证据": json.dumps(evidence, ensure_ascii=False),
                "建议动作": action, "置信度": confidence, "数据声明": LABEL,
            })

    anomalies_df = pd.DataFrame(anomalies)
    anomalies_df.to_csv(PROC / "anomalies.csv", index=False, encoding="utf-8-sig")

    # ---------- 否定词建议 ----------
    wl = set(RULES["brand_whitelist"])
    suggestions = []
    neg_n1, neg_n2 = [], []
    for _, r in search_term.iterrows():
        term = str(r["search_term"]).lower()
        if term in wl or term == "all":
            continue
        hit_n1 = (r["spend"] >= RULES["negative_spend_min"] and
                  r["clicks"] >= RULES["negative_clicks_min"] and
                  r["orders"] <= RULES["negative_max_orders"])
        hit_n2 = (not hit_n1 and r["active_days"] >= 3 and
                  r["spend"] >= RULES["negative_multi_day_spend_min"] and r["orders"] == 0)
        if hit_n1:
            neg_n1.append(r)
            action = "建议精准否定（exact）" + ("；同时加入词组否定（phrase）候选" if r["match_type"] == "广泛" else "")
            suggestions.append({
                "建议编号": f"NEG-{len(suggestions)+1:03d}", "类别": "否定词", "规则": "N1",
                "活动编号": r["campaign_id"], "活动名称": r["campaign_name"], "对象": term,
                "匹配方式": r["match_type"], "依据": f"累计花费 {r['spend']:.2f} USD，点击 {int(r['clicks'])}，订单 0，ACOS 无有效值",
                "建议动作": action, "状态": "待人工确认", "数据声明": LABEL,
            })
        elif hit_n2:
            neg_n2.append(r)
            suggestions.append({
                "建议编号": f"NEG-{len(suggestions)+1:03d}", "类别": "否定词", "规则": "N2",
                "活动编号": r["campaign_id"], "活动名称": r["campaign_name"], "对象": term,
                "匹配方式": r["match_type"], "依据": f"连续 {int(r['active_days'])} 天零转化，累计花费 {r['spend']:.2f} USD，单日未达否定阈值",
                "建议动作": "加入观察清单，连续复核后再决定是否否定", "状态": "待人工确认", "数据声明": LABEL,
            })

    # ---------- 增量机会 ----------
    q25 = float(search_term["impressions"].quantile(RULES["opportunity_impression_quantile"]))
    opp_terms = search_term[(search_term["orders"] >= RULES["opportunity_min_orders"]) &
                            (search_term["cvr"] >= RULES["opportunity_cvr_min"]) &
                            (search_term["ctr"] >= RULES["opportunity_ctr_min"]) &
                            (search_term["acos"] <= RULES["target_acos"]) &
                            (search_term["impressions"] <= q25)]
    for _, r in opp_terms.iterrows():
        suggestions.append({
            "建议编号": f"OPP-{len(suggestions)+1:03d}", "类别": "增量机会", "规则": "O1",
            "活动编号": r["campaign_id"], "活动名称": r["campaign_name"], "对象": str(r["search_term"]),
            "匹配方式": r["match_type"],
            "依据": f"曝光 {int(r['impressions'])}（≤25分位 {q25:.0f}），订单 {int(r['orders'])}，CVR {ratio_str(r['cvr'])}，ACOS {ratio_str(r['acos'])}",
            "建议动作": "建议提高竞价或单独建精准广告组放量；需人工确认", "状态": "待人工确认", "数据声明": LABEL,
        })

    # O2 预算机会（按活动去重取最近一天）
    cap = campaign_daily[(campaign_daily["budget_usage"] >= RULES["budget_usage_high"]) &
                         (campaign_daily["acos"] <= RULES["target_acos"])].sort_values("date")
    seen = set()
    for _, r in cap.iterrows():
        if r["campaign_id"] in seen:
            continue
        seen.add(r["campaign_id"])
        suggestions.append({
            "建议编号": f"OPP-{len(suggestions)+1:03d}", "类别": "预算调整", "规则": "O2",
            "活动编号": r["campaign_id"], "活动名称": r["campaign_name"], "对象": "日预算",
            "匹配方式": "-",
            "依据": f"{r['date']} 预算使用率 {ratio_str(r['budget_usage'])}，ACOS {ratio_str(r['acos'])} ≤ 目标 30%",
            "建议动作": f"建议上调日预算 {int(RULES['opportunity_budget_raise_low']*100)}%~{int(RULES['opportunity_budget_raise_high']*100)}%；需人工确认",
            "状态": "待人工确认", "数据声明": LABEL,
        })

    # O3 广告位溢价机会
    tot_spend = placement_summary["spend"].sum()
    for _, r in placement_summary.iterrows():
        share = r["spend"] / tot_spend if tot_spend else 0
        if (pd.notna(r["roas"]) and
                r["roas"] >= RULES["opportunity_placement_roas_min"] and
                RULES["opportunity_placement_share_min"] <= share < 0.20):
            suggestions.append({
                "建议编号": f"OPP-{len(suggestions)+1:03d}", "类别": "广告位溢价", "规则": "O3",
                "活动编号": r["campaign_id"], "活动名称": r["campaign_name"], "对象": r["placement"],
                "匹配方式": "-",
                "依据": f"ROAS {r['roas']:.2f} ≥ 门槛 {RULES['opportunity_placement_roas_min']:.2f}，全量花费占比 {share*100:.1f}%",
                "建议动作": "建议适度提高该广告位溢价并观察 ACOS；需人工确认",
                "状态": "待人工确认", "数据声明": LABEL,
            })

    sug_df = pd.DataFrame(suggestions)
    sug_df.to_csv(PROC / "suggestions.csv", index=False, encoding="utf-8-sig")

    summary = {
        "数据声明": LABEL,
        "日期范围": [str(daily_total["date"].min()), str(daily_total["date"].max())],
        "清洗后行数": int(len(df)),
        "清洗日志": json.loads((PROC / "clean_log.json").read_text(encoding="utf-8"))["规则"],
        "总览": {
            "花费": round(float(daily_total["spend"].sum()), 2),
            "销售额": round(float(daily_total["sales"].sum()), 2),
            "曝光": int(daily_total["impressions"].sum()),
            "点击": int(daily_total["clicks"].sum()),
            "订单": int(daily_total["orders"].sum()),
            "ACOS": round(float(daily_total["spend"].sum() / daily_total["sales"].sum()), 4),
            "ROAS": round(float(daily_total["sales"].sum() / daily_total["spend"].sum()), 4),
            "CTR": round(float(daily_total["clicks"].sum() / daily_total["impressions"].sum()), 4),
            "CVR": round(float(daily_total["orders"].sum() / daily_total["clicks"].sum()), 4),
        },
        "每日": to_records(daily_total),
        "活动每日": to_records(campaign_daily),
        "平台汇总": to_records(agg(camp_rows, ["platform"])),
        "异常": to_records(anomalies_df),
        "建议": to_records(sug_df),
        "计数": {
            "异常数": int(len(anomalies_df)),
            "高危异常数": int((anomalies_df["严重度"] == "高危").sum()) if len(anomalies_df) else 0,
            "否定词N1": len(neg_n1), "否定词N2": len(neg_n2),
            "增量机会O1": int(len(opp_terms)), "预算机会O2": int(len(seen)),
            "建议总数": int(len(sug_df)),
        },
        "规则": RULES,
    }
    (PROC / "analysis.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("[分析]", json.dumps(summary["总览"], ensure_ascii=False))
    print("[计数]", json.dumps(summary["计数"], ensure_ascii=False))
    print("[异常清单]")
    if len(anomalies_df):
        print(anomalies_df[["日期", "异常编号", "严重度", "活动编号", "归因结论"]].to_string(index=False))
    print("[建议清单]")
    if len(sug_df):
        print(sug_df[["建议编号", "类别", "规则", "活动编号", "对象", "建议动作"]].to_string(index=False))


if __name__ == "__main__":
    main()
