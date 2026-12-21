---
archived_at: "2026-12-21T12:51:28+08:00"
market_cutoff: "2026-12-21T11:30:00+08:00"
news_cutoff: "2026-12-21T12:40:00+08:00"
snapshot: "20261221-1135-noon-full-50722047438"
quality: ready_b
active_pool: ["002371","600566","000697","601083","600642","603279","300357","002373"]
card_codes: ["002371","600566","601083"]
focus_stock_code: null
focus_status: data_unavailable
focus_reason: "北方华创原案失效，546.24低于546.85，无合格替补"
technical_stock_code: null
technical_status: data_unavailable
technical_reason: "济川药业低于31.01，炼石航空原窗已结束，无新交易窗"
research_method: market_event_technical_dual_pick_v1
screen_version: "boll_early_v3_20261105"
screen_file: "output/boll/archive/2026-12-18/20261221T113649141334-noon/screen.json"
noon_audit_file: "output/boll/noon_checks/2026-12-21/113709880617.json"
entry_review_file: "output/boll/archive/2026-12-21/entry-review-noon-113441904886/review.json"
opening_file: "output/opening/archive/2026-12-21/095702319856.json"
market_date: "2026-12-21"
last_accepted_market_date: "2026-12-18"
technical_screen_complete: false
full_universe_verified: false
universe_count: 5222
valid_quotes: 5213
no_trade_quotes: 8
missing_quotes: 1
evaluated_count: 5222
early_feature_available_count: 3549
model_scored: 32
company_diligence_complete: false
original_forecast: "reports/forecasts/2026/12/18/evening.json"
original_issued_at: "2026-12-18T21:10:49+08:00"
valid_from: "2026-12-21T09:50:00+08:00"
valid_until: "2026-12-21T11:15:00+08:00"
entry_rule: "12月21日09:50—11:15，首根合规线10:15结束。完整15分钟低点＞546.85且≤549.02，收阳且收在549.02—549.50元，量≥18日同窗1.2倍。确认后仍有带内可成交报价，159516和中微公司均较18日收盘上涨，无新增风险才考虑开仓。先触防守、确认后越带、缺同窗量或到期放弃。不加仓。"
invalidation_price: 546.85
forecast_registered: false
sha256: "2546c149bf4a3289d252888a38be4443a169307960d2d2fe6fc77310604de8f8"
---

# 2026-12-21 午报

