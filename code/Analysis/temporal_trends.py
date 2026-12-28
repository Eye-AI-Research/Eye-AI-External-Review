"""Temporal trend analysis."""

from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
from scipy.special import expit, ndtr

from stats_utils import (
    check_required_columns,
    fmt_count_pct,
    fmt_median_iqr,
    fmt_p,
    q7,
    rhu,
    study_ids,
)

SEED = 20251216
BOOTSTRAPS = 10_000
PERMUTATIONS = 49_999
Z_95 = 1.959963984540054


def _build_article_counts(include_df: pd.DataFrame, external_df: pd.DataFrame) -> pd.DataFrame:
    """将病种级计数汇总为每个总体池内每篇文章一行。"""
    check_required_columns(include_df, ["study_id", "year", "n_evals", "n_ext_evals"], "include.xlsx")
    check_required_columns(
        external_df,
        ["study_id", "year", "external_cohort_count", "is_rwd", "is_prospective", "is_rct"],
        "external.xlsx",
    )
    all_grp = include_df[["study_id", "year", "n_evals", "n_ext_evals"]].rename(
        columns={"n_evals": "evaluations", "n_ext_evals": "external"}
    )
    all_grp["study_id"] = study_ids(include_df, "include")
    if all_grp["study_id"].duplicated().any():
        raise ValueError("Expected one row per study_id in include")
    ext_work = external_df.assign(study_id=study_ids(external_df, "external"))
    years = all_grp.set_index("study_id")["year"]
    if (years.isna().any() or ext_work["year"].isna().any()
            or not ext_work["study_id"].map(years).eq(ext_work["year"]).all()):
        raise ValueError("Unknown study_id or inconsistent year in external vs include")
    ext_work["is_multiple"] = (ext_work["external_cohort_count"].astype(int) >= 2).astype(int)
    ext_work["is_prosp_rwd"] = (
        (ext_work["is_rwd"].astype(int) == 1)
        & (ext_work["is_prospective"].astype(int) == 1)
        & (ext_work["is_rct"].astype(int) == 0)
    ).astype(int)
    ext_grp = (
        ext_work.groupby("study_id", as_index=False)
        .agg(
            year_ext=("year", "first"),
            ext_rows=("study_id", "size"),
            multiple=("is_multiple", "sum"),
            prospective=("is_prosp_rwd", "sum"),
        )
    )
    merged = all_grp.merge(ext_grp, on="study_id", how="left")
    for col in ("ext_rows", "multiple", "prospective"):
        merged[col] = merged[col].fillna(0).astype(int)
    if not merged["external"].eq(merged["ext_rows"]).all() or (merged["external"] > merged["evaluations"]).any():
        raise ValueError("Inconsistent n_ext_evals in include vs external")
    return merged


def _annual_odds_cr1(counts_df: pd.DataFrame, denominator: str, outcome: str) -> tuple[int, int, float, float, float, float]:
    """带 CR1 文章聚类夹心标准误的分组二项 logistic 回归。"""
    sub = counts_df.loc[counts_df[denominator] > 0].copy()
    den = sub[denominator].to_numpy(dtype=float)
    events = sub[outcome].to_numpy(dtype=float)
    years, idx = np.unique(sub["year"].to_numpy(dtype=int), return_inverse=True)
    totals = np.bincount(idx, weights=den)
    successes = np.bincount(idx, weights=events)
    if np.any((successes < 0) | (successes > totals)):
        raise ValueError(f"Invalid annual totals for {outcome}")

    x = np.column_stack([np.ones(len(years)), years - 2020.0])
    beta = np.zeros(2, dtype=float)
    for _ in range(60):
        p = expit(x @ beta)
        info = x.T @ ((totals * p * (1.0 - p))[:, None] * x)
        step = np.linalg.solve(info, x.T @ (successes - totals * p))
        beta += step
        if float(np.max(np.abs(step))) < 1e-12:
            break
    else:
        raise ArithmeticError(f"Logistic regression did not converge for {outcome}")

    p = expit(x @ beta)
    info = x.T @ ((totals * p * (1.0 - p))[:, None] * x)
    scores = (events - den * p[idx])[:, None] * x[idx]
    g = int(len(sub))
    n = int(den.sum())
    if g <= 1 or n <= 2:
        return g, n, float(np.exp(beta[1])), np.nan, np.nan, np.nan
    cr1 = (g / (g - 1.0)) * ((n - 1.0) / (n - 2.0))
    influence = np.linalg.solve(info, scores.T)[1]
    se = float(np.sqrt(cr1 * float(influence @ influence)))
    odds, lo, hi = np.exp(beta[1] + se * np.array([0.0, -Z_95, Z_95]))
    p_val = float(2.0 * ndtr(-abs(beta[1] / se))) if se > 0 else np.nan
    return g, n, float(odds), float(lo), float(hi), p_val


