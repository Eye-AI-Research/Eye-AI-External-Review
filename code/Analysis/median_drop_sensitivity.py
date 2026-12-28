"""Median decline sensitivity analysis."""

from __future__ import annotations

from pathlib import Path
import re

import numpy as np
import pandas as pd

from stats_utils import DISEASES, check_required_columns, fmt_median_iqr, normalize_disease, q7

_TAG_RE = re.compile(r"\(([^)]*)\)")
_INT_RE = re.compile(r"int\s*=\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)", re.IGNORECASE)
_TASK_RE = re.compile(r"\b(T\d+)\b", re.IGNORECASE)


def parse_cohort_drops(
    drop_str: object,
    default_internal: float,
) -> tuple[list[float], list[float]]:
    """将各外部队列的下降明细字符串解析为绝对下降和相对下降列表。

    支持如下格式：
    - 'D1:0.0141; D2:0.0409'
    - 'D1(T1,int=0.842):0.0160; D2(T1):0.0360; D7(T2,int=0.906):0.1730'
    - 'D1:0.05; D2:NR'（跳过 NR 与空白项）
    """
    text = str(drop_str).strip() if drop_str is not None else ""
    if not text or text.lower() in {"nan", "none", "nr"}:
        return [], []

    task_internals: dict[str, float] = {}
    abs_drops: list[float] = []
    rel_drops: list[float] = []

    for token in text.split(";"):
        part = token.strip()
        if not part or ":" not in part:
            continue
        header, value_str = part.split(":", 1)
        val_clean = value_str.strip()
        if not val_clean or val_clean.upper() in {"NR", "NA", "N/A", "-", "NAN"}:
            continue
        drop_val = float(val_clean)

        tag_match = _TAG_RE.search(header)
        base_internal = float(default_internal)
        if tag_match:
            tag = tag_match.group(1)
            task_m = _TASK_RE.search(tag)
            int_m = _INT_RE.search(tag)
            task_key = task_m.group(1).upper() if task_m else None
            if int_m:
                parsed_int = float(int_m.group(1))
                base_internal = parsed_int
                if task_key:
                    task_internals[task_key] = parsed_int
            elif task_key and task_key in task_internals:
                base_internal = task_internals[task_key]

        abs_drops.append(drop_val)
        if np.isfinite(base_internal) and base_internal != 0:
            rel_drops.append(drop_val / base_internal)
    return abs_drops, rel_drops


