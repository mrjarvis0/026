# links.md — Inbox & portals

> Two jobs:
> 1. **Inbox** — new raw URLs the operator drops land here first, unsorted. Then
>    they get triaged into [`apis.md`](apis.md) / [`datasets.md`](datasets.md) /
>    [`mcp.md`](mcp.md) / [`models.md`](models.md) / [`infra.md`](infra.md).
> 2. **Portals / registries** — pages you *browse* to discover many sources/datasets
>    (not a single source themselves).

## Portals & registries (browse to find sources)

| ID | Link | Domain | What it is | Tier | Status |
|----|------|--------|------------|------|--------|
| S008 | [Kaggle — Bitcoin historical (search)](https://www.kaggle.com/datasets?search=bitcoin+historical+data) | crypto | Search page → pick specific BTC datasets (each becomes a `datasets.md` row) | FREE | ⬜ |
| S040 | [Google Cloud Marketplace — datasets](https://console.cloud.google.com/marketplace/browse?filter=solution-type:dataset) | mixed | Browse curated public datasets (finance, blockchain) | FREE* | ⬜ |
| S041 | [AWS Open Data Registry](https://registry.opendata.aws/) | mixed | Registry of thousands of public datasets | FREE | ⬜ |
| S042 | [HuggingFace — finance datasets (search)](https://huggingface.co/datasets?task=text-classification&search=finance) | sentiment | Search page → pick specific finance-sentiment datasets | FREE | ⬜ |
| S117 | [igorbarinov/awesome-bitcoin](https://github.com/igorbarinov/awesome-bitcoin) | onchain | Verified-trusted curated list (CC0, official awesome badge) — Bitcoin-side API/market-data base list | FREE | ⬜ |
| S118 | [lukasmasuch/best-of-crypto](https://github.com/lukasmasuch/best-of-crypto) | mixed | Highly-trusted auto-ranked list (3.1k projects, weekly updated) — broad crypto/open-source discovery | FREE | ⬜ |

## Inbox — unsorted (triage into a type file)

> *(empty — new URLs from the operator land here, then get sorted)*

| Raw URL | Dropped | Notes |
|---------|---------|-------|
| — | — | — |

## Dashboard reference repos (inspiration — not deps)

> Repos we *study* for layout/UX patterns while building the 026 Intelligence Hub.
> Not imported; the actual build stack is the S123–S134 rows in `infra.md` / `mcp.md`.
> Dropped 2026-09-23.

| Repo | What to borrow |
|------|----------------|
| [tradingagents-dashboard (QuocBaoLabs)](https://github.com/QuocBaoLabs/tradingagents-dashboard) | Dashboard for the S122 TradingAgents framework — direct layout reference for our agent tabs |
| [FlowAI — agentic workflow builder](https://github.com/aiudalabs/flowAI) | Visual agent-workflow canvas — pattern for the Agent Network tab |
| [shadcn AI Canvas/Node/Edge/Panel](https://www.shadcn.io/ai/canvas) | React-Flow + shadcn components purpose-built for AI-agent graphs |
| [LangChain Agent Chat UI](https://github.com/langchain-ai/agent-chat-ui) | Chat + trace surface — pattern for operator-io chat/approvals |
| [OpenTerminal](https://github.com/ErTasselli/OpenTerminal) · [OpenTerminalUI](https://github.com/laanito/OpenTerminalUI) | Trading-terminal layout density |
| [shadcn-fintech](https://github.com/abderrahimghazali/shadcn-fintech) · [ShadcnVaults](https://github.com/Aldhanekaa/ShadcnVaults) | Fintech UI blocks on shadcn |
| [threejs-dashboard](https://github.com/opencolin/threejs-dashboard) | 3D dashboard motion/scene reference for R3F work |
| [Refine](https://github.com/refinedev/refine) | Data-driven React admin framework — evaluate only if CRUD/admin views grow |

## Macro publishers read by A006 (2026-12-26)

Public pages and files, no key. Hosts are fixed in `agents/A006_Macro_Econ_Intelligence/sources.py`.

| ID | Source | Gives | Terms |
|----|--------|-------|-------|
| S135 | [Federal Reserve](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) | meeting days, statements | US government, public |
| S136 | [BEA](https://www.bea.gov/news/schedule) | release days of GDP and PCE, results | US government, public |
| S137 | [BLS data interface v1](https://www.bls.gov/developers/) | CPI, jobs, PPI, JOLTS figures | 25 questions a day without a key; www.bls.gov itself refuses programs |
| S138 | [Census indicators](https://www.census.gov/economic-indicators/) | retail sales result | US government, public |
| S139 | [Schedule of Principal Federal Economic Indicators](https://www.whitehouse.gov/wp-content/uploads/2026/10/FY2027-PFEI.pdf) | next year's release days | typed by hand, once a year |
| S140 | [Forex Factory weekly file](https://nfs.faireconomy.media/ff_calendar_thisweek.json) | forecast, last value, hour | unofficial, no published terms for programs; read hourly, internal use, may end any day |
| S141 | [New York Fed](https://www.newyorkfed.org/research/calendars/nationalecon_cal) | release days of this month; the Fed's target range | public |
| S142 | [US economic release calendar](https://huggingface.co/datasets/XOOMAR/us-economic-release-calendar) | the agencies' release days, more than a year ahead | a third party's copy of public-domain schedules |
| S143 | [Kalshi](https://api.elections.kalshi.com/trade-api/v2/markets) | what people pay on CPI, jobs, the Fed, GDP, PCE | open market data, read only, internal use |
| S144 | [Cleveland Fed](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting) | daily nowcast of CPI and PCE | public |
| S145 | [US Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) | yields of 2 and 10 years | US government, public |
| S146 | [ECB](https://data.ecb.europa.eu/) | meeting days, deposit rate, daily currency fixing | free with the source named |
| S147 | [Bank of England](https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates) | meeting days, Bank Rate | public |
| S148 | [Bank of Japan](https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm) | meeting days, guideline rate | public |
| S149 | [Reserve Bank of India](https://www.rbi.org.in/Scripts/Annualpolicy.aspx) | repo rate, next meeting, bond yields, rupee | public; its new website refuses programs and is not read |
| S150 | [MoSPI](https://api.mospi.gov.in/) | India's CPI, industrial production, GDP | government open data |
