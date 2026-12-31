# 股票行情快照 Manifest

- Schema：1.6.1
- 更新时间：2026-12-31T23:32:50+08:00
- 交易日状态：交易日
- 最近已完成交易日：2026-12-31

## 报告就绪状态

| 报告 | 状态 | 等级 | Snapshot ID | 权威文件 |
|---|---|---|---|---|
| early | ready_a | A | 20261231-0355-early-full-52827502580 | output/archive/2026/12/31/early/20261231-0355-early-full-52827502580.json |
| noon | ready_b | B | 20261231-1136-noon-full-52894915804 | output/archive/2026/12/31/noon/20261231-1136-noon-full-52894915804.json |
| evening | ready_a | A | 20261231-2332-evening-full-52990634390 | output/archive/2026/12/31/evening/20261231-2332-evening-full-52990634390.json |

## 权威快照指针

| 类型 | 等级 | 报告周期 | 行情日期 | 最新行情时间 | 不可变文件 | SHA-256 |
|---|---|---|---|---|---|---|
| early | A | 2026-12-31-early | 2026-12-30 | 2026-12-30T16:30:00+08:00 | output/archive/2026/12/31/early/20261231-0355-early-full-52827502580.json | `2a058206f3766ed496695a376d1f350eb75298e6c1094d742a20fb0baf840828` |
| noon | B | 2026-12-31-noon | 2026-12-31 | 2026-12-31T11:30:00+08:00 | output/archive/2026/12/31/noon/20261231-1136-noon-full-52894915804.json | `05944c4b2929ad74a0934747502662d1bc579d9fe84faa2c63bf4818cd177e1c` |
| close | A | 2026-12-31-close | 2026-12-31 | 2026-12-31T15:25:04+08:00 | output/archive/2026/12/31/close/20261231-1525-close-full-52922633216.json | `0884a56a7acc1ada6a46eacd001d784d02b4d4aac7799ce0427a5e6c5daf1ce4` |
| evening | A | 2026-12-31-evening | 2026-12-31 | 2026-12-31T15:25:04+08:00 | output/archive/2026/12/31/evening/20261231-2332-evening-full-52990634390.json | `9d154df4e132e251da94b24672e0ebd3f7da2b9710a3bb60edd0672324d805c3` |
| intraday | B | 2026-12-31-intraday | 2026-12-31 | 2026-12-31T14:13:38+08:00 | output/archive/2026/12/31/intraday/20261231-1413-intraday-light-52913608418.json | `f5061d0a91403cdf6c7e5411d53b62372465a5f5edebc137b7cfc11a89193e6d` |

> 机器读取应以 Manifest 中的不可变 JSON 文件和 SHA-256 为准；`latest` 仅供人工查看与旧入口兼容。
