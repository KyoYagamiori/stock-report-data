# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-21T13:31:41+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-18

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261221-0132-early-full-50656800692 | output/archive/2026/12/21/early/20261221-0132-early-full-50656800692.json |
| noon | ready_b | B | 20261221-1135-noon-full-50722047438 | output/archive/2026/12/21/noon/20261221-1135-noon-full-50722047438.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-21-early | 2026-12-18 | 2026-12-18T15:36:00+08:00 | output/archive/2026/12/21/early/20261221-0132-early-full-50656800692.json | `51c06304bba5082ca6733c7a3976e7872a5082db3a8e1bc11c6bb146484b777b` |
| noon | B | 2026-12-21-noon | 2026-12-21 | 2026-12-21T11:30:00+08:00 | output/archive/2026/12/21/noon/20261221-1135-noon-full-50722047438.json | `3e5d372d155cf21eb0e3cc82a2bb19d17c9388272e7f3b0d5acc9494cc6852da` |
| close | A | 2026-12-18-close | 2026-12-18 | 2026-12-18T15:36:00+08:00 | output/archive/2026/12/18/close/20261218-1843-close-full-50277958765.json | `32941e1d6879709b56447508184040f65f865d9c059beeb4f920524be7e4a7c0` |
| evening | A | 2026-12-18-evening | 2026-12-18 | 2026-12-18T15:36:00+08:00 | output/archive/2026/12/18/evening/20261218-2206-evening-full-50310817172.json | `b7cbc3a481b8d819cbb70b10a6ad673c0963f0ba77dd9f08e4b6857807df8d1e` |
| intraday | B | 2026-12-21-intraday | 2026-12-21 | 2026-12-21T13:31:36+08:00 | output/archive/2026/12/21/intraday/20261221-1331-intraday-light-50735377480.json | `6ee4d4d6336c6e2f5b171426e31827aa30dcb5ec56597d6ff8e1b198515419f0` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
