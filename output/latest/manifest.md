# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-10T11:33:07+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-09

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261210-0636-early-full-48421469287 | output/archive/2026/12/10/early/20261210-0636-early-full-48421469287.json |
| noon | ready_b | B | 20261210-1132-noon-full-48464973454 | output/archive/2026/12/10/noon/20261210-1132-noon-full-48464973454.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-10-early | 2026-12-09 | 2026-12-09T15:36:00+08:00 | output/archive/2026/12/10/early/20261210-0636-early-full-48421469287.json | `ddabd439e7ac2dba148f05407cfb7ac58c94fbdb3e8ee826dbb511381813a14a` |
| noon | B | 2026-12-10-noon | 2026-12-10 | 2026-12-10T11:30:00+08:00 | output/archive/2026/12/10/noon/20261210-1132-noon-full-48464973454.json | `5637a0db71189a62613dcf777e62f6f2493ac8cde84d56103c788dec1a848e26` |
| close | A | 2026-12-09-close | 2026-12-09 | 2026-12-09T15:36:00+08:00 | output/archive/2026/12/09/close/20261209-1914-close-full-48288777109.json | `a24c675318b34df13cf51d1a6b51eda3101e5a5a075edc6e5a69a60736ab26e5` |
| evening | A | 2026-12-09-evening | 2026-12-09 | 2026-12-09T15:36:00+08:00 | output/archive/2026/12/09/evening/20261209-2002-evening-full-48296843296.json | `b2488e8785a2a8eebd2ca293c332fca5635908d35b48220c0da4eef476a011e7` |
| intraday | B | 2026-12-10-intraday | 2026-12-10 | 2026-12-10T11:13:40+08:00 | output/archive/2026/12/10/intraday/20261210-1113-intraday-light-48462244272.json | `13a5a467a043d2a7692abb7a360f466f84cface0e3745cc5bd45928262bca9c2` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