def compute_median_vs_max_drop(paired_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """对比主分析最大下降与跨外部队列中位下降。"""
    required = [
        "disease",
        "external_cohort_count",
        "internal_value",
        "external_value",
        "abs_drop",
        "rel_drop",
        "cohort_drops_abs",
    ]
    check_required_columns(paired_df, required, "paired.xlsx")
    df = paired_df.copy()
    df["disease"] = df["disease"].map(normalize_disease)

    # 同时核查绝对下降与相对下降的原表记录值与公式派生值差异
    derived_abs = df["internal_value"].astype(float) - df["external_value"].astype(float)
    derived_rel = derived_abs / df["internal_value"].astype(float)
    rec_abs = df["recorded_abs_drop"].astype(float) if "recorded_abs_drop" in df.columns else df["abs_drop"].astype(float)
    rec_rel = df["recorded_rel_drop"].astype(float) if "recorded_rel_drop" in df.columns else df["rel_drop"].astype(float)
    abs_diff = rec_abs - derived_abs
    rel_diff = rec_rel - derived_rel
    check_mask = (abs_diff.abs() > 1e-6) | (rel_diff.abs() > 1e-6)
    check_cols = [c for c in ("eval_id", "study_id", "disease", "internal_value", "external_value") if c in df.columns]
    check_df = df.loc[check_mask, check_cols].copy()
    check_df["recorded_abs_drop"] = rec_abs.loc[check_mask].round(6)
    check_df["derived_abs_drop"] = derived_abs.loc[check_mask].round(6)
    check_df["abs_diff"] = abs_diff.loc[check_mask].round(6)
    check_df["recorded_rel_drop"] = rec_rel.loc[check_mask].round(6)
    check_df["derived_rel_drop"] = derived_rel.loc[check_mask].round(6)
    check_df["rel_diff"] = rel_diff.loc[check_mask].round(6)

    # 解析每个队列的下降明细并计算中位下降
    med_abs_list = []
    med_rel_list = []
    n_parsed_list = []
    for _, row in df.iterrows():
        c_abs, c_rel = parse_cohort_drops(row["cohort_drops_abs"], float(row["internal_value"]))
        if c_abs:
            med_abs_list.append(float(np.median(c_abs)))
            med_rel_list.append(float(np.median(c_rel)) if c_rel else np.nan)
            n_parsed_list.append(len(c_abs))
        else:
            med_abs_list.append(float(row["abs_drop"]))
            med_rel_list.append(float(row["rel_drop"]))
            n_parsed_list.append(0)
    df["cohort_median_abs"] = med_abs_list
    df["cohort_median_rel"] = med_rel_list
    df["parsed_cohort_drops_n"] = n_parsed_list
    # 有已提取队列数时优先按其分层
    cohort_n_eff = np.where(df["parsed_cohort_drops_n"] > 0, df["parsed_cohort_drops_n"], df["external_cohort_count"].astype(int))
    df["cohort_count_effective"] = cohort_n_eff

    groups = [
        ("All evaluations", df),
        ("One cohort", df.loc[df["cohort_count_effective"] == 1]),
        ("Two or more cohorts", df.loc[df["cohort_count_effective"] >= 2]),
    ]
    for disease in DISEASES:
        groups.append((disease, df.loc[df["disease"] == disease]))

    rows = []
    for label, sub in groups:
        max_a = sub["abs_drop"].to_numpy(dtype=float)
        med_a = sub["cohort_median_abs"].to_numpy(dtype=float)
        max_r = sub["rel_drop"].to_numpy(dtype=float)
        med_r = sub["cohort_median_rel"].to_numpy(dtype=float)
        rows.append(
            {
                "evaluation_group": label,
                "n": int(len(sub)),
                "max_abs_median": round(float(q7(max_a, [0.5])[0]), 6) if len(sub) else np.nan,
                "max_abs_median_iqr": fmt_median_iqr(max_a, digits=3, pct=False),
                "cohort_med_abs_median": round(float(q7(med_a, [0.5])[0]), 6) if len(sub) else np.nan,
                "cohort_med_abs_median_iqr": fmt_median_iqr(med_a, digits=3, pct=False),
                "max_rel_median_iqr": fmt_median_iqr(max_r, digits=2, pct=True),
                "cohort_med_rel_median_iqr": fmt_median_iqr(med_r, digits=2, pct=True),
            }
        )
    return pd.DataFrame(rows), check_df


def run_median_drop_sensitivity(paired_df: pd.DataFrame, output_dir: Path) -> dict[str, pd.DataFrame]:
    """生成跨队列中位下降对比表及原表记录值与派生值差异核查报告。"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    df = paired_df.copy()
    if "abs_drop" not in df.columns and "recorded_abs_drop" in df.columns:
        df["abs_drop"] = df["recorded_abs_drop"]
    if "rel_drop" not in df.columns and "recorded_rel_drop" in df.columns:
        df["rel_drop"] = df["recorded_rel_drop"]
    median_vs_max_df, check_df = compute_median_vs_max_drop(df)
    median_vs_max_df.to_csv(out / "cohort_median_vs_max_drop.csv", index=False)
    check_df.to_csv(out / "recorded_vs_derived_drop_check.csv", index=False)
    return {"median_vs_max": median_vs_max_df, "recorded_vs_derived_check": check_df}