def _frequencies(codes: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    size = int(codes.max()) + 1
    bins = codes + size * np.arange(len(codes))[:, None]
    w = None if weights is None else weights.ravel()
    return np.bincount(bins.ravel(), weights=w, minlength=size * len(codes)).reshape(-1, size)


def _midranks(codes: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    """计算考虑结值（ties）与 bootstrap 权重的中心化单位长度中位秩。"""
    if weights is not None:
        codes = np.broadcast_to(codes, weights.shape)
    counts = _frequencies(codes, weights)
    mid = counts.cumsum(axis=1) - counts / 2.0 - counts.sum(axis=1, keepdims=True) / 2.0
    ranks = np.take_along_axis(mid, codes, axis=1)
    if weights is not None:
        ranks = ranks * np.sqrt(weights)
    length = np.linalg.norm(ranks, axis=1, keepdims=True)
    if np.any(length == 0):
        raise ValueError("Spearman correlation is undefined for a constant vector or resample")
    return ranks / length


def _spearman_clustered(
    pairs_df: pd.DataFrame,
    stream: int,
    bootstraps: int = BOOTSTRAPS,
    permutations: int = PERMUTATIONS,
) -> list[tuple[float, float, float, float]]:
    """计算 Spearman ρ 及其文章聚类 bootstrap 置信区间和置换检验 p 值。"""
    rng = np.random.default_rng([SEED, stream])
    studies, ids = np.unique(pairs_df["study_id"].to_numpy(), return_inverse=True)
    n_studies = len(studies)
    years, abs_codes, rel_codes = (
        np.unique(pairs_df[col].to_numpy(), return_inverse=True)[1].ravel()
        for col in ("year", "abs_drop", "rel_drop")
    )
    article_year = np.empty(n_studies, dtype=int)
    article_year[ids] = years
    if not np.array_equal(article_year[ids], years):
        raise ValueError("Each study must have a single publication year")

    outcomes = np.vstack([abs_codes, rel_codes])
    fixed = _midranks(outcomes)
    rho = fixed @ _midranks(years[None, :])[0]

    boot = np.empty((bootstraps, 2), dtype=float)
    for start in range(0, bootstraps, 256):
        end = min(bootstraps, start + 256)
        batch_len = end - start
        sample = rng.integers(n_studies, size=(batch_len, n_studies))
        bins = sample + n_studies * np.arange(batch_len)[:, None]
        weights = np.bincount(bins.ravel(), minlength=bins.size).reshape(-1, n_studies)[:, ids]
        try:
            x = _midranks(years, weights)
            for j, values in enumerate(outcomes):
                boot[start:end, j] = (x * _midranks(values, weights)).sum(axis=1)
        except ValueError:
            # 处理极小规模合成示例数据中偶发的退化抽样
            for k in range(batch_len):
                w = weights[k : k + 1]
                try:
                    xk = _midranks(years, w)
                    for j, values in enumerate(outcomes):
                        boot[start + k, j] = float((xk * _midranks(values, w)).sum())
                except ValueError:
                    boot[start + k, :] = np.nan

    low, high = np.nanquantile(boot, [0.025, 0.975], axis=0)

    hits = np.zeros(2, dtype=int)
    for start in range(0, permutations, 384):
        size = min(384, permutations - start)
        shuffled = rng.permuted(np.broadcast_to(article_year, (size, n_studies)), axis=1)
        try:
            null = np.einsum("ij,kj->ik", _midranks(shuffled[:, ids]), fixed)
        except ValueError:
            continue
        hits += (np.abs(null) >= np.abs(rho) - 1e-12).sum(axis=0)
    p_vals = (hits + 1.0) / (permutations + 1.0)
    return [(float(r), float(lo), float(hi), float(pv)) for r, lo, hi, pv in zip(rho, low, high, p_vals)]


def compute_annual_counts(counts_df: pd.DataFrame, paired_df: pd.DataFrame) -> pd.DataFrame:
    """汇总 2016–2025 及总体的年度验证实践与配对性能下降。"""
    years = sorted(int(y) for y in counts_df["year"].unique())
    rows = []
    for yr in [*years, "Overall"]:
        c = counts_df if yr == "Overall" else counts_df.loc[counts_df["year"] == yr]
        p = paired_df if yr == "Overall" else paired_df.loc[paired_df["year"] == yr]
        n_all = int(c["evaluations"].sum())
        n_ext = int(c["ext_rows"].sum())
        n_mult = int(c["multiple"].sum())
        n_prosp = int(c["prospective"].sum())
        abs_vals = p["abs_drop"].to_numpy(dtype=float)
        rel_vals = p["rel_drop"].to_numpy(dtype=float)
        rows.append(
            {
                "year": yr,
                "all_evaluations_n": n_all,
                "external_n": n_ext,
                "external_str": fmt_count_pct(n_ext, n_all, digits=1),
                "ge2_cohorts_n": n_mult,
                "ge2_cohorts_str": fmt_count_pct(n_mult, n_ext, digits=1),
                "prospective_rwd_n": n_prosp,
                "prospective_rwd_str": fmt_count_pct(n_prosp, n_ext, digits=1),
                "paired_n": int(len(p)),
                "abs_median_iqr": fmt_median_iqr(abs_vals, digits=3, pct=False),
                "rel_median_iqr": fmt_median_iqr(rel_vals, digits=2, pct=True),
            }
        )
    return pd.DataFrame(rows)


def compute_practice_trends(counts_df: pd.DataFrame, end_year: int = 2025) -> pd.DataFrame:
    """使用带 CR1 文章聚类标准误的分组二项 logit 回归拟合年度趋势。"""
    sub = counts_df.loc[counts_df["year"] <= end_year].copy()
    specs = (
        ("External validation", "evaluations", "external"),
        ("≥2 external cohorts", "ext_rows", "multiple"),
        ("Prospective real-world evaluation", "ext_rows", "prospective"),
    )
    rows = []
    for outcome_label, den_col, out_col in specs:
        g, n, odds, lo, hi, pval = _annual_odds_cr1(sub, den_col, out_col)
        rows.append(
            {
                "period": f"2016–{end_year}",
                "articles_n": g,
                "evaluations_n": n,
                "outcome": outcome_label,
                "or_per_year": round(odds, 6),
                "ci_low": round(lo, 6),
                "ci_high": round(hi, 6),
                "p_value": round(pval, 6),
                "or_str": rhu(odds, 3),
                "ci_str": f"{rhu(lo, 3)} to {rhu(hi, 3)}",
                "p_str": fmt_p(pval),
            }
        )
    return pd.DataFrame(rows)


def compute_decline_correlations(
    paired_df: pd.DataFrame,
    bootstraps: int = BOOTSTRAPS,
    permutations: int = PERMUTATIONS,
) -> pd.DataFrame:
    """计算 2017–2025 的 Spearman ρ 趋势（含剔除 2025 与仅 AUC 敏感性分析）。"""
    specs = (
        (0, 2025, False),
        (1, 2024, False),
        (2, 2025, True),
        (3, 2024, True),
    )
    rows = []
    for stream, end_yr, auc_only in specs:
        sub = paired_df.loc[paired_df["year"] <= end_yr].copy()
        if auc_only:
            sub = sub.loc[sub["metric_group"].eq("AUC")].copy()
        if sub["year"].nunique() < 2 or len(sub) < 3:
            continue
        res = _spearman_clustered(sub, stream=stream, bootstraps=bootstraps, permutations=permutations)
        for outcome_name, (rho, lo, hi, pval) in zip(("Absolute decline", "Relative decline"), res):
            label = f"{outcome_name} (AUC only)" if auc_only else outcome_name
            rows.append(
                {
                    "period": f"2017–{end_yr}",
                    "analysis": "sensitivity" if (end_yr == 2024 or auc_only) else "primary",
                    "articles_n": int(sub["study_id"].nunique()),
                    "evaluations_n": int(len(sub)),
                    "outcome": label,
                    "spearman_rho": round(rho, 6),
                    "ci_low": round(lo, 6),
                    "ci_high": round(hi, 6),
                    "p_value": round(pval, 6),
                    "rho_str": rhu(rho, 3),
                    "ci_str": f"{rhu(lo, 3)} to {rhu(hi, 3)}",
                    "p_str": fmt_p(pval),
                }
            )
    return pd.DataFrame(rows)


def _dynamic_axis_ticks(values: list[float], step: float = 0.05) -> tuple[float, float, list[float]]:
    """计算覆盖全部 Q1/Q3 数值的动态 Y 轴范围与刻度。"""
    vmin = min(0.0, min(values))
    vmax = max(0.05, max(values))
    lo = float(np.floor(vmin / step) * step)
    hi = float(np.ceil((vmax + 0.01) / step) * step)
    if hi - lo < 0.15:
        hi = lo + 0.20
    n_steps = int(round((hi - lo) / step))
    ticks = [round(lo + i * step, 4) for i in range(n_steps + 1)]
    return lo, hi, ticks


def draw_trends_svg(paired_df: pd.DataFrame, output_path: Path) -> Path:
    """输出按发表年份展示绝对性能下降中位数（IQR）的可编辑 SVG 图。
    """
    auc_df = paired_df.loc[paired_df["metric_group"].eq("AUC")]
    panels = [
        (96, "A  All selected metrics", "#146085", paired_df),
        (739, "B  AUC only", "#08796F", auc_df),
    ]
    all_years = sorted(int(y) for y in paired_df["year"].unique())
    min_year, max_year = (min(all_years), max(all_years)) if all_years else (2017, 2025)
    year_span = max(max_year - min_year, 1)

    # 先计算四分位数以确定两个子图共享的动态 Y 轴范围
    panel_stats = []
    y_values = []
    for left, label, colour, sample in panels:
        stats_list = []
        for yr in all_years:
            grp = sample.loc[sample["year"] == yr, "abs_drop"].to_numpy(dtype=float)
            if grp.size == 0:
                continue
            q1, med, q3 = q7(grp, (0.25, 0.5, 0.75))
            stats_list.append((yr, len(grp), float(q1), float(med), float(q3)))
            y_values.extend([float(q1), float(q3)])
        panel_stats.append((left, label, colour, len(sample), stats_list))

    y_min, y_max, ticks = _dynamic_axis_ticks(y_values or [0.0, 0.20], step=0.05)
    plot_top = 135.0
    plot_bottom = 432.0
    plot_height = plot_bottom - plot_top

    def y_px(val: float) -> float:
        return plot_bottom - (val - y_min) / (y_max - y_min) * plot_height

    root = ET.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        width="1340",
        height="585",
        viewBox="0 0 1340 585",
    )
    ET.SubElement(root, "title").text = "Absolute performance decline by publication year"

    def add(tag: str, **attrs) -> ET.Element:
        return ET.SubElement(root, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})

    def text(x, y, val, size=16, colour="#243B4D", bold=False, align="start"):
        el = add(
            "text",
            x=f"{x:.1f}",
            y=f"{y:.1f}",
            font_family="Arial, Helvetica, sans-serif",
            font_size=size,
            font_weight=700 if bold else 400,
            fill=colour,
            text_anchor=align,
        )
        el.text = str(val)

    def line(x1, y1, x2, y2, colour, width=1.0, **attrs):
        add("line", x1=f"{x1:.1f}", y1=f"{y1:.1f}", x2=f"{x2:.1f}", y2=f"{y2:.1f}", stroke=colour, stroke_width=width, **attrs)

    add("rect", x=0, y=0, width=1340, height=585, fill="white")
    text(38, 43, "Absolute performance decline by publication year", 27, bold=True)
    text(39, 73, "Points show medians across disease-level evaluations. Vertical bars show the interquartile range.", 17)

    plot_width = 545.0
    x_pad = 35.0
    x_usable = plot_width - 2 * x_pad

    for left, label, colour, total_n, stats_list in panel_stats:
        text(left - 58, 119, f"{label} (n={total_n})", 20, colour, bold=True)
        # 若包含 2025 年，则为不完整末年添加灰色背景阴影
        if max_year in all_years and max_year == 2025:
            x_last = left + x_pad + ((max_year - min_year) / year_span) * x_usable
            shade_left = max(left, x_last - 30)
            shade_width = min(59, left + plot_width - shade_left)
            add("rect", x=f"{shade_left:.1f}", y=f"{plot_top:.1f}", width=f"{shade_width:.1f}", height=f"{plot_height:.1f}", fill="#F3F5F7")

        for t in ticks:
            yy = y_px(t)
            stroke = "#AABCC7" if abs(t) < 1e-9 else "#D1DCE2"
            line(left, yy, left + plot_width, yy, stroke, 1.3)
            text(left - 10, yy + 5, f"{t:.2f}", 14, align="end")

        pts = []
        for yr, cnt, q1, med, q3 in stats_list:
            xx = left + x_pad + ((yr - min_year) / year_span) * x_usable
            yq1, ymed, yq3 = y_px(q1), y_px(med), y_px(q3)
            text(xx, 457, f"{yr}{'*' if yr == 2025 else ''}", 14, bold=True, align="middle")
            text(xx, 484, cnt, 15, align="middle")
            if pts:
                px_prev, _, pym_prev, _ = pts[-1]
                dash = "5 4" if yr == 2025 else "none"
                line(px_prev, pym_prev, xx, ymed, colour, 2.1, opacity=0.8, stroke_dasharray=dash)
            pts.append((xx, yq1, ymed, yq3))

        text(left - 10, 484, "n", 15, bold=True, align="end")
        for xx, yq1, ymed, yq3 in pts:
            line(xx, yq1, xx, yq3, colour, 1.9)
            line(xx - 6, yq1, xx + 6, yq1, colour, 1.9)
            line(xx - 6, yq3, xx + 6, yq3, colour, 1.9)
            add("circle", cx=f"{xx:.1f}", cy=f"{ymed:.1f}", r=5.8, fill=colour, stroke="white", stroke_width=1.6)

    line(38, 504, 1302, 504, "#B8C9D3")
    text(39, 531, "Absolute decline = internal performance − external performance. Larger values indicate a wider performance gap.")
    text(39, 560, "* Partial final year (2025). Annual counts refer to evaluations. AUC = area under the ROC curve.", 15)

    ET.ElementTree(root).write(output_path, encoding="utf-8", xml_declaration=True)
    return output_path


