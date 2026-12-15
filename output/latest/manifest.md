# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-15T18:20:55+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-15

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261215-0515-early-full-49393936229 | output/archive/2026/12/15/early/20261215-0515-early-full-49393936229.json |
| noon | ready_b | B | 20261215-1152-noon-full-49458020282 | output/archive/2026/12/15/noon/20261215-1152-noon-full-49458020282.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-15-early | 2026-12-14 | 2026-12-14T15:36:00+08:00 | output/archive/2026/12/15/early/20261215-0515-early-full-49393936229.json | `a5cad445a4cd10187fc416629b2a05be852f3bb3e38bc2ae711ff354adc0b537` |
| noon | B | 2026-12-15-noon | 2026-12-15 | 2026-12-15T11:30:00+08:00 | output/archive/2026/12/15/noon/20261215-1152-noon-full-49458020282.json | `809b7a06c2c31279d5e150b05453b0292efc4949a7afa1cfa1b28e256c95f54c` |
| close | A | 2026-12-15-close | 2026-12-15 | 2026-12-15T15:36:00+08:00 | output/archive/2026/12/15/close/20261215-1809-close-full-49514829157.json | `bca4a4b481e1027e7f2bd69acbdc0b605853efe86ebf6b6b9d2e7415a75a18fe` |
| evening | A | 2026-12-14-evening | 2026-12-14 | 2026-12-14T15:36:00+08:00 | output/archive/2026/12/14/evening/20261214-2256-evening-full-49314556754.json | `4d130845d3b8aabcf508517ff6d8881ccd6e49893c6ae65fa6c0c92748f1f2e4` |
| intraday | B | 2026-12-15-intraday | 2026-12-15 | 2026-12-15T10:31:56+08:00 | output/archive/2026/12/15/intraday/20261215-1031-intraday-light-49447034547.json | `76d0531877ae481baefe7fe6b5c98b891f959bd2638f24a666290f1b83a0c459` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
