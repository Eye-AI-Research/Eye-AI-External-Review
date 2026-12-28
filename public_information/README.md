# Public Information | 公开信息

[English](#english) | [中文](#中文)

## English

| File | Contents |
|---|---|
| [searching_strategy.xlsx](searching_strategy.xlsx) | PubMed, Web of Science and Scopus queries, filters and retrieval counts for eight topic groups. |
| [includeList.xlsx](includeList.xlsx) | 2,515 included papers (`ID`, `title`, `DOI`). This is a bibliography, not the analysis table `include.xlsx`. |
| [commercial_ai_benchmark_sources.xlsx](commercial_ai_benchmark_sources.xlsx) | Internal validation benchmark references for 15 records across six commercial AI systems, with disease, metric and source type. |
| [audit_pools.xlsx](sensitivity_analysis/audit_pools.xlsx) | Published audit pool counts and recovery subgroup totals (`stage`, `population_n`) for reproducing the audit sensitivity analysis. |
| [screen_analysis.xlsx](sensitivity_analysis/screen_analysis.xlsx) | 600 audited exclusions (`title`, `doi`, `LLM`, `Human`, `agreement`). |
| [external_identification.xlsx](sensitivity_analysis/external_identification.xlsx) | 457 audited double negatives (`No.`, `Title`, `DOI`, `LLM Classification`, `Human Gold-Standard Label`, `Agreement`). |

The search table (`Sheet1`: `Database`, `Topic`, `Search terms`, `Records retrieved (N)`) covers diabetic retinopathy or diabetic macular edema, age-related macular degeneration, glaucoma with retinal or anterior-segment imaging (two groups), retinopathy of prematurity, ocular surface disease, cataract and oculomics.

The `Commercial AI benchmarks` sheet lists `Title`, `DOI`, `AI system`, `Disease`, `Metric`, `Source type` and `Source reference` for AI-100, EyeWisdom, Medios AI, RetCAD, SELENA+ and VeriSee DR. The included papers, double-negative labels and audit pool counts use `Sheet1`; the screening labels use `screen_analysis`.

## 中文

| 文件 | 内容 |
|---|---|
| [searching_strategy.xlsx](searching_strategy.xlsx) | PubMed、Web of Science、Scopus 三个数据库中八组主题的检索式、限制条件与检出数量。 |
| [includeList.xlsx](includeList.xlsx) | 2,515 篇纳入论文的 `ID`、`title` 和 `DOI`。这是文献清单，不是分析用的 `include.xlsx`。 |
| [commercial_ai_benchmark_sources.xlsx](commercial_ai_benchmark_sources.xlsx) | 六个商业 AI 系统共 15 条内部验证基准来源记录，包含病种、指标及来源类型。 |
| [audit_pools.xlsx](sensitivity_analysis/audit_pools.xlsx) | 审计敏感性分析所需的总体池规模及找回子组汇总计数（`stage`、`population_n`）。 |
| [screen_analysis.xlsx](sensitivity_analysis/screen_analysis.xlsx) | 初筛排除池中抽查的 600 篇论文，包含标题、DOI、模型与人工判断及一致性。 |
| [external_identification.xlsx](sensitivity_analysis/external_identification.xlsx) | 双阴性池中抽查的 457 篇论文，包含序号、标题、DOI、模型与人工判断及一致性。 |

检索表（`Sheet1`）含 `Database`、`Topic`、`Search terms`、`Records retrieved (N)` 四列。八组主题为糖尿病视网膜病变或糖尿病黄斑水肿、年龄相关性黄斑变性、青光眼视网膜影像、青光眼眼前节影像、早产儿视网膜病变、眼表疾病、白内障和眼组学。

`Commercial AI benchmarks` 工作表包含 `Title`、`DOI`、`AI system`、`Disease`、`Metric`、`Source type` 和 `Source reference`，涉及 AI-100、EyeWisdom、Medios AI、RetCAD、SELENA+、VeriSee DR。纳入清单、双阴性标签和审计汇总表使用 `Sheet1`，初筛标签使用 `screen_analysis`。