def run_temporal_trends(
    include_df: pd.DataFrame,
    external_df: pd.DataFrame,
    paired_df: pd.DataFrame,
    output_dir: Path,
    bootstraps: int = BOOTSTRAPS,
    permutations: int = PERMUTATIONS,
) -> dict[str, pd.DataFrame | Path]:
    """生成年度汇总、验证实践趋势、性能下降相关性结果及可编辑 SVG 趋势图。"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pdf = paired_df.copy()
    if "abs_drop" not in pdf.columns and "recorded_abs_drop" in pdf.columns:
        pdf["abs_drop"] = pdf["recorded_abs_drop"]
    if "rel_drop" not in pdf.columns and "recorded_rel_drop" in pdf.columns:
        pdf["rel_drop"] = pdf["recorded_rel_drop"]

    counts = _build_article_counts(include_df, external_df)
    annual_df = compute_annual_counts(counts, pdf)
    practice_df = compute_practice_trends(counts, end_year=2025)
    practice_2024_df = compute_practice_trends(counts, end_year=2024)
    decline_corr_df = compute_decline_correlations(pdf, bootstraps=bootstraps, permutations=permutations)

    annual_df.to_csv(out / "temporal_annual_counts.csv", index=False)
    practice_df.to_csv(out / "temporal_practice_trends.csv", index=False)
    practice_2024_df.to_csv(out / "temporal_practice_trends_2016_2024.csv", index=False)
    decline_corr_df.to_csv(out / "temporal_decline_correlations.csv", index=False)
    svg_path = draw_trends_svg(pdf, out / "temporal_decline_trends.svg")

    return {
        "annual_counts": annual_df,
        "practice_trends": practice_df,
        "practice_trends_2016_2024": practice_2024_df,
        "decline_correlations": decline_corr_df,
        "svg": svg_path,
    }
