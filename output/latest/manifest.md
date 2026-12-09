# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-09T11:32:32+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-08

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261209-0747-early-full-48189556386 | output/archive/2026/12/09/early/20261209-0747-early-full-48189556386.json |
| noon | ready_b | B | 20261209-1131-noon-full-48221360005 | output/archive/2026/12/09/noon/20261209-1131-noon-full-48221360005.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-09-early | 2026-12-08 | 2026-12-08T15:36:00+08:00 | output/archive/2026/12/09/early/20261209-0747-early-full-48189556386.json | `6d744b2baedae1e0b217d5a47cb287ff5cdf37b34186328ac7611281798395ac` |
| noon | B | 2026-12-09-noon | 2026-12-09 | 2026-12-09T11:30:00+08:00 | output/archive/2026/12/09/noon/20261209-1131-noon-full-48221360005.json | `c998fefca72046fdf52c3c82f0d2b7b62749c1918c6c92a5c4501011103a7351` |
| close | A | 2026-12-08-close | 2026-12-08 | 2026-12-08T15:36:00+08:00 | output/archive/2026/12/08/close/20261208-1919-close-full-48048103264.json | `a179f704c28e7916cb80450a1d1548dc36834576b765857141ddf31f580bad95` |
| evening | A | 2026-12-08-evening | 2026-12-08 | 2026-12-08T15:36:00+08:00 | output/archive/2026/12/08/evening/20261208-2344-evening-full-48096536256.json | `26fadac02442ba8e8725430f4a6ead3302c9706e8224a5511fbe6964c61c3be9` |
| intraday | B | 2026-12-08-intraday | 2026-12-08 | 2026-12-08T10:33:39+08:00 | output/archive/2026/12/08/intraday/20261208-1033-intraday-light-47971348992.json | `925e19e23a73744eda7e2a972487c86fd3d7d1e1ed342c649b481f4b26261587` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
