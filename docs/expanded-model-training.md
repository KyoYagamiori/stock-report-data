# 主板历史扩容研究

扩容基于 Qlib 2026-11-10 冻结发行版的历史上市区间。纳入在研究区间内有记录的沪深主板股票，
包括后来上市和在区间内退出的股票。信号须有至少 160 根已观察日线，且符合原来的成交额和 BOLL 形态条件。
价格、成交量和权益因子按原仓库的 Qlib 口径恢复。入场使用信号后下一交易日的开盘代理，
出场使用入场日后三个交易日的收盘代理。无法结算的候选保留在回放排名中。

滚动开发回放按时间切分拟合、提前停止、门槛调校和随后的评估。使用同一评估池和日期比较扩容模型与
原 512 只样本池的对照模型。最终冻结收益回归、扣费盈利分类及亏损至少 3% 的风险分类三组权重。
调校沿用 40 个基点成本下至少 75% 正收益的目标、最低入选数、日期分块区间下界和正净收益门槛。
原始分类分数用于研究排序。缺少已核验的历史风险警示、交易限制和实际成交证据，仍按价格代理解读。

首轮回执、权重和逐股覆盖见[扩容研究记录](../output/research/expanded_model/2026-11-30/)。
现行日报继续读取原冻结权重，正式重训独立核验前向证据。

## 复现

获取 [Qlib 冻结发行版](https://github.com/chenditc/investment_data/releases/tag/2026-11-10)的
`qlib_bin.tar.gz` 和 `qlib_bin.manifest.json` 并放在同一目录。使用 `requirements-research.txt` 中的运行依赖。

```sh
python -m research_system.expanded_universe \
  --archive /path/to/qlib_bin.tar.gz --output /path/to/samples --workers 4
python -m research_system.expanded_model_training \
  --ref dbee4e08c6a1915686659092139ab6bf879a9b85 \
  --data /path/to/samples --output /path/to/weights
```
