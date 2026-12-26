from pathlib import Path
from html import escape
import argparse
import os
import zipfile
import shutil

import duckdb

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

parser = argparse.ArgumentParser(description="Build the Taobao conversion report")
parser.add_argument("--full", type=Path, help="Official UserBehavior.csv or UserBehavior.csv.zip")
args = parser.parse_args()
source = args.full or Path("data/raw/raw_user_behavior_sample.csv")
if not source.is_file():
    parser.error(f"Input file not found: {source}")

if args.full and source.suffix.lower() == ".zip":
    extracted = Path("data/raw/UserBehavior.extracted.csv")
    partial = extracted.with_suffix(".partial")
    with zipfile.ZipFile(source) as archive:
        members = [m for m in archive.infolist() if Path(m.filename).name == "UserBehavior.csv"]
        if len(members) != 1:
            parser.error("Expected exactly one UserBehavior.csv inside the ZIP")
        with archive.open(members[0]) as src, partial.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=8 * 1024 * 1024)
    partial.replace(extracted)
    source = extracted

output = Path("results/full" if args.full else "results")
output.mkdir(parents=True, exist_ok=True)
data_label = "天池官方全量文件" if args.full else "天池数据的第三方样本"

with duckdb.connect(config={"threads": 4, "memory_limit": "5GB", "preserve_insertion_order": "false"}) as db:
    reader = db.read_csv(
        str(source.resolve()), header=not bool(args.full),
        columns={
            "user_id": "BIGINT", "item_id": "BIGINT", "category_id": "BIGINT",
            "behavior_type": "VARCHAR", "timestamp": "BIGINT",
        },
    )
    reader.create_view("input_events")
    db.execute(Path("sql/analysis.sql").read_text())
    raw, clean = db.execute(
        "SELECT (SELECT COUNT(*) FROM raw_events), (SELECT COUNT(*) FROM events)"
    ).fetchone()
    if args.full and raw < 90_000_000:
        parser.error(f"Input has {raw:,} rows and does not look like the official full file")
    viewers, buyers = db.execute("""
        SELECT COUNT(DISTINCT user_id),
               COUNT(DISTINCT user_id) FILTER (WHERE converted)
        FROM user_category_outcomes
    """).fetchone()
    if not viewers:
        raise ValueError("No eligible view events")
    assert 0 <= buyers <= viewers
    assert db.execute(
        "SELECT COUNT(*) FROM category_conversion WHERE buyers > viewers"
    ).fetchone()[0] == 0

    db.execute(f"""
        COPY (SELECT * FROM category_conversion ORDER BY viewers DESC, category_id)
        TO '{(output / "category_conversion.csv").as_posix()}' (HEADER, DELIMITER ',')
    """)
    rows = db.execute("""
        SELECT * FROM category_conversion
        WHERE viewers >= 30
        ORDER BY conversion_pct, viewers DESC, category_id
        LIMIT 10
    """).fetchall()

rate = 100 * buyers / viewers
table = "".join(
    "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
    for row in rows
)
report = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>淘宝购买转化分析</title>
<style>
body{{font:16px/1.6 system-ui,sans-serif;max-width:880px;margin:3rem auto;padding:0 1rem;color:#17233c;background:#f6f8fc}}
section,table{{background:white;padding:1rem;border-radius:12px;width:100%;box-sizing:border-box}}
td,th{{text-align:right;padding:.45rem;border-bottom:1px solid #e6ebf4}}
</style>
<h1>淘宝浏览后 24 小时购买转化</h1>
<p>{data_label} · 中国标准时间 · 2017-11-25 至 2017-12-03</p>
<section>原始事件 <b>{raw:,}</b> · 筛选去重后事件 <b>{clean:,}</b><br>
符合观察条件的浏览用户 <b>{viewers:,}</b> · 同款转化用户 <b>{buyers:,}</b> · 用户转化率 <b>{rate:.2f}%</b></section>
<h2>至少 30 位浏览用户的低转化品类</h2>
<table><thead><tr><th>品类编号</th><th>浏览人数</th><th>转化人数</th><th>转化率 (%)</th></tr></thead>
<tbody>{table}</tbody></table>
<p>仅统计能观察满 24 小时的浏览。匹配同一用户、同一商品，购买须晚于浏览且在 24 小时内。每个品类内按用户去重。低转化结果可用于提出排查假设。</p>
</html>"""
(output / "dashboard.html").write_text(report, encoding="utf-8")
metrics = f"""# 运行结果
数据：{data_label}

- 原始事件：{raw:,}
- 筛选去重后事件：{clean:,}
- 合格浏览用户：{viewers:,}
- 同款转化用户：{buyers:,}
- 24 小时用户转化率：{rate:.2f}%

简历表述：使用 DuckDB SQL 处理 {raw:,} 条淘宝行为事件，按用户、商品与时间匹配浏览和购买，构建 24 小时转化指标及品类看板，处理观察窗口截断与重复计数。
"""
(output / "summary.md").write_text(metrics, encoding="utf-8")
print(raw, clean, viewers, buyers, round(rate, 2))
print(rows)
