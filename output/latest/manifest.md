# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-03T17:14:03+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-03

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261203-0604-early-full-46980687506 | output/archive/2026/12/03/early/20261203-0604-early-full-46980687506.json |
| noon | ready_b | B | 20261203-1202-noon-full-47031812344 | output/archive/2026/12/03/noon/20261203-1202-noon-full-47031812344.json |
| evening | not_ready | 暂无 | 暂无 | 暂无 |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-03-early | 2026-12-02 | 2026-12-02T15:36:00+08:00 | output/archive/2026/12/03/early/20261203-0604-early-full-46980687506.json | `45ffbf2d06c28d5c99e330d42a097d6bb548e5f94bd3f1bd3469558464e62de0` |
| noon | B | 2026-12-03-noon | 2026-12-03 | 2026-12-03T11:30:00+08:00 | output/archive/2026/12/03/noon/20261203-1202-noon-full-47031812344.json | `8c3f4771d163789a3db9946d5ec243f4f05b60a30d53accd97f20dbb7688912f` |
| close | A | 2026-12-03-close | 2026-12-03 | 2026-12-03T15:36:00+08:00 | output/archive/2026/12/03/close/20261203-1520-close-full-47073523811.json | `93575edd4e42e1e4ef204c191745aab8ea346fc7de7a60d765d989426be24bb7` |
| evening | A | 2026-11-30-evening | 2026-11-30 | 2026-11-30T15:35:57+08:00 | output/archive/2026/11/30/evening/20261130-2348-evening-full-46454066194.json | `000874c7bea45c6e06417562de5b7347e4ec44b361805be5390c1ca95a7606e9` |
| intraday | B | 2026-12-03-intraday | 2026-12-03 | 2026-12-03T11:01:12+08:00 | output/archive/2026/12/03/intraday/20261203-1101-intraday-light-47024058506.json | `693eb4783fbcf7d732c61d85f4074ebc50a398b1fedb3238fb37624341854acd` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
