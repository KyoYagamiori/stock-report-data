# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-23T11:32:27+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-22

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261223-0339-early-full-51150730041 | output/archive/2026/12/23/early/20261223-0339-early-full-51150730041.json |
| noon | ready_b | B | 20261223-1131-noon-full-51238229540 | output/archive/2026/12/23/noon/20261223-1131-noon-full-51238229540.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-23-early | 2026-12-22 | 2026-12-22T15:36:00+08:00 | output/archive/2026/12/23/early/20261223-0339-early-full-51150730041.json | `f2fdd9006aaede93078b207b3b4d8787ac7d128f8bff2220c2dbad1fea89fd2b` |
| noon | B | 2026-12-23-noon | 2026-12-23 | 2026-12-23T11:30:00+08:00 | output/archive/2026/12/23/noon/20261223-1131-noon-full-51238229540.json | `1952c991c2e09e9fb42722a36b7882ad778112988b07b364b2e474ee8e37fbdf` |
| close | A | 2026-12-22-close | 2026-12-22 | 2026-12-22T15:36:00+08:00 | output/archive/2026/12/22/close/20261222-1953-close-full-51049641485.json | `44e5bbe129038096857abb0f778e1e16c6e86a9a1a342bf1742d929804407579` |
| evening | A | 2026-12-22-evening | 2026-12-22 | 2026-12-22T15:36:00+08:00 | output/archive/2026/12/22/evening/20261222-2310-evening-full-51090804068.json | `da207c0a5f64c3f5860a90ef0b2587861bcc9d578f6d252c91e56aa315c859c4` |
| intraday | B | 2026-12-22-intraday | 2026-12-22 | 2026-12-22T15:04:48+08:00 | output/archive/2026/12/22/intraday/20261222-1504-intraday-light-50995849666.json | `dc85b62bd2e9633ed5eeb95a63c988ae07db28af2a174d93c3f4e7a582dd5958` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
