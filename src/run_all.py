# -*- coding: utf-8 -*-
"""一键运行全流程：模拟数据 → 清洗 → SQL → 分析 → 报告 → 看板 → 评测 → 日志。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
LOGS = ROOT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
STEPS = ["generate_mock_data.py", "clean_reports.py", "run_sql.py", "analyze.py",
         "report_agent.py", "build_dashboard.py", "evaluate.py"]


def check_consistency():
    checks = []
    pairs = [
        ("每日汇总", "sql_q1_daily_total.csv", "daily_metrics.csv", ["date"]),
        ("活动每日", "sql_q2_campaign_daily.csv", "campaign_daily.csv", ["date", "campaign_id"]),
    ]
    for name, sql_f, py_f, keys in pairs:
        a = pd.read_csv(PROC / sql_f, encoding="utf-8-sig")
        b = pd.read_csv(PROC / py_f, encoding="utf-8-sig")
        for k in keys:
            a[k] = a[k].astype(str)
            b[k] = b[k].astype(str)
        m = a.merge(b, on=keys, suffixes=("_sql", "_py"))
        row = {"校验项": name, "SQL行数": len(a), "Python行数": len(b), "匹配行数": len(m)}
        for col in ["impressions", "clicks", "spend", "orders", "sales"]:
            row[col + "_差异"] = round(float((m[col + "_sql"] - m[col + "_py"]).abs().max()), 4)
        row["PASS"] = len(a) == len(b) == len(m) and all(row[c + "_差异"] < 0.02 for c in ["impressions", "clicks", "spend", "orders", "sales"])
        checks.append(row)
    (LOGS / "一致性校验.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[校验] SQL 与 Python 聚合一致性：", json.dumps(checks, ensure_ascii=False))
    return all(c["PASS"] for c in checks)


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOGS / f"run_{ts}.log"
    buf = []
    timings = {}
    t_all = time.perf_counter()
    for step in STEPS:
        p = ROOT / "src" / step
        if not p.exists():
            continue
        print(f"\n===== 执行 {step} =====")
        t0 = time.perf_counter()
        r = subprocess.run([sys.executable, "-X", "utf8", str(p)], capture_output=True, text=True, encoding="utf-8")
        timings[step] = round(time.perf_counter() - t0, 3)
        out = (r.stdout or "") + (r.stderr or "")
        print(out.strip())
        buf.append(f"===== {step} (exit={r.returncode}, {timings[step]}s) =====\n{out}")
        if r.returncode != 0:
            log_path.write_text("\n".join(buf), encoding="utf-8")
            print(f"[失败] {step}，日志：{log_path}")
            sys.exit(r.returncode)
    timings["全流程总耗时秒"] = round(time.perf_counter() - t_all, 3)
    timings["数据声明"] = "个人项目/模拟数据验证"
    (LOGS / "运行时长.json").write_text(json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = check_consistency()
    buf.append(f"[一致性校验] PASS={ok}")
    log_path.write_text("\n".join(buf), encoding="utf-8")
    print(f"\n[完成] 全流程执行完毕，耗时 {timings['全流程总耗时秒']}s，日志：{log_path}")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
