[English](#english) | [中文](#中文)

<a id="english"></a>

# Performance Decline in External Validation

Standalone, anonymized Python scripts for auditing sensitivity analysis, performance-decline raincloud plots, metric/task/subgroup summaries, temporal trend analyses, and cross-cohort median-drop sensitivity analysis in an ophthalmic AI external-validation systematic review.

**The [example tables](example/README.md) contain synthetic data for illustration only.** For a real analysis, follow the example directory structure and column definitions to prepare your own tables, including `audit_labels/`. Keep them outside the repository and pass the parent directory to `--data`. The [public information](../../public_information/README.md) includes real paper titles, DOIs and human labels. The full analysis requires manually curated tables, not raw LLM outputs.

## Repository Layout

```text
.
├── run_all.py                  # Unified CLI runner
├── audit_sensitivity.py        # Table-driven audit rates, Beta-Binomial MC, recovery impact
├── plot_raincloud.py           # 2×2 raincloud plots (PNG + vector PDF)
├── subgroup_declines.py        # Metric, clinical-task, and 4-dimension subgroup summaries
├── temporal_trends.py          # Annual counts, CR1 logit practice trends, Spearman decline trends & SVG
├── median_drop_sensitivity.py  # Primary max drop vs cross-cohort median drop + discrepancy check
├── stats_utils.py              # Shared constants, Excel/CSV loader, Type-7 quantiles, exact half-up rounding
├── requirements.txt
└── example/                    # Compact synthetic example workbooks & bilingual data dictionary
    ├── README.md               # Bilingual column schema & allowed values guide
    ├── include.xlsx            # Included studies (article-level denominator example)
    ├── external.xlsx           # External-validation evaluations example
    ├── paired.xlsx             # Paired evaluations (computable performance drop) example
    └── audit_labels/           # Audit example workbooks
        ├── audit_pools.xlsx
        ├── screen_analysis.xlsx
        └── external_identification.xlsx
```

## Installation

```bash
python -m pip install -r requirements.txt
```

Run all commands on this page from `code/Analysis` using Python 3.13.3. See [requirements](requirements.txt) and [shared table dependencies](../requirements-tables.txt). No API key is needed.

## Quick Start

1. **Run the complete pipeline on the synthetic example data:**
   ```bash
   python run_all.py --example --dpi 150 --out results_example
   ```

2. **Run on your own anonymized tables (`.xlsx` or `.csv`, kept outside the repo):**
   ```bash
   python run_all.py --data /path/to/your_tables --dpi 600 --out /path/to/results
   ```

3. **Run audit sensitivity analysis standalone:**
   ```bash
   python audit_sensitivity.py \
     --audit-labels example/audit_labels \
     --include example/include.xlsx \
     --paired example/paired.xlsx \
     --out results_audit

   # Or via unified CLI:
   python run_all.py --audit-only --audit-labels /path/to/audit_tables --out results_audit
   ```

4. **Run raincloud plotting standalone (anonymized table or raw Excel workbook):**
   ```bash
   python plot_raincloud.py --input example/paired.xlsx --out results_raincloud --dpi 600
   # Plot recorded drop columns (recorded_abs_drop/recorded_rel_drop or degradation/degradation_pct):
   python plot_raincloud.py --input /path/to/paired.xlsx --use-recorded --out results_raincloud --dpi 600
   ```

## Input Table Schema (`.xlsx` or `.csv`)

| File | Required columns |
|---|---|
| `include.xlsx` | `study_id`, `year`, `n_evals`, `n_ext_evals` |
| `external.xlsx` | `eval_id`, `study_id`, `year`, `disease`, `external_cohort_count`, `is_rwd`, `is_prospective`, `is_rct` |
| `paired.xlsx` | `eval_id`, `study_id`, `year`, `disease`, `setting`, `external_cohort_count`, `metric_group`, `task_group`, `region`, `modality_group`, `architecture`, `cohort_setting`, `internal_value`, `external_value`, `abs_drop`, `rel_drop`, `cohort_drops_abs`, `recovered` (optional: `recorded_abs_drop`, `recorded_rel_drop`, used only by `recorded_vs_derived_drop_check.csv` and `--use-recorded`) |
| `audit_labels/audit_pools.xlsx` or `.csv` | `stage`, `population_n` (`prescreen_excluded`, `dual_negative`, optional `included_studies`, `prescreen_ext_val`, `prescreen_drop_comp`, `dual_neg_drop_comp`) |
| `audit_labels/screen_analysis.xlsx` | `study_id`, `LLM`, `Human`, optional `has_external_validation`, optional `drop_computable` |
| `audit_labels/external_identification.xlsx` | `study_id`, `LLM Classification`, `Human Gold-Standard Label`, optional `drop_computable` |

## Paper-level audit

Count each paper once per stage. Model labels must be `No`, and human labels `Yes` or `No`. Use `study_id`; for the published tables without it, the script normalizes DOI and uses a unique title only when DOI is unavailable. Ambiguous identifiers or conflicting human labels require review. One qualifying evaluation is sufficient to flag a paper.

The study's audit pool counts are published in [audit_pools.xlsx](../../public_information/sensitivity_analysis/audit_pools.xlsx) alongside the 600- and 457-paper human reference tables. Reproduce the audit sensitivity analysis directly with:

```bash
python run_all.py --audit-only --audit-labels ../../public_information/sensitivity_analysis --out results_audit
```

To try the workflow on synthetic data instead, pass `--audit-labels example/audit_labels`.

Both population sizes are required. When `include.study_id` is available, the script counts distinct papers to obtain the final inclusion count. Per-paper flags take precedence over the corresponding aggregate counts. If neither source provides `dual_neg_drop_comp`, the script counts only recovered papers in `paired` that match human-positive double negatives by `study_id`. Do not combine synthetic counts with real labels.

`prescreen_drop_comp` records the observed count when the screening labels lack `drop_computable`. Omitting both sources leaves it unknown. Predictions of additional papers with computable declines use only the double-negative pool.

When `paired` is supplied with `recovered`, the exclusion group in `audit_recovery_effect.csv` omits all evaluations of any paper marked `recovered=1` in at least one row. `n_papers` and `recovered_included_n` count unique papers. `n_evals` and performance statistics describe evaluations. The audit-only command without a paired table does not produce this comparison.

## Main Outputs

| Module | Output files |
|---|---|
| `audit_sensitivity.py` | `audit_inputs_provenance.csv`, `audit_label_check.csv`, `audit_rates.csv`, `audit_sensitivity_summary.csv`, `audit_recovery_effect.csv` |
| `plot_raincloud.py` | `raincloud_performance_drop.png`, `raincloud_performance_drop.pdf` |
| `subgroup_declines.py` | `declines_by_metric.csv`, `declines_auc_sensitivity.csv`, `declines_by_task.csv`, `declines_by_subgroup.csv` |
| `temporal_trends.py` | `temporal_annual_counts.csv`, `temporal_practice_trends.csv`, `temporal_practice_trends_2016_2024.csv`, `temporal_decline_correlations.csv`, `temporal_decline_trends.svg` |
| `median_drop_sensitivity.py` | `cohort_median_vs_max_drop.csv`, `recorded_vs_derived_drop_check.csv` |

---

<a id="中文"></a>

# 外部验证性能下降分析代码

本仓库提供一组独立、脱敏的 Python 分析脚本，用于完成眼科 AI 外部验证系统综述中的人工审计敏感性分析、性能下降云雨图绘制、指标/任务/亚组汇总、时间趋势分析以及跨外部队列中位下降敏感性分析。

**[示例目录](example/README.md#中文)中的数据均为合成数据，仅用于演示。** 实际分析时，请参照示例的目录结构和字段说明，用自己的真实数据准备各表（含 `audit_labels/` 子目录），存放在仓库外，并用 `--data` 指定数据根目录。真实论文标题、DOI 和人工标签见[公开信息](../../public_information/README.md#中文)。完整分析需要人工整理的分析表，不能直接使用 LLM 原始输出。

## 目录结构

```text
.
├── run_all.py                  # 统一命令行入口
├── audit_sensitivity.py        # 表格驱动的审计漏判率、Beta-Binomial 模拟及找回影响评估
├── plot_raincloud.py           # 2×2 性能下降云雨图（PNG + 矢量 PDF）
├── subgroup_declines.py        # 按性能指标、临床任务及四维亚组的性能下降汇总
├── temporal_trends.py          # 年度汇总、CR1 logit 实践趋势、Spearman 下降趋势及 SVG 趋势图
├── median_drop_sensitivity.py  # 最大下降（主分析）vs 跨队列中位下降对比及差异核查
├── stats_utils.py              # 共享常量、Excel/CSV 读取、Type-7 分位数与精确四舍五入
├── requirements.txt
└── example/                    # 精简版纯合成示例工作簿与双语字段字典
    ├── README.md               # 中英双语列名说明与取值字典
    ├── include.xlsx            # 纳入研究表（文章级分母示例）
    ├── external.xlsx           # 外部验证评估表示例
    ├── paired.xlsx             # 配对评估表（可计算性能下降）示例
    └── audit_labels/           # 审计示例工作簿
        ├── audit_pools.xlsx
        ├── screen_analysis.xlsx
        └── external_identification.xlsx
```

## 环境安装

```bash
python -m pip install -r requirements.txt
```

本页命令均在 `code/Analysis` 目录下使用 Python 3.13.3 运行。版本见[分析依赖](requirements.txt)和[共用表格依赖](../requirements-tables.txt)。无需 API 密钥。

## 快速开始

1. **使用内置纯合成示例数据运行完整分析流程：**
   ```bash
   python run_all.py --example --dpi 150 --out results_example
   ```

2. **使用自定义脱敏表格运行（支持 `.xlsx` 或 `.csv`，建议放在仓库目录之外）：**
   ```bash
   python run_all.py --data /path/to/your_tables --dpi 600 --out /path/to/results
   ```

3. **单独运行审计敏感性分析：**
   ```bash
   python audit_sensitivity.py \
     --audit-labels example/audit_labels \
     --include example/include.xlsx \
     --paired example/paired.xlsx \
     --out results_audit

   # 或通过统一入口运行：
   python run_all.py --audit-only --audit-labels /path/to/audit_tables --out results_audit
   ```

4. **单独绘制性能下降云雨图（支持脱敏表格或原始 Excel 工作簿）：**
   ```bash
   python plot_raincloud.py --input example/paired.xlsx --out results_raincloud --dpi 600
   # 使用原表记录的下降列（recorded_abs_drop/recorded_rel_drop 或 degradation/degradation_pct）：
   python plot_raincloud.py --input /path/to/paired.xlsx --use-recorded --out results_raincloud --dpi 600
   ```

## 输入表格字段说明（支持 `.xlsx` 或 `.csv`）

| 文件名 | 必选列 |
|---|---|
| `include.xlsx` | `study_id`, `year`, `n_evals`, `n_ext_evals` |
| `external.xlsx` | `eval_id`, `study_id`, `year`, `disease`, `external_cohort_count`, `is_rwd`, `is_prospective`, `is_rct` |
| `paired.xlsx` | `eval_id`, `study_id`, `year`, `disease`, `setting`, `external_cohort_count`, `metric_group`, `task_group`, `region`, `modality_group`, `architecture`, `cohort_setting`, `internal_value`, `external_value`, `abs_drop`, `rel_drop`, `cohort_drops_abs`, `recovered`（可选：`recorded_abs_drop`、`recorded_rel_drop`，仅用于 `recorded_vs_derived_drop_check.csv` 与 `--use-recorded`） |
| `audit_labels/audit_pools.xlsx` 或 `.csv` | `stage`, `population_n`（必含 `prescreen_excluded`、`dual_negative`；可选 `included_studies`、`prescreen_ext_val`、`prescreen_drop_comp`、`dual_neg_drop_comp`） |
| `audit_labels/screen_analysis.xlsx` | `study_id`, `LLM`, `Human`（可选 `has_external_validation`、`drop_computable`） |
| `audit_labels/external_identification.xlsx` | `study_id`, `LLM Classification`, `Human Gold-Standard Label`（可选 `drop_computable`） |



## 论文级审计

每个阶段按论文去重。模型标签应为 `No`，人工标签为 `Yes` 或 `No`。优先使用 `study_id`；公开标签表无此列时，按标准化 DOI 识别，缺少可用 DOI 时才以唯一标题补充。标识有歧义或人工标签冲突时需复核。一篇论文只要有一项评估符合条件，就计入对应子组一次。

真实审计总体计数已公开于 [audit_pools.xlsx](../../public_information/sensitivity_analysis/audit_pools.xlsx)，并与 600 篇及 457 篇人工参考标签同目录存放。可直接运行以下命令复现审计敏感性分析：

```bash
python run_all.py --audit-only --audit-labels ../../public_information/sensitivity_analysis --out results_audit
```

如需使用合成示例数据测试，将 `--audit-labels` 改为 `example/audit_labels`。

两个阶段的抽查前总体数均为必填项。提供 `include.study_id` 时按论文去重确定最终纳入数。找回子组计数优先使用逐篇标签，其次使用汇总表。若均未提供 `dual_neg_drop_comp` 的依据，仅统计与双阴性人工阳性论文通过 `study_id` 匹配的找回配对论文。不要将合成示例总体与真实标签混用。

初筛标签缺少 `drop_computable` 列时，程序从 `prescreen_drop_comp` 读取可配对计算性能下降的论文数。两项来源均缺失时保留为空。预测可计算性能下降的新增论文数时，仅使用双阴性池。

提供含 `recovered` 列的 `paired` 表时，`audit_recovery_effect.csv` 的排除组会剔除任一行标记 `recovered=1` 的论文及其全部评估。`n_papers` 与 `recovered_included_n` 为去重论文数；`n_evals` 和性能指标保留评估单位。单独审计未传入配对表时，不生成该对比文件。

## 主要输出文件

| 模块 | 输出文件 |
|---|---|
| `audit_sensitivity.py` | `audit_inputs_provenance.csv`、`audit_label_check.csv`、`audit_rates.csv`、`audit_sensitivity_summary.csv`、`audit_recovery_effect.csv` |
| `plot_raincloud.py` | `raincloud_performance_drop.png`、`raincloud_performance_drop.pdf` |
| `subgroup_declines.py` | `declines_by_metric.csv`、`declines_auc_sensitivity.csv`、`declines_by_task.csv`、`declines_by_subgroup.csv` |
| `temporal_trends.py` | `temporal_annual_counts.csv`、`temporal_practice_trends.csv`、`temporal_practice_trends_2016_2024.csv`、`temporal_decline_correlations.csv`、`temporal_decline_trends.svg` |
| `median_drop_sensitivity.py` | `cohort_median_vs_max_drop.csv`、`recorded_vs_derived_drop_check.csv` |