北京时间｜[沪](https://www.sse.com.cn/disclosure/dealinstruc/closed/)[深](https://www.szse.cn/disclosure/notice/general/t20251222_618087.html)交易日｜行情11:30，目标时点事后恢复｜资讯09:45后至12:40

## 1. 首选与操作

**下午不新开、不补仓。北方华创先触减仓、后破防守，济川药业也已失效。** [12月18日完成日线](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/screen.json)通过，今日11:30应核5222只，缺1只，尚未得出全市场完整推荐。

[午盘](https://m.cls.cn/telegraph)沪指涨0.35%、深成指涨1.30%、创业板指涨1.65%。沪深半日成交8999亿元，较上周五上午多661亿元。财联社全市场口径超4600股上涨，强势集中在软件、网络安全，原计划未跟上。

- **A 综合｜撤销北方华创002371。** [午收556.23元](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/002283-002388.json)跌0.06%，弱于中微公司（+0.52%），强于中科飞测（−0.91%）。[三季报](https://static.cninfo.com.cn/finalpage/2026-10-30/1225641389.PDF)的订单增长和经营净现金流55.91亿元仍是支撑，但毛利率降至39.44%，物料紧张影响交付。设备三股仅1家上涨，难以支持重新入场。
- **B 技术｜空缺。** 北方从午价到562.26元，按原防守和往返0.4%成本估算，净空间仅约0.33倍风险。济川已破位，炼石航空确认后跌回带下。三者均不延窗。
- **C VCP｜锦江航运601083仅作形态暂选。** 冲过枢纽又回落，缺同窗量、后续可成交报价和原交易窗，买点空缺，见第5节。

### 交易动作预测

13:00至15:00且不早于发布。空仓观望。已有可卖仓若上午触发后仍未执行，按[原案](https://github.com/KyoYagamiori/stock-report-data/blob/main/reports/forecasts/2026/12/18/evening.json)优先处理退出，北方546.85、济川31.01均已触及，按可成交报价评估，不等回到原价，不重复减仓。今日新买部分最早22日可卖，跳空或跌停可能使保护价无法兑现。

## 2. 上期验证与买卖点复盘

[早报](https://github.com/KyoYagamiori/stock-report-data/blob/main/reports/archive/2026/12/21/early.md)后，09:57发布的[开盘补验](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/opening/archive/2026-12-21/095702319856.json)补齐26/27只。北方首根高564.80、低550.10、收550.16，量为18日同窗0.76倍，触562.26后收回其下，**09:45已满足减三分之一条件**。[中财网10:43:51](https://quote.cfi.cn/quote10802_002371.html)及[午盘快照](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/archive/2026/12/21/noon/20261221-1135-noon-full-50722047438.json)均记最低546.24，随后退出条件成立，首根低点仍高于防守，具体破位分钟及成交未核。

[09:50—11:15原窗](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-21/entry-review-noon-113441904886/review.json)只计10:15起五根完整线。北方10:30收548.00，11:00量1.43倍却收549.73，均未收在549.02—549.50。五根低点最低547.08，单看这五根会漏掉破位。济川10:30收31.30在31.26—31.83内，但收阴、量仅0.70倍，11:15低30.95，[午收30.89](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/600543-600665.json)。

[后台候选](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261218T223008-close/entry_plans.json)炼石航空000697在10:15低8.88、收阳8.91、量2.88倍，下一根开8.91仍在8.88—8.97，[午收8.87](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/000676-000822.json)，未破8.65。仅技术及后续价格达标，公司、同业和成交未证实，不计收益。

## 3. 全球重点新闻

- [12:03财联社](https://m.cls.cn/telegraph)汇总，世行将中国2026年增长预期上调0.1个百分点至4.5%，主要依据是高科技投资和出口。四部门提出到2028年“一箱制”集装箱铁水联运量年均增长逾7%，物流股还需核实运量和利润率。
- [12:13](https://m.cls.cn/telegraph)日本20年期国债收益率升1.5基点至3.585%，5年期降1.5基点至2.125%，长端融资成本压力上升。
- [11:49](https://m.cls.cn/telegraph)据IDC，三季度全球智能眼镜出货408.5万台，同比降7.9%，中国降22.4%。关注新品能否弥补旧款回落。欧美及中东能源供应未核到足以改动早报判断的新增事实。

## 4. 板块与ETF

### 活跃领域与细分板块（ETF）

11:30沪深300ETF 510300报4.077，跌0.02%。下表5日／20日为[18日收盘相对该宽基的涨幅差](https://github.com/KyoYagamiori/stock-report-data/blob/main/reports/archive/2026/12/21/early.md)，单位为百分点。

|赛道与跟踪指数|5日／20日|午间判断|
|---|---:|---|
|[159899 中证全指软件](https://finance.sina.com.cn/money/fund/aiassistant/etfsp/2026-12-17/doc-inkemqfs0947005.shtml)|未核|午涨7.85%，网络安全十余股涨停，有扩散，缺平台及同窗量，不追高|
|[159516 中证半导体材料设备主题](https://cn.investing.com/etfs/159516-historical-data)|−0.27／+10.59|09:45报0.573，11:15报0.575、同窗量0.76倍，午收0.577，仍低于前高0.637，转强晚于原窗|
|159647 中证中药|−0.60／+1.36|午价和同窗量缺，前高0.936。济川、白云山、片仔癀全跌，样本偏弱|

### 资金动向与交易观察（龙虎榜）

[18日康强电子002119](https://finance.eastmoney.com/a/202612183959093170.html)整榜净买2.58亿元，机构净买3930.67万元，深股通净买1.05亿元。[首根收23.00，午收23.22](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/002072-002177.json)，半日成交26.63亿元，未收复24.11，继续观察。

## 5. 跟踪股变化与VCP

[东威科技688700](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/688631-688800.json)首根33.28、午收33.68，涨2.06%，两个时点均高于18日中轨33.22。[合同](https://cfi.cn/p20261218001010.html)兑现仍看交付，旧买点不续。

**VCP独立观察**　[11:30形态／后台／展示](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/early_queue.json)为13／10／2。锦江距枢纽0.17ATR，优于申能股份1.00和景津装备1.02，但尚未守稳。

|对象|验证与防守|
|---|---|
|[锦江航运](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/600918-601118.json)|回撤8.98%缩至4.98%，末段量比0.57。最高15.42、午收15.18，等放量收复15.27，低于14.51失效。参考15.28、防守14.38、1R为0.90，16.63启动保护，17.08参考减三分之一|
|千方科技002373原窗|首根收7.80，同窗量1.00倍，午收7.93，高于7.69，属暂态突破。低于7.40失效，今日收盘到期，不重开|

我武生物午收23.54，末根量5.38倍仍未越24.59。保护启动后取原线、含费保本和最高完成收盘减2ATR三者最高值，3日无推进复核。

**前期强势股再启动观察**　[启动后跟踪](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/research/relaunch/daily/2026-12-18/223335_101805.json)覆盖109/284只。海能达17日启动，[半日仍一字11.28](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/quotes/002498-002605.json)，无可买证据，至30日核开板后9.09承接。卓翼科技18日启动，最高仅触5.30、午收5.26，至31日降级观察。

## 6. 风险与数据状态

[11:37午间审计](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/noon_checks/2026-12-21/113709880617.json)显示18日160根未复权日线通过，筛选4983、排除239，复用5030条，无待补日线。[当日名录与比较](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/boll/archive/2026-12-18/20261221T113649141334-noon/noon_candidates.json)均5222只，报价源时间均11:30，5213有效、8无成交、603999时点不符，报价验收未通过。快照ready_b，指数2/3。独立核对审计、快照、名录、队列、分钟复核和所用报价分片SHA-256通过，全片计数采用生产者结果，未做全市场公司深研。

**事件与风险日历**　[23日21:30美国三季度GDP第三次估算及11月个人收入与支出](https://www.bea.gov/news/schedule)发布，关注通胀对科技股估值的影响。

## 7. 承接与模型反馈

晚报验北方收盘是否严格高于547.47，方向与退出分判，原预测不重复登记。核千方到期、锦江收盘及量能。[日线模型](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/research/daily_model/readers/20261219T002231354935.json)覆盖早期池38只中的32只，午间早期特征3549只。[反馈](https://github.com/KyoYagamiori/stock-report-data/blob/main/output/research/latest/daily_model_report_feedback.json)截至18日晚仍有1条待验。T+3共16个成熟信号日，60组配对价格代理领先规则0.50个百分点，缺权益、基准及成交成本审计，暂不重训。

本报告不构成投资建议。