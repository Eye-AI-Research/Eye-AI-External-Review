"""Sensitivity analysis for auditing."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

from stats_utils import count_ge, fmt_count_pct, fmt_median_iqr, q7, read_table, rhu, study_ids

DRAWS = 200_000
SEED = 42

AUDIT_PARAM_ORDER = (
    "excluded_pop",
    "prescreen_n",
    "prescreen_reinstated",
    "prescreen_ext",
    "prescreen_drop_comp",
    "dual_neg_pop",
    "dual_neg_n",
    "dual_neg_missed",
    "dual_neg_drop",
    "included_studies",
)


@dataclass
class AuditCounts:
    """从输入表格解析得到的审计计数及逐字段数据来源。"""

    excluded_pop: int
    prescreen_n: int
    prescreen_reinstated: int
    prescreen_ext: int
    dual_neg_pop: int
    dual_neg_n: int
    dual_neg_missed: int
    dual_neg_drop: int
    included_studies: int
    sources: dict[str, str] = field(default_factory=dict)
    prescreen_drop_comp: int | None = None

    def to_provenance_df(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "parameter": key,
                    "value": int(getattr(self, key)),
                    "source": self.sources.get(key, "explicit_input"),
                }
                for key in AUDIT_PARAM_ORDER
                if getattr(self, key) is not None
            ]
        )


def _parse_binary_flag(series: pd.Series, column_name: str, file_name: str) -> pd.Series:
    """解析 0/1 或 Yes/No 形式的亚组二元标记列。"""
    out = []
    for raw in series:
        s = str(raw).strip().lower()
        if s in {"1", "1.0", "yes", "true", "y"}:
            out.append(True)
        elif s in {"0", "0.0", "no", "false", "n", "", "nan", "none"}:
            out.append(False)
        else:
            raise ValueError(
                f"Unexpected value {raw!r} in {file_name}.{column_name} (expected 0/1 or Yes/No)"
            )
    return pd.Series(out, index=series.index, dtype=bool)


def _audit_keys(df: pd.DataFrame, name: str) -> pd.Series:
    if "study_id" in df:
        return study_ids(df, name)
    # Public labels predate study_id. Never merge different DOIs by title.
    cols = {str(c).lower(): c for c in df.columns}
    if "doi" not in cols:
        raise ValueError(f"{name} requires study_id or DOI")
    doi = (df[cols["doi"]].astype("string").str.strip().str.lower()
           .str.replace(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", regex=True))
    missing = ~doi.str.match(r"^10\.\d+/\S+$", na=False)
    if missing.any():
        if "title" not in cols:
            raise ValueError(f"Missing paper identifier in {name}")
        title = df[cols["title"]].astype("string").fillna("").str.strip().str.casefold()
        if (missing & (title.eq("") | title.duplicated(keep=False))).any():
            raise ValueError(f"Ambiguous paper without DOI in {name}; supply study_id")
        doi = doi.mask(missing, "title:" + title)
    return doi


def read_audit_table(
    folder: Path,
    stem: str,
    model_col: str,
    human_col: str,
    *,
    optional_ext_col: str | None = None,
    optional_drop_col: str | None = None,
) -> dict[str, object]:
    """Count each paper once per audit stage, even with multiple evaluations."""
    df, name = read_table(folder, stem)

    for col in (model_col, human_col):
        if col not in df.columns:
            raise ValueError(f"Missing required column {col!r} in {name}")

    df = df.dropna(subset=[model_col, human_col], how="all")
    if df.empty:
        raise ValueError(f"Audit table {name} contains no non-empty rows")

    model_vals = df[model_col].astype(str).str.strip().str.lower()
    human_vals = df[human_col].astype(str).str.strip().str.lower()
    if not model_vals.eq("no").all():
        raise ValueError(f"Unexpected non-'No' model prediction in {name}.{model_col}")
    if not human_vals.isin(["yes", "no"]).all():
        raise ValueError(f"Unexpected human label value in {name}.{human_col}")

    keys = _audit_keys(df, name)
    if human_vals.groupby(keys).nunique().gt(1).any():
        raise ValueError(f"Conflicting human labels for the same paper in {name}")
    positive = human_vals.eq("yes").groupby(keys).any()
    result: dict[str, object] = {
        "file_name": name,
        "audited": len(positive),
        "missed": int(positive.sum()),
        "missed_ids": set(positive[positive].index) if "study_id" in df else None,
        "ext_val": None,
        "drop_comp": None,
    }
    for col, field_name in ((optional_ext_col, "ext_val"), (optional_drop_col, "drop_comp")):
        if col and col in df:
            if df.loc[human_vals.eq("yes"), col].isna().any():
                raise ValueError(f"Missing {col} for a human-positive paper in {name}")
            flag = _parse_binary_flag(df[col], col, name).groupby(keys).any()
            result[field_name] = int((positive & flag).sum())
    return result


def read_audit_pools(path: str | Path) -> dict[str, int]:
    """从 ``audit_pools.{xlsx,csv}``（列：stage,population_n）读取上游筛选总体池规模。"""
    p = Path(path)
    df, src_name = read_table(p)
    df = df.dropna(how="all")
    for col in ("stage", "population_n"):
        if col not in df.columns:
            raise ValueError(f"Missing required column {col!r} in {src_name}")
    allowed = {
        "prescreen_excluded": "excluded_pop",
        "dual_negative": "dual_neg_pop",
        "included_studies": "included_studies",
        "prescreen_ext_val": "prescreen_ext",
        "prescreen_drop_comp": "prescreen_drop_comp",
        "dual_neg_drop_comp": "dual_neg_drop",
    }
    pools: dict[str, int] = {}
    for _, row in df.iterrows():
        stage = str(row["stage"]).strip().lower()
        if not stage:
            continue
        if stage in allowed:
            if allowed[stage] in pools:
                raise ValueError(f"Duplicate stage {stage!r} in {src_name}")
            val = float(row["population_n"])
            if not val.is_integer() or val < 0:
                raise ValueError(f"Expected a nonnegative paper count for {stage!r} in {src_name}")
            pools[allowed[stage]] = int(val)
    return pools


def _validate_counts(counts: AuditCounts) -> None:
    if counts.prescreen_n <= 0 or counts.dual_neg_n <= 0:
        raise ValueError("Audited sample sizes must be positive")
    if counts.excluded_pop < counts.prescreen_n:
        raise ValueError(
            f"excluded_pop ({counts.excluded_pop}) cannot be smaller than prescreen_n ({counts.prescreen_n})"
        )
    if counts.dual_neg_pop < counts.dual_neg_n:
        raise ValueError(
            f"dual_neg_pop ({counts.dual_neg_pop}) cannot be smaller than dual_neg_n ({counts.dual_neg_n})"
        )
    if not (0 <= counts.prescreen_ext <= counts.prescreen_reinstated <= counts.prescreen_n):
        raise ValueError(
            f"Invalid pre-screening counts: ext={counts.prescreen_ext}, "
            f"reinstated={counts.prescreen_reinstated}, audited={counts.prescreen_n}"
        )
    if counts.prescreen_drop_comp is not None and not 0 <= counts.prescreen_drop_comp <= counts.prescreen_ext:
        raise ValueError(
            f"Invalid prescreen_drop_comp ({counts.prescreen_drop_comp}) for "
            f"{counts.prescreen_ext} externally validated pre-screening recoveries"
        )
    if not (0 <= counts.dual_neg_drop <= counts.dual_neg_missed <= counts.dual_neg_n):
        raise ValueError(
            f"Invalid dual-negative counts: drop={counts.dual_neg_drop}, "
            f"missed={counts.dual_neg_missed}, audited={counts.dual_neg_n}"
        )


def resolve_audit_counts(
    audit_labels_dir: Path,
    *,
    pools_path: Optional[Path] = None,
    include_df: Optional[pd.DataFrame] = None,
    paired_df: Optional[pd.DataFrame] = None,
) -> tuple[AuditCounts, pd.DataFrame]:
    """严格从输入表格解析全部审计计数（不使用任何硬编码默认值）。"""
    folder = Path(audit_labels_dir)
    if not folder.is_dir():
        raise FileNotFoundError(f"Audit labels directory not found: {folder}")

    if pools_path is not None:
        resolved_pools_path = Path(pools_path)
    elif (folder / "audit_pools.xlsx").exists():
        resolved_pools_path = folder / "audit_pools.xlsx"
    elif (folder / "audit_pools.csv").exists():
        resolved_pools_path = folder / "audit_pools.csv"
    else:
        raise FileNotFoundError(f"Expected audit_pools.xlsx or audit_pools.csv in {folder}")
    pools = read_audit_pools(resolved_pools_path)
    pools_src = resolved_pools_path.name

    ps_info = read_audit_table(
        folder,
        "screen_analysis",
        "LLM",
        "Human",
        optional_ext_col="has_external_validation",
        optional_drop_col="drop_computable",
    )
    dn_info = read_audit_table(
        folder,
        "external_identification",
        "LLM Classification",
        "Human Gold-Standard Label",
        optional_drop_col="drop_computable",
    )

    sources: dict[str, str] = {}

    prescreen_n = int(ps_info["audited"])
    prescreen_reinstated = int(ps_info["missed"])
    sources["prescreen_n"] = str(ps_info["file_name"])
    sources["prescreen_reinstated"] = str(ps_info["file_name"])

    if ps_info["ext_val"] is not None:
        prescreen_ext = int(ps_info["ext_val"])
        sources["prescreen_ext"] = f"{ps_info['file_name']}.has_external_validation"
    elif "prescreen_ext" in pools:
        prescreen_ext = pools["prescreen_ext"]
        sources["prescreen_ext"] = pools_src
    else:
        raise ValueError(
            "Missing pre-screening external-validation count: add 'has_external_validation' column "
            f"to {ps_info['file_name']} or 'prescreen_ext_val' row to {pools_src}."
        )

    prescreen_drop_comp = pools.get("prescreen_drop_comp")
    if ps_info["drop_comp"] is not None:
        prescreen_drop_comp = int(ps_info["drop_comp"])
        sources["prescreen_drop_comp"] = f"{ps_info['file_name']}.drop_computable"
    elif prescreen_drop_comp is not None:
        sources["prescreen_drop_comp"] = pools_src

    dual_neg_n = int(dn_info["audited"])
    dual_neg_missed = int(dn_info["missed"])
    sources["dual_neg_n"] = str(dn_info["file_name"])
    sources["dual_neg_missed"] = str(dn_info["file_name"])

    if dn_info["drop_comp"] is not None:
        dual_neg_drop = int(dn_info["drop_comp"])
        sources["dual_neg_drop"] = f"{dn_info['file_name']}.drop_computable"
    elif "dual_neg_drop" in pools:
        dual_neg_drop = pools["dual_neg_drop"]
        sources["dual_neg_drop"] = pools_src
    elif paired_df is not None and "recovered" in paired_df and dn_info["missed_ids"] is not None:
        ids = study_ids(paired_df, "paired")
        flags = _parse_binary_flag(paired_df["recovered"], "recovered", "paired")
        dual_neg_drop = len(set(ids[flags]).intersection(dn_info["missed_ids"]))
        sources["dual_neg_drop"] = "paired.recovered matched to dual-negative misses by study_id"
    else:
        raise ValueError(
            "Missing drop-computable count: add 'drop_computable' column to "
            f"{dn_info['file_name']}, supply paired.recovered with shared study_id, "
            f"or add 'dual_neg_drop_comp' row to {pools_src}."
        )

    if include_df is not None and "study_id" in include_df.columns:
        included_studies = int(study_ids(include_df, "include").nunique())
        sources["included_studies"] = "include.study_id"
    elif "included_studies" in pools:
        included_studies = pools["included_studies"]
        sources["included_studies"] = pools_src
    else:
        raise ValueError(
            "Missing included_studies count: supply include.xlsx or add "
            f"'included_studies' row to {pools_src}."
        )

    if "excluded_pop" not in pools:
        raise ValueError(f"Missing required stage 'prescreen_excluded' in {pools_src}")
    if "dual_neg_pop" not in pools:
        raise ValueError(f"Missing required stage 'dual_negative' in {pools_src}")
    excluded_pop = pools["excluded_pop"]
    dual_neg_pop = pools["dual_neg_pop"]
    sources["excluded_pop"] = pools_src
    sources["dual_neg_pop"] = pools_src

    counts = AuditCounts(
        excluded_pop=excluded_pop,
        prescreen_n=prescreen_n,
        prescreen_reinstated=prescreen_reinstated,
        prescreen_ext=prescreen_ext,
        prescreen_drop_comp=prescreen_drop_comp,
        dual_neg_pop=dual_neg_pop,
        dual_neg_n=dual_neg_n,
        dual_neg_missed=dual_neg_missed,
        dual_neg_drop=dual_neg_drop,
        included_studies=included_studies,
        sources=sources,
    )
    _validate_counts(counts)

    label_check_df = pd.DataFrame(
        [
            {
                "audit_stage": "Pre-screening (screen_analysis)",
                "source_file": ps_info["file_name"],
                "observed_audited": prescreen_n,
                "observed_missed": prescreen_reinstated,
                "observed_ext_val": prescreen_ext,
                "observed_drop_comp": prescreen_drop_comp,
            },
            {
                "audit_stage": "Dual negative (external_identification)",
                "source_file": dn_info["file_name"],
                "observed_audited": dual_neg_n,
                "observed_missed": dual_neg_missed,
                "observed_ext_val": dual_neg_missed,
                "observed_drop_comp": dual_neg_drop,
            },
        ]
    )
    return counts, label_check_df


def _predict_remaining(
    audited: int,
    hits: int,
    remaining: int,
    rng: np.random.Generator,
    draws: int = DRAWS,
) -> np.ndarray:
    """在 Jeffreys Beta(0.5, 0.5) 先验下抽样漏判率，并预测未抽查池中的遗漏数量。"""
    p = rng.beta(hits + 0.5, audited - hits + 0.5, size=draws)
    return rng.binomial(remaining, p)


def _interval(draws: np.ndarray) -> tuple[int, int, int]:
    lo, med, hi = np.quantile(draws, [0.025, 0.5, 0.975], method="linear")
    return int(lo), int(med), int(hi)


def compute_audit_rates(counts: AuditCounts) -> pd.DataFrame:
    """计算精确 Clopper-Pearson 漏判率置信区间与有限总体目标样本量。"""
    n0 = float(norm.ppf(0.975) ** 2 * 0.25 / 0.04**2)
    rows = []
    for label, pop, n, hits in (
        ("Pre-screening excluded pool", counts.excluded_pop, counts.prescreen_n, counts.prescreen_reinstated),
        ("Dual-negative external-validation pool", counts.dual_neg_pop, counts.dual_neg_n, counts.dual_neg_missed),
    ):
        ci = binomtest(hits, n).proportion_ci(method="exact")
        fpc_target = n0 / (1.0 + (n0 - 1.0) / pop)
        rows.append(
            {
                "audit_stage": label,
                "population_n": pop,
                "infinite_pop_target_n0": round(n0, 2),
                "finite_pop_target_n": round(fpc_target, 2),
                "audited_n": n,
                "unaudited_n": pop - n,
                "missed_n": hits,
                "rate_pct": round(100.0 * hits / n, 2),
                "ci_low_pct": round(100.0 * ci.low, 2),
                "ci_high_pct": round(100.0 * ci.high, 2),
                "rate_str": f"{rhu(100.0 * hits / n, 2)}% ({rhu(100.0 * ci.low, 2)}%–{rhu(100.0 * ci.high, 2)}%)",
            }
        )
    return pd.DataFrame(rows)


def compute_audit_predictions(
    counts: AuditCounts,
    *,
    draws: int = DRAWS,
    seed: int = SEED,
) -> pd.DataFrame:
    """执行 Jeffreys Beta-Binomial 后验预测蒙特卡洛模拟。"""
    rng = np.random.default_rng(seed)

    addl_eligible = _predict_remaining(
        counts.prescreen_n, counts.prescreen_reinstated, counts.excluded_pop - counts.prescreen_n, rng, draws
    )
    addl_ext_a = _predict_remaining(
        counts.prescreen_n, counts.prescreen_ext, counts.excluded_pop - counts.prescreen_n, rng, draws
    )
    addl_ext_b = _predict_remaining(
        counts.dual_neg_n, counts.dual_neg_missed, counts.dual_neg_pop - counts.dual_neg_n, rng, draws
    )
    addl_drop_b = _predict_remaining(
        counts.dual_neg_n, counts.dual_neg_drop, counts.dual_neg_pop - counts.dual_neg_n, rng, draws
    )

    quantities = {
        "Additional eligible studies (unaudited pre-screening)": addl_eligible,
        "Total eligible studies (included + additional)": counts.included_studies + addl_eligible,
        "Additional external validation studies (pre-screening)": addl_ext_a,
        "Additional external validation studies (dual negative)": addl_ext_b,
        "Additional external validation studies (combined)": addl_ext_a + addl_ext_b,
        "Additional drop-computable studies (dual negative only)": addl_drop_b,
    }
    rows = []
    for name, arr in quantities.items():
        lo, med, hi = _interval(arr)
        rows.append(
            {
                "quantity": name,
                "pi_low_2.5": lo,
                "median": med,
                "pi_high_97.5": hi,
                "summary": f"{med} ({lo}–{hi})",
            }
        )
    return pd.DataFrame(rows)


def compute_recovery_effect(paired_df: pd.DataFrame) -> pd.DataFrame:
    """对比排除审计找回研究后与全部配对评估的绝对性能下降。"""
    if "recovered" not in paired_df.columns:
        raise ValueError("paired table is missing the 'recovered' column")
    abs_col = "abs_drop" if "abs_drop" in paired_df.columns else "recorded_abs_drop"
    ids = study_ids(paired_df, "paired")
    recovered = _parse_binary_flag(paired_df["recovered"], "recovered", "paired")
    recovered = recovered.groupby(ids).transform("any")
    rows = []
    for label, mask in (("Excluding recovered audit studies", ~recovered),
                        ("All paired evaluations", ids.notna())):
        vals = paired_df.loc[mask, abs_col].to_numpy(dtype=float)
        n = len(vals)
        q1, med, q3 = q7(vals)
        n_ge20 = count_ge(vals, 0.20)
        rows.append(
            {
                "group": label,
                "n_evals": n,
                "n_papers": int(ids[mask].nunique()),
                "recovered_included_n": int(ids[mask & recovered].nunique()),
                "abs_median": round(float(med), 4),
                "abs_q1": round(float(q1), 4),
                "abs_q3": round(float(q3), 4),
                "abs_median_iqr": fmt_median_iqr(vals, digits=3, pct=False),
                "abs_ge_020_n": n_ge20,
                "abs_ge_020_pct": round(100.0 * n_ge20 / n, 2) if n else np.nan,
                "abs_ge_020_str": fmt_count_pct(n_ge20, n, digits=1),
            }
        )
    return pd.DataFrame(rows)


def run_audit_sensitivity(
    output_dir: Path,
    audit_labels_dir: Path,
    pools_path: Optional[Path] = None,
    include_df: Optional[pd.DataFrame] = None,
    paired_df: Optional[pd.DataFrame] = None,
    draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, pd.DataFrame]:
    """运行严格表格驱动的审计敏感性分析并写出 CSV 结果文件。"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    counts, label_check_df = resolve_audit_counts(
        audit_labels_dir=audit_labels_dir,
        pools_path=pools_path,
        include_df=include_df,
        paired_df=paired_df,
    )
    provenance_df = counts.to_provenance_df()
    rates_df = compute_audit_rates(counts)
    preds_df = compute_audit_predictions(counts, draws=draws, seed=seed)

    provenance_df.to_csv(out / "audit_inputs_provenance.csv", index=False)
    label_check_df.to_csv(out / "audit_label_check.csv", index=False)
    rates_df.to_csv(out / "audit_rates.csv", index=False)
    preds_df.to_csv(out / "audit_sensitivity_summary.csv", index=False)

    results: dict[str, pd.DataFrame] = {
        "provenance": provenance_df,
        "label_check": label_check_df,
        "rates": rates_df,
        "predictions": preds_df,
    }
    if paired_df is not None and "recovered" in paired_df.columns:
        rec_df = compute_recovery_effect(paired_df)
        rec_df.to_csv(out / "audit_recovery_effect.csv", index=False)
        results["recovery_effect"] = rec_df
    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run strictly table-driven audit sensitivity analysis."
    )
    parser.add_argument(
        "--audit-labels",
        required=True,
        type=Path,
        help="Directory containing screen_analysis, external_identification, and audit_pools.",
    )
    parser.add_argument("--pools", type=Path, default=None, help="Optional explicit path to audit_pools.xlsx/.csv.")
    parser.add_argument("--include", type=Path, default=None, help="Optional path to include.xlsx/.csv (for included_studies count).")
    parser.add_argument("--paired", type=Path, default=None, help="Optional path to paired.xlsx/.csv (for recovered impact & drop_computable).")
    parser.add_argument("--out", required=True, type=Path, help="Output directory.")
    parser.add_argument("--draws", type=int, default=DRAWS, help=f"Monte Carlo draws (default: {DRAWS}).")
    parser.add_argument("--seed", type=int, default=SEED, help=f"RNG seed (default: {SEED}).")
    args = parser.parse_args()

    include_df = read_table(args.include)[0] if args.include is not None else None
    paired_df = read_table(args.paired)[0] if args.paired is not None else None
    run_audit_sensitivity(
        args.out,
        audit_labels_dir=args.audit_labels,
        pools_path=args.pools,
        include_df=include_df,
        paired_df=paired_df,
        draws=args.draws,
        seed=args.seed,
    )
    print(f"Audit sensitivity outputs written to: {args.out}")


if __name__ == "__main__":
    main()
