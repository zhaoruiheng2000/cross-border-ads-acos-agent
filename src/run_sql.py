# -*- coding: utf-8 -*-
"""执行 SQL 视图与指标查询，导出 CSV 供与 Python 结果交叉校验。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
DB = PROC / "ads_metrics.db"
SQLDIR = ROOT / "src" / "sql"


def main():
    con = sqlite3.connect(DB)
    con.executescript((SQLDIR / "schema.sql").read_text(encoding="utf-8"))
    queries = [q.strip() for q in (SQLDIR / "metrics.sql").read_text(encoding="utf-8").split(";")
               if q.strip() and not q.strip().startswith("--")]
    names = ["sql_q1_daily_total.csv", "sql_q2_campaign_daily.csv",
             "sql_q3_negative_candidates.csv", "sql_q4_opportunity_candidates.csv",
             "sql_q5_weekly_platform.csv"]
    # 按 -- Q 注释顺序提取独立查询
    text = (SQLDIR / "metrics.sql").read_text(encoding="utf-8")
    blocks = []
    cur = []
    for line in text.splitlines():
        if line.strip().startswith("-- Q"):
            if cur:
                blocks.append("\n".join(cur))
            cur = []
        elif line.strip() and not line.strip().startswith("--"):
            cur.append(line)
    if cur:
        blocks.append("\n".join(cur))
    assert len(blocks) == len(names), f"查询数量不匹配: {len(blocks)} vs {len(names)}"
    for name, sql in zip(names, blocks):
        df = pd.read_sql_query(sql, con)
        df.to_csv(PROC / name, index=False, encoding="utf-8-sig")
        print(f"[SQL] {name}: {len(df)} 行")
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
