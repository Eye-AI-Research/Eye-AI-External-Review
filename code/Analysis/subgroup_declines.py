"""Subgroup decline analysis."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stats_utils import (
    ARCHITECTURES,
    COHORT_SETTINGS,
    METRIC_ORDER,
    MODALITIES,
    REGIONS,
    TASK_ORDER,
    check_required_columns,
    fmt_count_pct,
    summarize_paired,
)


def _table_by_category(
    df: pd.DataFrame,
    column: str,
    categories: tuple[str, ...],
    include_overall: bool = False,
    include_article_counts: bool = False,
    total_for_pct: int | None = None,
) -> pd.DataFrame:
    rows = []
    groups = [*categories, "Overall"] if include_overall else list(categories)
    for cat in groups:
        sub = df if cat == "Overall" else df.loc[df[column] == cat]
        summary = summarize_paired(sub)
        row: dict[str, object] = {column: cat}
        if include_article_counts:
            row["articles_n"] = int(sub["study_id"].nunique())
        if total_for_pct is not None and cat != "Overall":
            row["evals_pct_str"] = fmt_count_pct(int(len(sub)), total_for_pct, digits=2)
        row.update(summary)
        rows.append(row)
    return pd.DataFrame(rows)


def compute_metric_declines(paired_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """按性能指标汇总性能下降，并生成 AUC 与非 AUC 敏感性分析表。"""
    check_required_columns(paired_df, ["metric_group", "abs_drop", "rel_drop"], "paired.xlsx")
    unknown = set(paired_df["metric_group"].dropna()) - set(METRIC_ORDER)
    if unknown:
        raise ValueError(f"Unrecognized metric_group values: {sorted(unknown)}")
    main = _table_by_category(paired_df, "metric_group", METRIC_ORDER, include_overall=True)
    main = main.rename(columns={"metric_group": "performance_metric"})

    is_auc = paired_df["metric_group"].eq("AUC")
    sens_rows = []
    for label, sub in (
        ("AUC", paired_df.loc[is_auc]),
        ("Non-AUC", paired_df.loc[~is_auc]),
        ("Overall", paired_df),
    ):
        row = {"group": label, "articles_n": int(sub["study_id"].nunique())}
        row.update(summarize_paired(sub))
        sens_rows.append(row)
    return main, pd.DataFrame(sens_rows)


def compute_task_declines(paired_df: pd.DataFrame) -> pd.DataFrame:
    """按临床任务汇总性能下降。"""
    check_required_columns(paired_df, ["task_group", "abs_drop", "rel_drop"], "paired.xlsx")
    unknown = set(paired_df["task_group"].dropna()) - set(TASK_ORDER)
    if unknown:
        raise ValueError(f"Unrecognized task_group values: {sorted(unknown)}")
    tbl = _table_by_category(paired_df, "task_group", TASK_ORDER, include_overall=False)
    return tbl.rename(columns={"task_group": "clinical_task"})


def compute_subgroup_declines(paired_df: pd.DataFrame) -> pd.DataFrame:
    """按地区、影像模态、模型架构与外部队列场景四个维度汇总性能下降。"""
    required = [
        "study_id",
        "region",
        "modality_group",
        "architecture",
        "cohort_setting",
        "abs_drop",
        "rel_drop",
    ]
    check_required_columns(paired_df, required, "paired.xlsx")
    total = int(len(paired_df))
    sections = (
        ("Geographical region", "region", REGIONS),
        ("Imaging modality", "modality_group", MODALITIES),
        ("Model architecture", "architecture", ARCHITECTURES),
        ("External cohort setting", "cohort_setting", COHORT_SETTINGS),
    )
    parts = []
    for section_name, col, order in sections:
        unknown = set(paired_df[col].dropna()) - set(order)
        if unknown:
            raise ValueError(f"Unrecognized values in {col}: {sorted(unknown)}")
        part = _table_by_category(
            paired_df,
            col,
            order,
            include_overall=False,
            include_article_counts=True,
            total_for_pct=total,
        ).rename(columns={col: "subgroup"})
        part.insert(0, "dimension", section_name)
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def run_subgroup_declines(paired_df: pd.DataFrame, output_dir: Path) -> dict[str, pd.DataFrame]:
    """生成并保存指标、任务与亚组性能下降的 CSV 输出文件。"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    df = paired_df.copy()
    if "abs_drop" not in df.columns and "recorded_abs_drop" in df.columns:
        df["abs_drop"] = df["recorded_abs_drop"]
    if "rel_drop" not in df.columns and "recorded_rel_drop" in df.columns:
        df["rel_drop"] = df["recorded_rel_drop"]

    metrics_df, auc_sens_df = compute_metric_declines(df)
    tasks_df = compute_task_declines(df)
    subgroups_df = compute_subgroup_declines(df)

    metrics_df.to_csv(out / "declines_by_metric.csv", index=False)
    auc_sens_df.to_csv(out / "declines_auc_sensitivity.csv", index=False)
    tasks_df.to_csv(out / "declines_by_task.csv", index=False)
    subgroups_df.to_csv(out / "declines_by_subgroup.csv", index=False)

    return {
        "metrics": metrics_df,
        "auc_sensitivity": auc_sens_df,
        "tasks": tasks_df,
        "subgroups": subgroups_df,
    }
