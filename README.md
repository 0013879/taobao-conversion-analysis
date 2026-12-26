# 淘宝用户购买转化分析

基于阿里云天池官方 UserBehavior 全量数据，分析用户浏览同款商品后 24 小时内是否购买。第三方 10 万条样本保留用于快速复跑。

## 全量结果

- 原始事件 100,150,807 条，筛选去重后 100,095,182 条。
- 983,842 位合格浏览用户中，409,763 位在浏览后 24 小时内购买过同一商品，转化率为 **41.65%**。
- 共输出 9,345 个品类。品类 903158 有 4,045 位合格浏览用户，观测到的同款转化用户为 0，可先排查事件覆盖和商品关联质量。
- [全量看板](results/full/dashboard.html) · [全量明细](results/full/category_conversion.csv) · [简历条目](RESUME.md)

同款复购匹配使用 DuckDB 的 ASOF LEFT JOIN，为每次浏览找到同一用户、同一商品的下一次购买，再检查是否落在 24 小时内。

## 复现

1. 将[样本 CSV](https://github.com/bluesblue320-hue/Taobao-User-Behavior-Conversion-Analysis/tree/main/data) 放在 `data/raw/raw_user_behavior_sample.csv`。[官方全量数据页](https://tianchi.aliyun.com/dataset/649)。
2. 在项目目录运行 `python -m pip install -r requirements.txt`，再运行 `python run.py`。Windows 本地已配置项目虚拟环境，可直接运行 `.\.venv\Scripts\python.exe run.py`。
3. 查看 `results/category_conversion.csv` 和 `results/dashboard.html`。核心 SQL 位于 `sql/analysis.sql`。

## 指标口径

- 使用北京时间 2017-11-25 至 2017-12-03 的事件，按五个原始字段去重，并校验行为类型和关键字段。
- 分母为至少产生过一次合格浏览的去重用户。合格浏览截至 12 月 3 日零点之前，给每次浏览留足 24 小时观察窗口。
- 分子为至少有一次合格浏览满足同用户、同商品、购买时间晚于浏览时间且间隔不超过 24 小时的去重用户。
- 品类按浏览事件归属。每位用户在同一品类只计一次，可能出现在多个品类中。全局转化率单独去重计算。
- 看板对至少有 30 位浏览用户的品类按转化率排序。30 人是展示门槛，未用于显著性检验。

## 样本发现

100,000 条原始事件经筛选和去重后保留 99,956 条。980 位用户有符合观察条件的浏览，其中 410 位发生至少一次同款购买，样本整体用户转化率为 41.84%。

品类 1080785 有 185 位合格浏览用户，观测到的同款购买转化用户为 0。该品类可优先检查购买事件覆盖和商品关联质量，再用全量数据复跑确认。样本的截取方式可能影响用户行为完整性，结果只描述该样本。

## 运行官方全量数据

从 [阿里云天池数据页](https://tianchi.aliyun.com/dataset/649) 下载官方压缩包，放到 `data/raw/UserBehavior.csv.zip`。准备足够空间存放解压后的 CSV 和运行中间数据。然后执行：

```powershell
.\.venv\Scripts\python.exe run.py --full data/raw/UserBehavior.csv.zip
```

也可以传入已解压、无表头的官方 `UserBehavior.csv`。全量运行生成 `results/full/dashboard.html`、`results/full/category_conversion.csv` 和 `results/full/summary.md`。简历以实际生成的摘要为准。已验证样本和官方全量运行。官方 ZIP 的本地 SHA-256 为 CE56E7BCCFE48F9C58134B691FB49430A3262FBD808A6B49F07A8C66AACC73D5。原始数据和虚拟环境不随 GitHub 项目发布。
