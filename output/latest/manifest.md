# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-11-30T16:11:31+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-11-30

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261130-0452-early-full-46308738308 | output/archive/2026/11/30/early/20261130-0452-early-full-46308738308.json |
| noon | ready_b | B | 20261130-1131-noon-full-46347485830 | output/archive/2026/11/30/noon/20261130-1131-noon-full-46347485830.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-11-30-early | 2026-11-27 | 2026-11-27T15:35:57+08:00 | output/archive/2026/11/30/early/20261130-0452-early-full-46308738308.json | `3f3b707e3d3bd881e408e944ac4a003c53e7f82e0b7a943090ad8cb0f40f6689` |
| noon | B | 2026-11-30-noon | 2026-11-30 | 2026-11-30T11:30:00+08:00 | output/archive/2026/11/30/noon/20261130-1131-noon-full-46347485830.json | `72a3918aedfe04a4a11ff3e95a8728529952caeb382bbc6f2b75d11c565394ff` |
| close | B | 2026-11-30-close | 2026-11-30 | 2026-11-30T15:35:57+08:00 | output/archive/2026/11/30/close/20261130-1610-close-full-46379056511.json | `7838ba133a07740b288f4ac2fff551d955ac8a8a3903732d2558062c74b3200c` |
| evening | A | 2026-11-27-evening | 2026-11-27 | 2026-11-27T15:35:57+08:00 | output/archive/2026/11/27/evening/20261127-2202-evening-full-46011951212.json | `74b1971782e1f7a1998c3bcebb9a4f7242f99a62390e7224fac1f4b12aa29b60` |
| intraday | B | 2026-11-30-intraday | 2026-11-30 | 2026-11-30T10:36:09+08:00 | output/archive/2026/11/30/intraday/20261130-1036-intraday-light-46341622923.json | `2ad6b26f74ff0d436b4cc3310c4b37b3875d07b660c53c11294e6bad9fd0fd33` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
