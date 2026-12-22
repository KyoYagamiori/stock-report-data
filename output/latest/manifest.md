# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-22T22:33:42+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-22

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261222-0519-early-full-50900871414 | output/archive/2026/12/22/early/20261222-0519-early-full-50900871414.json |
| noon | ready_b | B | 20261222-1132-noon-full-50963784083 | output/archive/2026/12/22/noon/20261222-1132-noon-full-50963784083.json |
| evening | ready_a | A | 20261222-2233-evening-full-51082542338 | output/archive/2026/12/22/evening/20261222-2233-evening-full-51082542338.json |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-22-early | 2026-12-21 | 2026-12-21T16:30:00+08:00 | output/archive/2026/12/22/early/20261222-0519-early-full-50900871414.json | `e3b61bdf252d638b2b191e47f9741de544ab256ec4ac756c392b8a96c24d92fe` |
| noon | B | 2026-12-22-noon | 2026-12-22 | 2026-12-22T11:30:00+08:00 | output/archive/2026/12/22/noon/20261222-1132-noon-full-50963784083.json | `90993c4ee43a369da6697bd885e65e07fabdd18a5a5fb598b9abf2bf87846e6a` |
| close | A | 2026-12-22-close | 2026-12-22 | 2026-12-22T15:36:00+08:00 | output/archive/2026/12/22/close/20261222-1953-close-full-51049641485.json | `44e5bbe129038096857abb0f778e1e16c6e86a9a1a342bf1742d929804407579` |
| evening | A | 2026-12-22-evening | 2026-12-22 | 2026-12-22T15:36:00+08:00 | output/archive/2026/12/22/evening/20261222-2233-evening-full-51082542338.json | `ffd0e35f9e3577b896e77f35a6b4a85d1b96446b1ae02622e1668a3397b0c591` |
| intraday | B | 2026-12-22-intraday | 2026-12-22 | 2026-12-22T15:04:48+08:00 | output/archive/2026/12/22/intraday/20261222-1504-intraday-light-50995849666.json | `dc85b62bd2e9633ed5eeb95a63c988ae07db28af2a174d93c3f4e7a582dd5958` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
