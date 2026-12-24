# -*- coding: utf-8 -*-
"""生成离线中文 BI 看板与飞书多维表设计文件（个人项目/模拟数据验证）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
BI = ROOT / "bi"
BI.mkdir(parents=True, exist_ok=True)

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>跨境广告数据分析与 ACOS 优化看板｜个人项目/模拟数据验证</title>
<style>
:root{--bg:#f5f7fb;--card:#fff;--ink:#1a2233;--sub:#64748b;--line:#e2e8f0;--blue:#2563eb;--red:#dc2626;--green:#059669;--amber:#d97706;--soft:#eff6ff}
*{box-sizing:border-box}body{margin:0;font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1280px;margin:auto;padding:24px}
header{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;margin-bottom:20px}
h1{font-size:24px;margin:0}h2{font-size:16px;margin:0 0 14px}
.tag{display:inline-block;background:#fef3c7;color:#92400e;border:1px solid #fcd34d;padding:4px 10px;border-radius:6px;font-size:12px;font-weight:600}
.meta{color:var(--sub);font-size:12px;margin-top:6px}
.grid{display:grid;gap:14px}.kpis{grid-template-columns:repeat(6,1fr)}.two{grid-template-columns:1fr 1fr}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;box-shadow:0 1px 3px rgba(15,23,42,.04)}
.kpi .label{font-size:12px;color:var(--sub)}.kpi .val{font-size:22px;font-weight:700;margin-top:6px}.kpi .note{font-size:11px;color:var(--sub);margin-top:4px}
.good{color:var(--green)}.warn{color:var(--red)}
svg{width:100%;height:auto;display:block}
table{width:100%;border-collapse:collapse;font-size:12px}
th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#f8fafc;color:var(--sub);font-weight:600;white-space:nowrap}
tr:hover td{background:#f8fafc}
.pill{display:inline-block;padding:2px 7px;border-radius:4px;font-size:11px;font-weight:600;white-space:nowrap}
.p-high{background:#fee2e2;color:#b91c1c}.p-info{background:#dbeafe;color:#1d4ed8}.p-neg{background:#fef3c7;color:#92400e}.p-opp{background:#d1fae5;color:#047857}
.scroll{max-height:360px;overflow:auto}
footer{color:var(--sub);font-size:12px;margin-top:18px;line-height:1.7}
.legend{font-size:11px;color:var(--sub);margin-top:6px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px}
@media(max-width:900px){.kpis{grid-template-columns:repeat(3,1fr)}.two{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
<header>
 <div><h1>跨境广告数据分析与 ACOS 优化看板</h1>
 <div class="meta">SP 商品推广 / SD 展示推广 / SB 品牌推广 / TikTok 对照 · 统计周期 __RANGE__ · 口径：先汇总后求比率</div></div>
 <div><span class="tag">个人项目/模拟数据验证</span><div class="meta">目标 ACOS 30% · 全部建议需人工确认</div></div>
</header>
<div class="grid kpis" id="kpis"></div>
<div class="grid two" style="margin-top:14px">
 <div class="card"><h2>每日 ACOS 与 ROAS 走势</h2><div id="chart1"></div><div class="legend"><span class="dot" style="background:#dc2626"></span>ACOS（左轴，%）　<span class="dot" style="background:#059669"></span>ROAS（右轴，倍）　虚线=目标 ACOS 30%</div></div>
 <div class="card"><h2>每日 CTR 与 CVR 走势</h2><div id="chart2"></div><div class="legend"><span class="dot" style="background:#2563eb"></span>CTR（%）　<span class="dot" style="background:#d97706"></span>CVR（%）</div></div>
</div>
<div class="grid two" style="margin-top:14px">
 <div class="card"><h2>平台花费与 ACOS 对照</h2><div id="chart3"></div><div class="legend">蓝条=花费（USD 模拟，按最大值归一）　红字=ACOS</div></div>
 <div class="card"><h2>异常与建议概览</h2><div id="summary"></div></div>
</div>
<div class="card" style="margin-top:14px"><h2>异常归因清单（含证据与建议动作）</h2><div class="scroll"><table id="anomTable"></table></div></div>
<div class="card" style="margin-top:14px"><h2>优化建议清单（全部待人工确认）</h2><div class="scroll"><table id="sugTable"></table></div></div>
<footer>
 数据声明：本页面所有数值来自本项目程序生成的模拟广告报表（固定随机种子 20261224），仅用于产品与工程能力验证，<b>不代表真实店铺表现，不编造真实 ACOS 下降数据</b>。<br>
 英文平台字段中文注释见 docs/数据说明.md；异常阈值与归因路径见 docs/方案与规则.md；离线刷新命令：python src/build_dashboard.py。
</footer>
</div>
<script>
const DATA = __DATA__;
const fmtP = v => v==null ? "—" : (v*100).toFixed(2)+"%";
const fmtN = v => v==null ? "—" : Number(v).toFixed(2);
const days = DATA.每日;

function lineChart(el, series, yFmt, opts={}){
  const W=560,H=230,L=46,R=46,T=16,B=32, iw=W-L-R, ih=H-T-B;
  const xs = days.map((d,i)=>L+(i/(Math.max(1,days.length-1)))*iw);
  let parts = [`<svg viewBox="0 0 ${W} ${H}">`];
  for(let g=0;g<=4;g++){const y=T+ih*g/4;parts.push(`<line x1="${L}" y1="${y}" x2="${W-R}" y2="${y}" stroke="#e2e8f0"/>`);}
  if(opts.target!=null){const y=T+ih*(1-Math.min(1,opts.target/opts.maxL));parts.push(`<line x1="${L}" y1="${y}" x2="${W-R}" y2="${y}" stroke="#dc2626" stroke-dasharray="5 4" stroke-width="1.3"/>`);}
  days.forEach((d,i)=>{if(i%2===0||i===days.length-1)parts.push(`<text x="${xs[i]}" y="${H-10}" text-anchor="middle" font-size="10" fill="#64748b">${d.date.slice(5)}</text>`);});
  for(let g=0;g<=4;g++){const y=T+ih*(1-g/4);parts.push(`<text x="${L-6}" y="${y+3}" text-anchor="end" font-size="10" fill="#64748b">${yFmt(opts.maxL*g/4)}</text>`);
    if(opts.maxR)parts.push(`<text x="${W-R+6}" y="${y+3}" font-size="10" fill="#64748b">${(opts.maxR*g/4).toFixed(1)}</text>`);}
  series.forEach(s=>{
    const max = s.axis==="right" ? opts.maxR : opts.maxL;
    const pts = days.map((d,i)=> `${xs[i]},${T+ih*(1-Math.min(1,(d[s.key]||0)/max))}`).join(" ");
    parts.push(`<polyline fill="none" stroke="${s.color}" stroke-width="2.2" points="${pts}"/>`);
    days.forEach((d,i)=>{const y=T+ih*(1-Math.min(1,(d[s.key]||0)/max));parts.push(`<circle cx="${xs[i]}" cy="${y}" r="2.6" fill="${s.color}"><title>${d.date} ${s.name} ${yFmt(d[s.key])}</title></circle>`);});
  });
  parts.push("</svg>");el.innerHTML=parts.join("");
}
lineChart(document.getElementById("chart1"),[{key:"acos",name:"ACOS",color:"#dc2626"},{key:"roas",name:"ROAS",color:"#059669",axis:"right"}],v=>v.toFixed(2),{maxL:1.4,maxR:7,target:0.30});
lineChart(document.getElementById("chart2"),[{key:"ctr",name:"CTR",color:"#2563eb"},{key:"cvr",name:"CVR",color:"#d97706"}],v=>(v*100).toFixed(1)+"%",{maxL:0.06});

const s=DATA.总览, c=DATA.计数;
const k=[["总花费(USD模拟)",fmtN(s.花费),"活动级汇总"],["总销售额(USD模拟)",fmtN(s.销售额),"活动级汇总"],
 ["总体 ACOS",fmtP(s.ACOS),"目标 30%",s.ACOS<=0.30?"good":"warn"],["总体 ROAS",fmtN(s.ROAS),"销售额÷花费","good"],
 ["CTR",fmtP(s.CTR),"点击÷曝光"],["CVR",fmtP(s.CVR),"订单÷点击"]];
document.getElementById("kpis").innerHTML=k.map(x=>`<div class="card kpi"><div class="label">${x[0]}</div><div class="val ${x[3]||""}">${x[1]}</div><div class="note">${x[2]}</div></div>`).join("");

const ps=DATA.平台汇总, maxSpend=Math.max(...ps.map(x=>x.spend));
document.getElementById("chart3").innerHTML=`<table><thead><tr><th>平台</th><th>花费(USD模拟)</th><th style="width:120px">相对花费</th><th>ACOS</th><th>ROAS</th></tr></thead><tbody>`+
ps.map(p=>`<tr><td>${p.platform}</td><td>${fmtN(p.spend)}</td><td><div style="background:#e0e7ff;height:14px;border-radius:4px"><div style="background:#2563eb;height:14px;width:${(p.spend/maxSpend*100).toFixed(1)}%;border-radius:4px"></div></div></td><td class="${p.acos>0.30?'warn':'good'}">${fmtP(p.acos)}</td><td>${fmtN(p.roas)}</td></tr>`).join("")+`</tbody></table>`;

document.getElementById("summary").innerHTML=
 `<table><tbody><tr><td>清洗后明细行数</td><td><b>${c.清洗后行数}</b>（原始 ${DATA.清洗日志.C0_读取行数} 行，剔除重复 ${DATA.清洗日志.C3_重复行剔除} / 汇总 ${DATA.清洗日志.C2_汇总行剔除} / 缺失 ${DATA.清洗日志.C5_核心指标缺失剔除行} / 逻辑异常 ${DATA.清洗日志.C6_逻辑异常剔除}）</td></tr>`+
 `<tr><td>识别异常</td><td><b>${c.异常数}</b> 条（高危 ${c.高危异常数} 条，提示 ${c.异常数-c.高危异常数} 条）</td></tr>`+
 `<tr><td>否定词建议</td><td>N1 精准否定 <b>${c.否定词N1}</b> 条 · N2 观察 ${c.否定词N2} 条</td></tr>`+
 `<tr><td>增量机会</td><td>O1 词级 <b>${c.增量机会O1}</b> 条 · O2 预算 <b>${c.预算机会O2}</b> 条</td></tr>`+
 `<tr><td>建议总数</td><td><b>${c.建议总数}</b> 条，状态均为「待人工确认」</td></tr></tbody></table>`;

document.getElementById("anomTable").innerHTML=`<thead><tr><th>日期</th><th>活动</th><th>异常类型</th><th>严重度</th><th>命中信号</th><th>归因结论</th><th>置信度</th><th>建议动作（待确认）</th></tr></thead><tbody>`+
DATA.异常.map(x=>`<tr><td>${x.日期}</td><td>${x.活动编号}<br><span style="color:#64748b">${x.活动名称}</span></td><td>${x.异常编号}</td><td><span class="pill ${x.严重度==='高危'?'p-high':'p-info'}">${x.严重度}</span></td><td>${x.命中信号}</td><td>${x.归因结论}</td><td>${x.置信度}</td><td>${x.建议动作}</td></tr>`).join("")+`</tbody>`;

document.getElementById("sugTable").innerHTML=`<thead><tr><th>编号</th><th>类别</th><th>规则</th><th>活动</th><th>对象</th><th>依据</th><th>建议动作</th><th>状态</th></tr></thead><tbody>`+
DATA.建议.map(x=>`<tr><td>${x.建议编号}</td><td><span class="pill ${x.类别==='否定词'?'p-neg':'p-opp'}">${x.类别}</span></td><td>${x.规则}</td><td>${x.活动编号}</td><td>${x.对象}</td><td>${x.依据}</td><td>${x.建议动作}</td><td>${x.状态}</td></tr>`).join("")+`</tbody>`;
</script>
</body>
</html>
"""


