[English](#english) | [中文](#中文)

<a id="english"></a>

# Example Data Dictionary

**All data in this directory are synthetic and for illustration only.** The tables show the required columns, allowed values and relationships between files. They contain no real study records, titles, DOIs or PDF identifiers.

For your own analysis, follow this directory structure and use your own data for all six tables, including the audit labels and counts. Keep the tables in a separate directory and run `python run_all.py --data /path/to/your_tables --out /path/to/results`. The scripts accept `.xlsx` (shown here) or `.csv`. Run all commands from `code/Analysis` with Python 3.13.3.

## Files Overview

| File | Rows | Purpose |
|---|---:|---|
| `include.xlsx` | 36 | Included studies — article-level denominator for practice trends and `included_studies` count (includes articles with 0 or ≥1 external evaluations and multi-disease articles) |
| `external.xlsx` | 30 | External-validation evaluations for annual counts and practice trends (linked by `study_id` and `year`) |
| `paired.xlsx` | 28 | Paired evaluations (computable drop) for raincloud plots, subgroup summaries, decline trends, median-drop sensitivity, and recovery comparison |
| [audit_labels/audit_pools.xlsx](audit_labels/audit_pools.xlsx) | 6 | Two pool sizes, the included paper count and three subgroup counts derived from the example labels. |
| `audit_labels/screen_analysis.xlsx` | 10 | Pre-screening audit table (`study_id, LLM, Human, has_external_validation, drop_computable`) |
| `audit_labels/external_identification.xlsx` | 10 | Dual-negative audit table (`study_id, LLM Classification, Human Gold-Standard Label, drop_computable`) |

> **Strictly table-driven audit:** When running `python run_all.py --example`, `audit_sensitivity.py` automatically loads `example/audit_labels/` alongside `example/include.xlsx` and `example/paired.xlsx`, logging each parameter's exact table/column source to `audit_inputs_provenance.csv`.

## Column Schemas & Allowed Values

### `include.xlsx`
| Column | Type / Values | Description |
|---|---|---|
| `study_id` | integer (unique) | Anonymized article identifier (clusters multi-disease evaluations) |
| `year` | integer (`2016`–`2025`) | Publication year (one year per `study_id`) |
| `n_evals` | integer (≥1) | Number of disease-level evaluations in the article |
| `n_ext_evals` | integer (≥0) | Number of evaluations with external validation (matches `external.xlsx`) |

### `external.xlsx`
| Column | Type / Values | Description |
|---|---|---|
| `eval_id` | string | Anonymized external-evaluation ID (e.g., `E0001`) |
| `study_id` | integer | Foreign key to `include.xlsx` |
| `year` | integer (`2016`–`2025`) | Publication year (matches `include.xlsx`) |
| `disease` | `DR`, `Glaucoma`, `AMD`, `Cataract`, `Ocular surface diseases`, `ROP`, `Oculomics` | Disease category |
| `external_cohort_count` | integer (≥1) | Number of external validation cohorts |
| `is_rwd` | `0` or `1` | Real-world validation indicator |
| `is_prospective` | `0` or `1` | Prospective design indicator |
| `is_rct` | `0` or `1` | RCT indicator (prospective RWD = `is_rwd=1 & is_prospective=1 & is_rct=0`) |

### `paired.xlsx`
| Column | Type / Values | Description |
|---|---|---|
| `eval_id` | string | Paired-evaluation ID, matching a subset of `external.xlsx` (e.g., `E0003`) |
| `study_id` | integer | Foreign key to `include.xlsx` |
| `year` | integer (`2017`–`2025`) | Publication year |
| `disease` | 7 categories above | Disease category |
| `setting` | `Non-real-world`, `Real-world retrospective`, `Real-world prospective`, `RCT` | Validation setting hierarchy |
| `external_cohort_count` | integer (≥1) | Number of external validation cohorts |
| `metric_group` | `AUC`, `Accuracy`, `Sensitivity`, `Specificity`, `Other` | Primary performance metric group |
| `task_group` | `Diagnosis/Screening/Classification`, `Prediction/Prognosis` | Clinical task group |
| `region` | `Asia`, `Europe`, `North America`, `South America`, `Africa`, `Oceania` | First-author geographical region |
| `modality_group` | `CFP`, `OCT`, `Slit-lamp imaging`, `Other single modalities`, `Multiple modalities` | Imaging modality group |
| `architecture` | `CNN`, `ViT`, `Hybrid`, `Unclear/Others` | Model architecture group |
| `cohort_setting` | `Community screening`, `Primary care`, `Hospital or eye clinic`, `Research cohort or biobank`, `Mixed settings within cohorts`, `Non-clinical sources`, `Multiple setting categories`, `Unclear` | External cohort clinical setting |
| `internal_value` | float | Internal validation performance |
| `external_value` | float | External validation performance (worst/primary cohort) |
| `abs_drop` | float | Absolute decline (`internal_value − external_value`; negative = higher external performance) |
| `rel_drop` | float | Relative decline as a fraction (`abs_drop / internal_value`) |
| `recorded_abs_drop` *(optional)* | float | Raw recorded absolute drop (used only by `recorded_vs_derived_drop_check.csv` and `--use-recorded`) |
| `recorded_rel_drop` *(optional)* | float | Raw recorded relative drop fraction (used only by `recorded_vs_derived_drop_check.csv` and `--use-recorded`) |
| `cohort_drops_abs` | semicolon-delimited string | Per-cohort drops, e.g., `D1:0.0180; D2:0.0420` or `D1(T1,int=0.842):0.0200; D2(T1):0.0480; D3(T2,int=0.906):0.1730; D4:NR`. The script skips `NR` values. |
| `recovered` | `0` or `1` | A `1` on any evaluation excludes the entire paper from the recovery-excluded group. Performance metrics remain evaluation-level. |

### `audit_labels/`
Count unique `study_id` values within each audit stage. The synthetic label tables illustrate per-paper flags independently of the paired recovery example. For real data, use shared IDs across tables.

- `audit_pools.xlsx`: `stage`, `population_n` (`prescreen_excluded`, `dual_negative`, optional `included_studies`, `prescreen_ext_val`, `prescreen_drop_comp`, `dual_neg_drop_comp`)
- `screen_analysis.xlsx`: `study_id`, `LLM`, `Human`, optional `has_external_validation`, optional `drop_computable`
- `external_identification.xlsx`: `study_id`, `LLM Classification`, `Human Gold-Standard Label`, optional `drop_computable`

## Quick Test Commands

```bash
python run_all.py --example --dpi 150 --out results_example
python audit_sensitivity.py --audit-labels example/audit_labels --include example/include.xlsx --paired example/paired.xlsx --out results_audit
python plot_raincloud.py --input example/paired.xlsx --out results_raincloud --dpi 150
```

---

<a id="中文"></a>

# 示例数据字典

**本目录中的数据均为合成数据，仅用于演示。** 表格展示分析脚本所需的列名、取值范围及表间关联，不包含任何真实研究记录、标题、DOI 或 PDF 标识符。

实际分析时，请参照本目录的结构，用自己的真实数据准备全部六张表，包括审计标签和计数。将这些表放在独立目录中，运行 `python run_all.py --data /path/to/your_tables --out /path/to/results`。脚本支持 `.xlsx`（本示例使用的格式）与 `.csv`。本页命令均在 `code/Analysis` 目录下使用 Python 3.13.3 运行。

## 文件总览

| 文件名 | 行数 | 用途说明 |
|---|---:|---|
| `include.xlsx` | 36 | 纳入研究表：作为实践趋势分析的文章级分母及 `included_studies` 计数来源（含无/有外部验证及多病种文章） |
| `external.xlsx` | 30 | 外部验证评估表：用于年度统计与验证实践趋势（通过 `study_id`、`year` 关联） |
| `paired.xlsx` | 28 | 配对评估表（可计算性能下降）：用于云雨图、亚组汇总、下降趋势、中位下降敏感性及找回影响对比|
| [audit_labels/audit_pools.xlsx](audit_labels/audit_pools.xlsx) | 6 | 两个阶段的总体数、纳入论文数及从示例标签统计的三项找回子组计数。 |
| `audit_labels/screen_analysis.xlsx` | 10 | 预筛审计明细表（`study_id, LLM, Human, has_external_validation, drop_computable`） |
| `audit_labels/external_identification.xlsx` | 10 | 双阴性审计明细表（`study_id, LLM Classification, Human Gold-Standard Label, drop_computable`） |

> **严格表格驱动审计：** `audit_sensitivity.py` 运行 `python run_all.py --example` 时会自动加载 `example/audit_labels/`、`example/include.xlsx` 与 `example/paired.xlsx`，并在 `audit_inputs_provenance.csv` 中记录每个参数的来源表与列名。

## 列名与允许取值

### `include.xlsx`
| 列名 | 类型 / 取值 | 说明 |
|---|---|---|
| `study_id` | 整数（唯一） | 脱敏文章编号（用于聚合多病种评估） |
| `year` | 整数（`2016`–`2025`） | 发表年份（每篇 `study_id` 对应单一发表年份） |
| `n_evals` | 整数（≥1） | 该文章包含的病种级评估数量 |
| `n_ext_evals` | 整数（≥0） | 其中含外部验证的评估数量（与 `external.xlsx` 对应） |

### `external.xlsx`
| 列名 | 类型 / 取值 | 说明 |
|---|---|---|
| `eval_id` | 字符串 | 脱敏外部验证评估编号（如 `E0001`） |
| `study_id` | 整数 | 关联 `include.xlsx` 的外键 |
| `year` | 整数（`2016`–`2025`） | 发表年份（与 `include.xlsx` 一致） |
| `disease` | `DR`, `Glaucoma`, `AMD`, `Cataract`, `Ocular surface diseases`, `ROP`, `Oculomics` | 病种分类 |
| `external_cohort_count` | 整数（≥1） | 外部验证队列数量 |
| `is_rwd` | `0` 或 `1` | 真实世界验证标记 |
| `is_prospective` | `0` 或 `1` | 前瞻性设计标记 |
| `is_rct` | `0` 或 `1` | RCT 标记（前瞻性真实世界定义为 `is_rwd=1 & is_prospective=1 & is_rct=0`） |

### `paired.xlsx`
| 列名 | 类型 / 取值 | 说明 |
|---|---|---|
| `eval_id` | 字符串 | 配对评估编号，与 `external.xlsx` 的子集一致（如 `E0003`） |
| `study_id` | 整数 | 关联 `include.xlsx` 的外键 |
| `year` | 整数（`2017`–`2025`） | 发表年份 |
| `disease` | 同上 7 类 | 病种分类 |
| `setting` | `Non-real-world`, `Real-world retrospective`, `Real-world prospective`, `RCT` | 验证场景分级 |
| `external_cohort_count` | 整数（≥1） | 外部验证队列数量 |
| `metric_group` | `AUC`, `Accuracy`, `Sensitivity`, `Specificity`, `Other` | 主性能指标分类 |
| `task_group` | `Diagnosis/Screening/Classification`, `Prediction/Prognosis` | 临床任务分类 |
| `region` | `Asia`, `Europe`, `North America`, `South America`, `Africa`, `Oceania` | 第一作者所属地区 |
| `modality_group` | `CFP`, `OCT`, `Slit-lamp imaging`, `Other single modalities`, `Multiple modalities` | 影像模态分类 |
| `architecture` | `CNN`, `ViT`, `Hybrid`, `Unclear/Others` | 模型架构分类 |
| `cohort_setting` | `Community screening`, `Primary care`, `Hospital or eye clinic`, `Research cohort or biobank`, `Mixed settings within cohorts`, `Non-clinical sources`, `Multiple setting categories`, `Unclear` | 外部队列临床场景 |
| `internal_value` | 浮点数 | 内部验证性能 |
| `external_value` | 浮点数 | 外部验证性能（最差/主队列） |
| `abs_drop` | 浮点数 | 绝对下降（`internal_value − external_value`；负值表示外部优于内部） |
| `rel_drop` | 浮点数 | 相对下降比例（`abs_drop / internal_value`） |
| `recorded_abs_drop` *（可选）* | 浮点数 | 原表记录绝对下降值（仅用于差异核查表与 `--use-recorded`） |
| `recorded_rel_drop` *（可选）* | 浮点数 | 原表记录相对下降比例（仅用于差异核查表与 `--use-recorded`） |
| `cohort_drops_abs` | 分号分隔字符串 | 各队列下降明细，如 `D1:0.0180; D2:0.0420` 或 `D1(T1,int=0.842):0.0200; D2(T1):0.0480; D3(T2,int=0.906):0.1730; D4:NR`（自动跳过 `NR`） |
| `recovered` | `0` 或 `1` | 任一评估为 `1` 时，排除组剔除该论文的所有评估。性能指标仍按评估计算。 |

### `audit_labels/`
每个审计阶段按 `study_id` 去重统计论文。示例标签表和配对找回示例分别演示各自的标记，真实数据应使用跨表一致的编号。

- `audit_pools.xlsx`：`stage`、`population_n`（含 `prescreen_excluded`、`dual_negative`，可选 `included_studies`、`prescreen_ext_val`、`prescreen_drop_comp`、`dual_neg_drop_comp`）
- `screen_analysis.xlsx`：`study_id`、`LLM`、`Human`（可选 `has_external_validation`、`drop_computable`）
- `external_identification.xlsx`：`study_id`、`LLM Classification`、`Human Gold-Standard Label`（可选 `drop_computable`）

## 快速测试命令

```bash
python run_all.py --example --dpi 150 --out results_example
python audit_sensitivity.py --audit-labels example/audit_labels --include example/include.xlsx --paired example/paired.xlsx --out results_audit
python plot_raincloud.py --input example/paired.xlsx --out results_raincloud --dpi 150
```
