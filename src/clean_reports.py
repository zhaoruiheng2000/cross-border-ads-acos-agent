# -*- coding: utf-8 -*-
"""按阶段2规则 C1-C8 清洗模拟 SP/SD/SB/TikTok 报表，并写入 SQLite。"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)
RULES = json.loads((ROOT / "src" / "rules.json").read_text(encoding="utf-8"))

NUM_COLS = ["impressions", "clicks", "spend", "orders", "sales", "budget"]
INT_COLS = ["impressions", "clicks", "orders"]
TEXT_COLS = ["platform", "campaign_type", "campaign_id", "campaign_name",
             "ad_group_id", "ad_group_name", "keyword", "search_term",
             "match_type", "placement", "targeting"]
KEY_COLS = ["date", "platform", "campaign_id", "ad_group_id",
            "search_term", "keyword", "match_type", "placement", "targeting"]
LOG = {"规则": {}, "说明": "个人项目/模拟数据验证"}


def norm_text(s):
    if pd.isna(s):
        return ""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def norm_number(v):
    if pd.isna(v):
        return None
    s = str(v).strip()
    if s == "" or s.upper() in ("N/A", "NA", "NULL", "-"):
        return None
    s = re.sub(r"[$,¥￥\s,]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def clean() -> pd.DataFrame:
    files = sorted(RAW.glob("*_raw.csv"))
    frames = []
    for f in files:
        df = pd.read_csv(f, dtype=str, encoding="utf-8-sig")
        df["来源文件"] = f.name
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    LOG["规则"]["C0_读取行数"] = len(raw)
    LOG["规则"]["C0_文件数"] = len(files)

    # C1 日期归一
    d1 = pd.to_datetime(raw["date"].astype(str).str.strip().str.replace("/", "-", regex=False),
                        format="%Y-%m-%d", errors="coerce")
    bad_date = int(d1.isna().sum())
    raw = raw[d1.notna()].copy()
    raw["date"] = d1[d1.notna()].dt.strftime("%Y-%m-%d")
    LOG["规则"]["C1_非法日期剔除"] = bad_date

    # C2 汇总行剔除
    cn = raw["campaign_name"].map(norm_text)
    cid = raw["campaign_id"].map(norm_text)
    summary = cn.eq("") | cn.str.contains("total|合计|总计", regex=True) | cid.eq("total")
    LOG["规则"]["C2_汇总行剔除"] = int(summary.sum())
    raw = raw[~summary].copy()

    # C7 文本规范
    for col in TEXT_COLS:
        raw[col] = raw[col].map(norm_text)
    LOG["规则"]["C7_文本归一"] = "首尾空格/大小写/连续空格统一"

    # C4 数值符号清理
    symbol_fixed = 0
    for col in NUM_COLS:
        original = raw[col].astype(str)
        parsed = original.map(norm_number)
        symbol_fixed += int((original.str.contains(r"[$¥￥,]", regex=True) & parsed.notna()).sum())
        raw[col] = parsed
    LOG["规则"]["C4_货币符号修正单元格"] = symbol_fixed

    # C5 空值与负数：核心指标缺失则剔除整行（避免把缺失误判为零订单异常），负值归零
    core = ["impressions", "clicks", "spend", "orders", "sales"]
    missing_core = raw[core].isna().any(axis=1)
    LOG["规则"]["C5_核心指标缺失剔除行"] = int(missing_core.sum())
    raw = raw[~missing_core].copy()
    null_fixed = int(raw["budget"].isna().sum())
    neg_fixed = 0
    for col in NUM_COLS:
        neg = raw[col].fillna(0) < 0
        neg_fixed += int(neg.sum())
        raw.loc[neg, col] = 0.0
    LOG["规则"]["C5_预算空值保留行数"] = null_fixed
    LOG["规则"]["C5_负值归零单元格"] = neg_fixed

    # C3 完全重复行（按业务主键）
    before = len(raw)
    raw = raw.drop_duplicates(subset=KEY_COLS, keep="first").copy()
    LOG["规则"]["C3_重复行剔除"] = before - len(raw)

    # C6 逻辑一致性
    bad_logic = ((raw["clicks"] > raw["impressions"]) |
                 ((raw["impressions"] == 0) & (raw["clicks"] > 0)) |
                 (raw["orders"] > raw["clicks"]))
    LOG["规则"]["C6_逻辑异常剔除"] = int(bad_logic.sum())
    raw = raw[~bad_logic].copy()

    for col in INT_COLS:
        raw[col] = raw[col].astype(int)
    for col in ["spend", "sales"]:
        raw[col] = raw[col].round(2)
    raw = raw.sort_values(["date", "platform", "campaign_id", "search_term"]).reset_index(drop=True)
    LOG["规则"]["C0_清洗后行数"] = len(raw)
    LOG["规则"]["C7_文本归一"] = "统一小写/去空格/大小写归一，已完成"

    out_csv = PROC / "ads_clean.csv"
    raw.to_csv(out_csv, index=False, encoding="utf-8-sig")
    (PROC / "clean_log.json").write_text(json.dumps(LOG, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[清洗日志]", json.dumps(LOG["规则"], ensure_ascii=False))

    # 写入 SQLite
    db = PROC / "ads_metrics.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    raw.to_sql("ads_clean", con, index=False)
    pd.read_csv(RAW / "budget_plan.csv", encoding="utf-8-sig").to_sql("budget_plan", con, index=False)
    pd.read_csv(RAW / "ops_events.csv", encoding="utf-8-sig").to_sql("ops_events", con, index=False)
    con.commit()
    con.close()
    return raw


if __name__ == "__main__":
    clean()