def main():
    a = json.loads((PROC / "analysis.json").read_text(encoding="utf-8"))
    payload = {k: a[k] for k in ["总览", "每日", "平台汇总", "异常", "建议", "计数", "清洗日志"]}
    safe = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    rng = f"{a['日期范围'][0]} ~ {a['日期范围'][1]}"
    html = HTML.replace("__DATA__", safe).replace("__RANGE__", rng)
    (BI / "dashboard.html").write_text(html, encoding="utf-8")

    # 飞书多维表设计（结构 + 示例数据，非线上写入）
    fields = [
        ("表名", "字段名称", "字段类型", "中文说明", "示例值"),
        ("异常归因表", "日期", "日期", "异常发生日期", "2026-12-12"),
        ("异常归因表", "活动编号", "单行文本", "模拟活动ID（中文注释：活动编号）", "sp-02"),
        ("异常归因表", "活动名称", "单行文本", "活动名称", "核心品类-广泛拓词"),
        ("异常归因表", "异常编号", "单选", "异常主类型", "E1_ACOS突增"),
        ("异常归因表", "严重度", "单选", "高危/中危/提示", "高危"),
        ("异常归因表", "命中信号", "多行文本", "触发的规则信号", "ACOS_超7日基线1.5倍"),
        ("异常归因表", "归因结论", "多行文本", "决策树结论", "点击成本抬升（竞价/广告位溢价）"),
        ("异常归因表", "证据", "多行文本", "当日/基线/兄弟活动/广告位/事件", "JSON 字符串"),
        ("异常归因表", "建议动作", "多行文本", "待确认动作", "建议核查竞价与广告位溢价"),
        ("异常归因表", "置信度", "单选", "高/中/低", "高"),
        ("异常归因表", "处理状态", "单选", "待确认/已采纳/已驳回/观察中", "待确认"),
        ("建议待确认表", "建议编号", "单行文本", "建议唯一编号", "NEG-001"),
        ("建议待确认表", "类别", "单选", "否定词/增量机会/预算调整/广告位溢价", "否定词"),
        ("建议待确认表", "规则", "单选", "N1/N2/O1/O2/O3", "N1"),
        ("建议待确认表", "对象", "单行文本", "搜索词/预算/广告位", "cheap phone case wholesale"),
        ("建议待确认表", "依据", "多行文本", "支撑数值", "累计花费、点击、订单"),
        ("建议待确认表", "建议动作", "多行文本", "建议执行内容", "建议精准否定（exact）"),
        ("建议待确认表", "状态", "单选", "待人工确认/已采纳/已驳回", "待人工确认"),
        ("建议待确认表", "确认人/备注", "单行文本", "人工确认留痕", "-"),
    ]
    with (BI / "飞书多维表_字段与视图.csv").open("w", encoding="utf-8-sig", newline="") as f:
        import csv
        w = csv.writer(f); w.writerows(fields)

    views = """# 飞书多维表看板设计（个人项目/模拟数据验证）

> 当前环境未连接飞书线上多维表，故交付**字段结构 + 可导入 CSV + 视图配置设计**，不写线上表。

## 1. 三张表
| 表名 | 粒度 | 数据来源 | 用途 |
|---|---|---|---|
| 异常归因表 | 日期 × 活动 × 异常类型 | `data/processed/anomalies.csv` | 异常队列与归因复盘 |
| 建议待确认表 | 建议编号 | `data/processed/suggestions.csv` | 人工确认流转与采纳率统计 |
| 每日指标表 | 日期 | `data/processed/daily_metrics.csv` | 日报/周报数据底表 |

字段明细见 `飞书多维表_字段与视图.csv`。

## 2. 视图设计
1. **今日高危异常**：日期=最新日 且 严重度=高危，按命中信号分组。
2. **待确认建议池**：状态=待人工确认，按类别与依据花费降序。
3. **异常趋势**：按日期分组统计高危数，配 ACOS 折线。
4. **采纳率看板**：按周统计「已采纳 / (已采纳+已驳回+待确认)」，对应评测指标「建议采纳率」。

## 3. 人工确认流转
`待人工确认` → `已采纳（记录执行人/时间）` 或 `已驳回（记录原因）` → 回流至 `evaluation/BadCase表.md`。

## 4. 与离线看板关系
`bi/dashboard.html` 为无需登录即可查看的离线版；本设计为接入协同工具时的产品化方案。
"""
    (BI / "飞书多维表设计.md").write_text(views, encoding="utf-8")
    print(f"[看板] 已生成 bi/dashboard.html、飞书多维表_字段与视图.csv、飞书多维表设计.md（周期 {rng}）")


if __name__ == "__main__":
    main()
