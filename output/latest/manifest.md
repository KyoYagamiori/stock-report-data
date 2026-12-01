# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-01T11:35:03+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-11-30

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261201-0423-early-full-46505179451 | output/archive/2026/12/01/early/20261201-0423-early-full-46505179451.json |
| noon | ready_b | B | 20261201-1133-noon-full-46569344672 | output/archive/2026/12/01/noon/20261201-1133-noon-full-46569344672.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-01-early | 2026-11-30 | 2026-11-30T15:35:57+08:00 | output/archive/2026/12/01/early/20261201-0423-early-full-46505179451.json | `d5c98735af20d8cc3a70f8ac946da4566e827837e630de1bb89564a50dda8db6` |
| noon | B | 2026-12-01-noon | 2026-12-01 | 2026-12-01T11:30:00+08:00 | output/archive/2026/12/01/noon/20261201-1133-noon-full-46569344672.json | `45e059760b213237d648229f765ba1665fc68b2d57b82896a5ac6d7e1d8ddaa8` |
| close | A | 2026-11-30-close | 2026-11-30 | 2026-11-30T15:35:57+08:00 | output/archive/2026/11/30/close/20261130-1726-close-full-46390100376.json | `b5f466ab2b3e63bc6afcb9123a071ba2ada0e399c433c43c5dcba3e85a6c84e6` |
| evening | A | 2026-11-30-evening | 2026-11-30 | 2026-11-30T15:35:57+08:00 | output/archive/2026/11/30/evening/20261130-2348-evening-full-46454066194.json | `000874c7bea45c6e06417562de5b7347e4ec44b361805be5390c1ca95a7606e9` |
| intraday | B | 2026-12-01-intraday | 2026-12-01 | 2026-12-01T11:06:34+08:00 | output/archive/2026/12/01/intraday/20261201-1106-intraday-light-46565799113.json | `6b13af02237ecfdf10e4a4d1e1499f277a98d7995b8ed7b524e7073d38123122` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
