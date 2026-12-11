# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-11T23:01:57+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-11

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261211-0824-early-full-48680842070 | output/archive/2026/12/11/early/20261211-0824-early-full-48680842070.json |
| noon | ready_b | B | 20261211-1131-noon-full-48706258025 | output/archive/2026/12/11/noon/20261211-1131-noon-full-48706258025.json |
| evening | ready_a | A | 20261211-2301-evening-full-48808028876 | output/archive/2026/12/11/evening/20261211-2301-evening-full-48808028876.json |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-11-early | 2026-12-10 | 2026-12-10T16:30:00+08:00 | output/archive/2026/12/11/early/20261211-0824-early-full-48680842070.json | `d8bcf45e7aa69c7d98726b9cd703fa3e21195a8e4cedcab9f08d834d9032d8f9` |
| noon | B | 2026-12-11-noon | 2026-12-11 | 2026-12-11T11:30:00+08:00 | output/archive/2026/12/11/noon/20261211-1131-noon-full-48706258025.json | `e097cbcebdd8566b0ebc5dab0d469bb17672591ab4bcc7bcaff4bb4fc5ad5c0f` |
| close | A | 2026-12-11-close | 2026-12-11 | 2026-12-11T15:36:00+08:00 | output/archive/2026/12/11/close/20261211-1520-close-full-48808028876.json | `d722e5a460dca3e68b15d7ec60ae7a285d4bf4e705dfda29023648a7c1a5f618` |
| evening | A | 2026-12-11-evening | 2026-12-11 | 2026-12-11T15:36:00+08:00 | output/archive/2026/12/11/evening/20261211-2301-evening-full-48808028876.json | `7dd8a4d6eadfaa2f18cdb09a7ce0ec3f97497811d20fa6ae02e0e9e1de33bb88` |
| intraday | B | 2026-12-11-intraday | 2026-12-11 | 2026-12-11T14:10:00+08:00 | output/archive/2026/12/11/intraday/20261211-1410-intraday-light-48725672745.json | `75c8f340f856aa5e5235e20a7bc86c1259977271d2d09386b7ba58c80b130656` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
