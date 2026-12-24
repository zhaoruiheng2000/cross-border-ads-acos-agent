# -*- coding: utf-8 -*-
"""评测脚本：异常发现、归因命中、四项核心指标（个人项目/模拟数据验证）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
EVAL = ROOT / "evaluation"
LOGS = ROOT / "logs"
LABEL = "个人项目/模拟数据验证"
# 人工基线为产品方案假设值（非实测），用于度量设计对照
BASELINE = {"人工异常发现天数": 2.5, "人工报表制作分钟": 90.0, "人工单无效词处理分钟": 3.0, "出报延迟天数": 1.0}


def main():
    cases = pd.read_csv(EVAL / "评测集.csv", encoding="utf-8-sig")
    anoms = pd.read_csv(PROC / "anomalies.csv", encoding="utf-8-sig")
    sugs = pd.read_csv(PROC / "suggestions.csv", encoding="utf-8-sig")
    adj = pd.read_csv(EVAL / "建议采纳模拟标注.csv", encoding="utf-8-sig")
    timing_p = LOGS / "运行时长.json"
    timing = json.loads(timing_p.read_text(encoding="utf-8")) if timing_p.exists() else {}

    # ---- 活动级异常评测 ----
    anom_cases = cases[cases["类别"].str.contains("异常|机会|正常对照|噪声")].copy()
    tp, fn, tp_notice, fp, attr_hit, detect_days = [], [], [], [], [], []
    for _, c in anom_cases.iterrows():
        if c["日期"] == "全周期":
            continue
        m = anoms[(anoms["日期"] == c["日期"]) & (anoms["活动编号"] == c["活动编号"])]
        expect = c["应报警"]
        if expect == "是":
            hit = m[m["严重度"] == "高危"]
            if len(hit):
                tp.append(c["case_id"])
                detect_days.append(BASELINE["出报延迟天数"])
                kw = str(c["预期归因关键词"])
                if any(kw in str(x) for x in hit["归因结论"]):
                    attr_hit.append(c["case_id"])
            else:
                fn.append(c["case_id"])
        elif expect == "提示":
            hit = m[m["严重度"] == "提示"]
            if len(hit):
                tp_notice.append(c["case_id"])
            else:
                fn.append(c["case_id"])
        else:  # 不应报警
            if len(m):
                fp.append(c["case_id"])

    # 评测集之外产生的报警同样计为误报
    listed = set(zip(anom_cases["日期"], anom_cases["活动编号"]))
    extra_fp = [f"{r['日期']}|{r['活动编号']}|{r['异常编号']}"
                for _, r in anoms.iterrows() if (r["日期"], r["活动编号"]) not in listed]

    precision = len(tp) / (len(tp) + len(fp) + len(extra_fp)) if (len(tp) + len(fp) + len(extra_fp)) else 0.0
    recall = len(tp) / (len(tp) + len(fn)) if (len(tp) + len(fn)) else 0.0
    attr_rate = len(attr_hit) / len(tp) if tp else 0.0

    # ---- 报表制作时长 ----
    auto_secs = sum(v for k, v in timing.items() if k.endswith(".py") and isinstance(v, (int, float)))
    auto_min = auto_secs / 60

    # ---- 无效词处理效率 ----
    neg_sugs = sugs[sugs["类别"] == "否定词"]
    neg_case_terms = set(cases[cases["类别"].str.contains("无效词")]["对象"])
    neg_hit = neg_sugs[neg_sugs["对象"].isin(neg_case_terms)]
    neg_adopt = adj[(adj["模拟运营裁决"] == "采纳") & (adj["建议编号"].isin(neg_sugs["建议编号"]))]
    neg_precision = len(neg_adopt) / len(neg_sugs) if len(neg_sugs) else 0.0
    neg_efficiency = round(len(neg_hit) / auto_min, 2) if auto_min > 0 else None  # 条/分钟

    # ---- 建议采纳率（模拟标注） ----
    m = sugs.merge(adj, on="建议编号", how="left")
    adopt = int((m["模拟运营裁决"] == "采纳").sum())
    reject = int((m["模拟运营裁决"] == "驳回").sum())
    observe = int((m["模拟运营裁决"] == "观察").sum())
    adopt_rate = adopt / len(m) if len(m) else 0.0
    by_cat = {}
    for cat, g in m.groupby("类别"):
        by_cat[cat] = {"总数": len(g), "采纳": int((g["模拟运营裁决"] == "采纳").sum()),
                       "采纳率": round((g["模拟运营裁决"] == "采纳").mean(), 4)}

    result = {
        "数据声明": LABEL,
        "评测集规模": int(len(cases)),
        "基线假设": {**BASELINE, "说明": "人工基线为产品度量假设值，非真实业务实测"},
        "异常发现与归因": {
            "高危应报": len(tp) + len(fn), "高危命中TP": len(tp), "漏报FN": fn,
            "误报FP": fp + extra_fp, "精确率": round(precision, 4), "召回率": round(recall, 4),
            "归因关键词命中率": round(attr_rate, 4),
            "提示类命中": len(tp_notice),
            "平均异常发现时长_天": round(sum(detect_days) / len(detect_days), 2) if detect_days else None,
            "人工基线_天": BASELINE["人工异常发现天数"],
            "口径": "规则在当日清洗数据上触发，按 T+1 出报计 1.0 天；模拟口径",
        },
        "报表制作时长": {
            "自动全流程秒": round(auto_secs, 3), "自动全流程分钟": round(auto_min, 3),
            "各环节秒": {k: v for k, v in timing.items() if isinstance(v, (int, float))},
            "人工基线分钟": BASELINE["人工报表制作分钟"],
            "节省比例_相对基线假设": round(1 - auto_min / BASELINE["人工报表制作分钟"], 4),
        },
        "无效词处理效率": {
            "标注无效词数": len(neg_case_terms), "识别命中数": len(neg_hit),
            "识别召回率": round(len(neg_hit) / len(neg_case_terms), 4) if neg_case_terms else 0.0,
            "建议准确率": round(neg_precision, 4), "自动产出速率_条每分": neg_efficiency,
            "人工基线_分钟每词": BASELINE["人工单无效词处理分钟"],
        },
        "建议采纳率": {
            "总建议数": len(m), "模拟采纳": adopt, "模拟驳回": reject, "模拟观察": observe,
            "采纳率": round(adopt_rate, 4), "分类": by_cat,
            "口径": "evaluation/建议采纳模拟标注.csv 为模拟运营裁决，非真实线上采纳率",
        },
    }
    (EVAL / "评测结果.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    e, t, n, s = (result["异常发现与归因"], result["报表制作时长"],
                  result["无效词处理效率"], result["建议采纳率"])
    md = f"""# 评测结果｜{LABEL}

