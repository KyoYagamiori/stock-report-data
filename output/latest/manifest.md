# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-25T19:32:05+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-25

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261225-0316-early-full-51650404184 | output/archive/2026/12/25/early/20261225-0316-early-full-51650404184.json |
| noon | ready_b | B | 20261225-1135-noon-full-51735070346 | output/archive/2026/12/25/noon/20261225-1135-noon-full-51735070346.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-25-early | 2026-12-24 | 2026-12-24T15:35:57+08:00 | output/archive/2026/12/25/early/20261225-0316-early-full-51650404184.json | `0c6012619a2aa3bcc84d2f463348797e2ded1d893a2ea2ffabd3b3444095b0b7` |
| noon | B | 2026-12-25-noon | 2026-12-25 | 2026-12-25T11:30:00+08:00 | output/archive/2026/12/25/noon/20261225-1135-noon-full-51735070346.json | `8a30ddfd3d5188b34f50f954a28c56f11876c37ca5bf98229473e181e195966d` |
| close | A | 2026-12-25-close | 2026-12-25 | 2026-12-25T15:36:00+08:00 | output/archive/2026/12/25/close/20261225-1931-close-full-51777690761.json | `bfec3018e62b7e4be3b2a64024eb5d710039fa6ad94a577b32e7862fe3984a0c` |
| evening | A | 2026-12-24-evening | 2026-12-24 | 2026-12-24T15:35:57+08:00 | output/archive/2026/12/24/evening/20261224-2300-evening-full-51609274973.json | `ed4f3578476190f2325c9195747556fa18e5bdc0080c5f088e170cdabe1e2b9f` |
| intraday | B | 2026-12-25-intraday | 2026-12-25 | 2026-12-25T15:02:12+08:00 | output/archive/2026/12/25/intraday/20261225-1502-intraday-light-51743444430.json | `ab79bdf3908603fbebcd0581be5448b4bee2540de49d263352c676bb8b59da8c` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
