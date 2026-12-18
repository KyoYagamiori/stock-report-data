# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-18T18:32:20+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-18

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261218-0204-early-full-50120760828 | output/archive/2026/12/18/early/20261218-0204-early-full-50120760828.json |
| noon | ready_b | B | 20261218-1135-noon-full-50230409838 | output/archive/2026/12/18/noon/20261218-1135-noon-full-50230409838.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-18-early | 2026-12-17 | 2026-12-17T15:36:00+08:00 | output/archive/2026/12/18/early/20261218-0204-early-full-50120760828.json | `89517bf87c7a556f67bbc7ab4a7597234273fecf16694a1bf933c70a1113c643` |
| noon | B | 2026-12-18-noon | 2026-12-18 | 2026-12-18T11:30:00+08:00 | output/archive/2026/12/18/noon/20261218-1135-noon-full-50230409838.json | `cc9d423d58533e1c1c1fe1791149fc9e61f4254a62419862920a3915a0d4cb70` |
| close | A | 2026-12-18-close | 2026-12-18 | 2026-12-18T15:36:00+08:00 | output/archive/2026/12/18/close/20261218-1802-close-full-50271331536.json | `0f01dfffd950f75608885621bf2aad1a5c32648de25a41fbdebf169b85f64162` |
| evening | A | 2026-12-17-evening | 2026-12-17 | 2026-12-17T15:36:00+08:00 | output/archive/2026/12/17/evening/20261217-2232-evening-full-50075857692.json | `9f3afd043ee49c24b052111e224e40ebe290f91c5a1546ad84b22d231909eb4f` |
| intraday | B | 2026-12-18-intraday | 2026-12-18 | 2026-12-18T13:57:42+08:00 | output/archive/2026/12/18/intraday/20261218-1357-intraday-light-50235746117.json | `30d298d6e1cfaac9334282770140d676469417c5e538e9d8b5660c4df5681ad8` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