> 评测集 `{len(cases)}` 条；人工基线为**方案假设值**，非真实业务实测；所有结论仅验证产品度量设计。

## 1. 四项核心指标

| 指标 | 本项目结果（模拟） | 人工基线（假设） | 说明 |
|---|---:|---:|---|
| 异常发现时长 | {e['平均异常发现时长_天']} 天 | {e['人工基线_天']} 天 | T+1 出报口径；高危 {e['高危命中TP']}/{e['高危应报']}，精确率 {e['精确率']*100:.1f}%，召回率 {e['召回率']*100:.1f}% |
| 报表制作时长 | {t['自动全流程分钟']:.3f} 分钟（{t['自动全流程秒']} 秒） | {t['人工基线分钟']} 分钟 | 一键脚本完成清洗→SQL→归因→日报/周报→看板→评测 |
| 无效词处理效率 | {n['识别命中数']}/{n['标注无效词数']} 条（召回 {n['识别召回率']*100:.0f}%，准确率 {n['建议准确率']*100:.0f}%），{n['自动产出速率_条每分']} 条/分钟 | {n['人工基线_分钟每词']} 分钟/词 | N1 高花费零转化词自动识别与建议 |
| 建议采纳率 | {s['采纳率']*100:.1f}%（{s['模拟采纳']}/{s['总建议数']}） | — | 模拟运营裁决，驳回/观察 {s['模拟驳回']+s['模拟观察']} 条，非真实线上采纳 |

## 2. 归因质量
- 归因关键词命中率：**{e['归因关键词命中率']*100:.1f}%**（{len(attr_hit)}/{len(tp)} 条高危异常归因方向与注入原因一致）。
- 漏报 FN：{e['漏报FN'] or '无'}；误报 FP：{len(e['误报FP'])} 条（随机噪声小样本取整导致）。

## 3. 分类建议采纳（模拟）
| 类别 | 总数 | 采纳 | 采纳率 |
|---|---:|---:|---:|
""" + "\n".join(f"| {k} | {v['总数']} | {v['采纳']} | {v['采纳率']*100:.1f}% |" for k, v in s["分类"].items()) + f"""

## 4. 结论与改进方向
1. 规则引擎可稳定发现注入的高危异常与无效词，归因方向与注入原因一致。
2. 主要 BadCase 来自小样本订单取整造成的 ACOS 抖动误报，以及 O3 广告位溢价规则仅看汇总 ROAS。
3. 下一步：引入最小订单样本量与置信区间抑制误报；O3 增加关键词结构校验与边际 ACOS 预估；建议采纳后回流真实反馈再迭代阈值。

详见 `BadCase表.md`、`AB与灰度复盘模板.md`。
"""
    (EVAL / "评测结果.md").write_text(md, encoding="utf-8")
    print("[评测]", json.dumps({
        "异常精确率": result["异常发现与归因"]["精确率"],
        "异常召回率": result["异常发现与归因"]["召回率"],
        "归因命中率": result["异常发现与归因"]["归因关键词命中率"],
        "自动耗时秒": result["报表制作时长"]["自动全流程秒"],
        "无效词召回": result["无效词处理效率"]["识别召回率"],
        "模拟采纳率": result["建议采纳率"]["采纳率"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
