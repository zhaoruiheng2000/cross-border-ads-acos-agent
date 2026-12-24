# -*- coding: utf-8 -*-
"""日报/周报/异常归因 Agent：默认离线中文模板，可选 OpenAI 兼容 LLM 润色。

约束：所有数值仅来自 analysis.json；禁止编造真实 ACOS 下降结论；全中文。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
DEMO = ROOT / "demo"
DEMO.mkdir(parents=True, exist_ok=True)
LABEL = "个人项目/模拟数据验证"


def pct(v):
    return "—" if v is None else f"{v * 100:.2f}%"


def num(v, digits=2):
    return "—" if v is None else f"{v:.{digits}f}"


def call_llm(system: str, user: str, rules: dict) -> str | None:
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key:
        return None
    base = os.getenv("LLM_BASE_URL", rules.get("llm_base_url", "")).rstrip("/")
    model = os.getenv("LLM_MODEL", rules.get("llm_model", "gpt-4o-mini"))
    if not base:
        return None
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.2,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"].strip()
    except Exception as e:  # 离线兜底，不中断
        print(f"[LLM] 调用失败，回退离线模板：{e}")
        return None


SYSTEM_PROMPT = (
    "你是跨境广告数据分析助手。只允许使用用户提供的结构化数值，禁止编造任何数据、"
    "禁止宣称真实 ACOS 下降或收益提升；全程中文；所有结论标注「个人项目/模拟数据验证」；"
    "所有操作建议均须提示「需人工确认」。"
)


def weekly_block(daily, start, end):
    rows = [r for r in daily if start <= r["date"] <= end]
    spend = sum(r["spend"] for r in rows)
    sales = sum(r["sales"] for r in rows)
    clicks = sum(r["clicks"] for r in rows)
    imp = sum(r["impressions"] for r in rows)
    orders = sum(r["orders"] for r in rows)
    return {
        "天数": len(rows), "花费": spend, "销售额": sales,
        "ACOS": spend / sales if sales else None,
        "ROAS": sales / spend if spend else None,
        "CTR": clicks / imp if imp else None,
        "CVR": orders / clicks if clicks else None,
        "订单": orders,
    }


def main():
    a = json.loads((PROC / "analysis.json").read_text(encoding="utf-8"))
    daily = a["每日"]
    camp_daily = a["活动每日"]
    anomalies = a["异常"]
    sugs = a["建议"]
    platform = a["平台汇总"]
    last_day = daily[-1]["date"]
    day_row = daily[-1]
    day_anoms = [x for x in anomalies if x["日期"] == last_day]
    high_anoms = [x for x in anomalies if x["严重度"] == "高危"]

    # ---------- 日报 ----------
    lines = [
        f"# 跨境广告日报｜{last_day}",
        "",
        f"> **{LABEL}** · 数据来源：模拟 Amazon SP/SD/SB 与 TikTok 报表（非真实店铺数据）",
        "",
        "## 1. 当日核心指标（全平台汇总）",
        "",
        "| 指标 | 当日值 | 口径 |",
        "|---|---:|---|",
        f"| 花费（USD，模拟） | {num(day_row['spend'])} | 清洗后汇总 |",
        f"| 销售额（USD，模拟） | {num(day_row['sales'])} | 清洗后汇总 |",
        f"| ACOS | {pct(day_row['acos'])} | 花费 ÷ 销售额 |",
        f"| ROAS | {num(day_row['roas'])} | 销售额 ÷ 花费 |",
        f"| CTR | {pct(day_row['ctr'])} | 点击 ÷ 曝光 |",
        f"| CVR | {pct(day_row['cvr'])} | 订单 ÷ 点击 |",
        f"| 订单 | {day_row['orders']} | 清洗后汇总 |",
        f"| 目标 ACOS 参考线 | {pct(a['规则']['target_acos'])} | 规则配置 |",
        "",
        "## 2. 当日异常与归因",
        "",
    ]
    if day_anoms:
        for x in day_anoms:
            ev = json.loads(x["证据"])
            lines += [
                f"### {x['活动编号']} {x['活动名称']}｜{x['异常编号']}（{x['严重度']}）",
                f"- 命中信号：{x['命中信号']}",
                f"- 归因结论：{x['归因结论']}（置信度：{x['置信度']}）",
                f"- 当日 vs 7日基线 ACOS：{ev['当日']['ACOS']} vs {(ev['7日基线'] or {}).get('ACOS', '—')}",
                f"- 同期运营事件：{ev['同期运营事件']}",
                f"- 建议动作：{x['建议动作']}",
                "",
            ]
    else:
        lines += ["当日未触发阈值异常。", ""]

    lines += ["## 3. 待人工确认建议（当日相关 + 全周期未处理项摘要）", "",
              "| 建议编号 | 类别 | 活动 | 对象 | 依据 | 建议动作 | 状态 |",
              "|---|---|---|---|---|---|---|"]
    for s in sugs[:12]:
        lines.append(f"| {s['建议编号']} | {s['类别']} | {s['活动编号']} | {s['对象']} | {s['依据']} | {s['建议动作']} | {s['状态']} |")
    lines += ["", "> 所有建议均须人工确认后由运营在广告后台执行；本项目不执行任何写操作。", ""]
    daily_md = "\n".join(lines)

    # ---------- 周报 ----------
    w1 = weekly_block(daily, "2026-12-01", "2026-12-07")
    w2 = weekly_block(daily, "2026-12-08", "2026-12-14")
    w_lines = [
        "# 跨境广告周报｜2026-12-08 ~ 2026-12-14",
        "",
        f"> **{LABEL}** · 全部数值来自模拟报表清洗结果；周对比为回合比对，不代表真实业务收益。",
        "",
        "## 1. 两周核心指标对比",
        "",
        "| 指标 | 第1周(12-01~12-07) | 第2周(12-08~12-14) | 变化 |",
        "|---|---:|---:|---:|",
    ]
    for label, key, fmt in [("花费(USD模拟)", "花费", "n"), ("销售额(USD模拟)", "销售额", "n"),
                            ("ACOS", "ACOS", "p"), ("ROAS", "ROAS", "n"),
                            ("CTR", "CTR", "p"), ("CVR", "CVR", "p"), ("订单", "订单", "d")]:
        v1, v2 = w1[key], w2[key]
        delta = "—" if (v1 is None or v2 is None or v1 == 0) else f"{(v2 - v1) / v1 * 100:+.1f}%"
        f = (lambda v: num(v)) if fmt == "n" else ((lambda v: pct(v)) if fmt == "p" else (lambda v: str(int(v))))
        w_lines.append(f"| {label} | {f(v1)} | {f(v2)} | {delta} |")
    w_lines += ["", "## 2. 平台结构（全周期清洗后汇总）", "",
                "| 平台 | 花费(USD模拟) | 销售额(USD模拟) | ACOS | ROAS | CTR | CVR |",
                "|---|---:|---:|---:|---:|---:|---:|"]
    for p in platform:
        w_lines.append(f"| {p['platform']} | {num(p['spend'])} | {num(p['sales'])} | {pct(p['acos'])} | {num(p['roas'])} | {pct(p['ctr'])} | {pct(p['cvr'])} |")
    w_lines += ["", "## 3. 本周高危异常复盘", ""]
    for x in high_anoms:
        w_lines.append(f"- **{x['日期']} {x['活动编号']} {x['异常编号']}**：{x['归因结论']}；建议：{x['建议动作']}")
    w_lines += ["", "## 4. 建议汇总与下周观察", "",
                f"- 本周建议总计 {len(sugs)} 条（否定词 {sum(1 for s in sugs if s['类别']=='否定词')} 条，增量与预算类 {sum(1 for s in sugs if s['类别']!='否定词')} 条），全部为「待人工确认」。",
                "- 观察项：高花费零转化词否定后曝光与花费结构变化；预算触顶活动小幅上调后的 ACOS 波动；断货活动恢复投放后的 CVR 回补。",
                "- 注：以上为模拟数据下的产品流程验证，不得作为真实 ACOS 优化效果证明。", ""]
    weekly_md = "\n".join(w_lines)

    # ---------- 异常归因助手 ----------
    attr_lines = [f"# 异常归因助手输出｜{LABEL}", "",
                  "输入：清洗后活动日指标 + 7日基线 + 同平台兄弟活动均值 + 广告位下钻 + 模拟运营事件表。",
                  "输出：结构化归因卡（对象 / 命中信号 / 证据 / 归因 / 建议 / 置信度）。", ""]
    for x in high_anoms:
        ev = json.loads(x["证据"])
        b = ev["7日基线"] or {}
        attr_lines += [
            f"## {x['日期']}｜{x['活动编号']} {x['活动名称']} → {x['异常编号']}",
            f"- 严重度 / 置信度：{x['严重度']} / {x['置信度']}",
            f"- 命中信号：{x['命中信号']}",
            f"- 当日：花费 {ev['当日']['花费']}，销售额 {ev['当日']['销售额']}，ACOS {ev['当日']['ACOS']}，CTR {ev['当日']['CTR']}，CVR {ev['当日']['CVR']}，CPC {ev['当日']['CPC']}",
            f"- 7日基线：ACOS {b.get('ACOS','—')}，CTR {b.get('CTR','—')}，CVR {b.get('CVR','—')}，CPC {b.get('CPC','—')}",
            f"- 主导广告位：{ev['主导广告位']}",
            f"- 同期运营事件：{ev['同期运营事件']}",
            f"- **归因结论**：{x['归因结论']}",
            f"- **建议动作（待人工确认）**：{x['建议动作']}",
            "",
        ]
    attr_md = "\n".join(attr_lines)

    # 可选 LLM 润色（不改动结构化数值表）
    if os.getenv("LLM_API_KEY", "").strip():
        llm_txt = call_llm(SYSTEM_PROMPT, "请将以下日报数值摘要改写为运营口吻中文简报，不得新增任何数字：" + daily_md[:2500], a["规则"])
        if llm_txt:
            daily_md += "\n## 附：LLM 润色简报\n\n" + llm_txt + "\n"

    (DEMO / "日报_示例.md").write_text(daily_md, encoding="utf-8")
    (DEMO / "周报_示例.md").write_text(weekly_md, encoding="utf-8")
    (DEMO / "异常归因_示例.md").write_text(attr_md, encoding="utf-8")
    pd.DataFrame(sugs).to_csv(DEMO / "建议待确认清单.csv", index=False, encoding="utf-8-sig")
    print(f"[报告] 日报/周报/归因已生成，日报日期 {last_day}，高危异常 {len(high_anoms)} 条，建议 {len(sugs)} 条")


if __name__ == "__main__":
    main()
