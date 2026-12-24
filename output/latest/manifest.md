# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-24T23:00:07+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-24

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261224-0320-early-full-51416412002 | output/archive/2026/12/24/early/20261224-0320-early-full-51416412002.json |
| noon | ready_b | B | 20261224-1132-noon-full-51501061485 | output/archive/2026/12/24/noon/20261224-1132-noon-full-51501061485.json |
| evening | ready_a | A | 20261224-2300-evening-full-51609274973 | output/archive/2026/12/24/evening/20261224-2300-evening-full-51609274973.json |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-24-early | 2026-12-23 | 2026-12-23T15:35:57+08:00 | output/archive/2026/12/24/early/20261224-0320-early-full-51416412002.json | `c7f5ab6c7b48eedeb5b4a58d5c039518b4f17ad119cba43afb046c8ca503486b` |
| noon | B | 2026-12-24-noon | 2026-12-24 | 2026-12-24T11:30:00+08:00 | output/archive/2026/12/24/noon/20261224-1132-noon-full-51501061485.json | `24fbe4a5bf11ee4935f9bdc78cbceb214f6e10151ce2782465db9a6507ceb249` |
| close | A | 2026-12-24-close | 2026-12-24 | 2026-12-24T15:35:57+08:00 | output/archive/2026/12/24/close/20261224-1947-close-full-51577746173.json | `29f810a07056a81f1c3612c88d8ddba40e651b7d7f8e8b54e84004862c4b8e6a` |
| evening | A | 2026-12-24-evening | 2026-12-24 | 2026-12-24T15:35:57+08:00 | output/archive/2026/12/24/evening/20261224-2300-evening-full-51609274973.json | `ed4f3578476190f2325c9195747556fa18e5bdc0080c5f088e170cdabe1e2b9f` |
| intraday | B | 2026-12-24-intraday | 2026-12-24 | 2026-12-24T14:47:51+08:00 | output/archive/2026/12/24/intraday/20261224-1447-intraday-light-51529013081.json | `dbfe74c1ca227cc4e27d84aebe364dc492e6baf25fc11fb90ed561a9d732cdcb` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
