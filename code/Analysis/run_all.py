"""Run external-validation decline analyses."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from audit_sensitivity import DRAWS, SEED, run_audit_sensitivity
from median_drop_sensitivity import run_median_drop_sensitivity
from plot_raincloud import plot_raincloud
from subgroup_declines import run_subgroup_declines
from temporal_trends import BOOTSTRAPS, PERMUTATIONS, run_temporal_trends
from stats_utils import check_required_columns, read_table, study_ids

CODE_DIR = Path(__file__).resolve().parent
EXAMPLE_DIR = CODE_DIR / "example"


def _load_dataset(data_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    include_df, _ = read_table(data_dir, "include")
    external_df, _ = read_table(data_dir, "external")
    paired_df, _ = read_table(data_dir, "paired")
    for name, frame in (("external", external_df), ("paired", paired_df)):
        check_required_columns(frame, ["eval_id", "year", "disease"], name)
        frame["study_id"] = study_ids(frame, name)
        frame["eval_id"] = frame["eval_id"].astype("string").str.strip()
        if frame["eval_id"].fillna("").eq("").any() or frame["eval_id"].duplicated().any():
            raise ValueError(f"Missing or duplicate eval_id in {name}")
    keys = ["eval_id", "study_id", "year", "disease"]
    matches = paired_df[keys].merge(external_df[keys], how="left", indicator=True)
    if not matches["_merge"].eq("both").all():
        raise ValueError("Every paired evaluation must match an external evaluation by ID, paper, year and disease")
    return include_df, external_df, paired_df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run audit sensitivity, raincloud plots, subgroup summaries, temporal trends, and median-drop sensitivity."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--audit-only", action="store_true", help="Run audit sensitivity analysis only.")
    mode.add_argument("--example", action="store_true", help="Run the full pipeline on synthetic example tables.")
    mode.add_argument("--demo", dest="example", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--data", type=Path, help="Directory containing anonymized include.xlsx, external.xlsx, paired.xlsx (or .csv).")

    parser.add_argument("--audit-labels", type=Path, default=None, help="Folder with audit label tables (required for --audit-only; auto-detected in --example/--data if audit_labels/ exists).")
    parser.add_argument("--audit-pools", type=Path, default=None, help="Optional explicit path to audit_pools.xlsx/.csv (stage,population_n).")
    parser.add_argument("--out", type=Path, default=CODE_DIR / "results", help="Output directory for tables and figures.")
    parser.add_argument("--dpi", type=int, default=600, help="PNG resolution for raincloud plots (default: 600).")
    parser.add_argument("--recalculate", action="store_true", help="Recompute drops from internal_value and external_value.")
    parser.add_argument(
        "--use-recorded-for-plots",
        action="store_true",
        help="Plot recorded_abs_drop/recorded_rel_drop columns when rendering raincloud plots.",
    )
    parser.add_argument("--bootstraps", type=int, default=BOOTSTRAPS, help="Bootstrap draws for temporal Spearman correlations.")
    parser.add_argument("--permutations", type=int, default=PERMUTATIONS, help="Permutations for temporal Spearman correlations.")
    parser.add_argument("--mc-draws", type=int, default=DRAWS, help="Monte Carlo draws for audit sensitivity.")
    parser.add_argument("--seed", type=int, default=SEED, help="RNG seed for audit sensitivity.")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.audit_only:
        if args.audit_labels is None:
            parser.error("--audit-only requires --audit-labels PATH.")
        run_audit_sensitivity(
            out,
            audit_labels_dir=args.audit_labels,
            pools_path=args.audit_pools,
            draws=args.mc_draws,
            seed=args.seed,
        )
        print(f"Audit sensitivity outputs written to: {out}")
        return

    if args.example:
        data_dir = EXAMPLE_DIR
        print(f"Running on synthetic example data: {data_dir}")
    elif args.data is not None:
        data_dir = Path(args.data)
    else:
        parser.error("Specify one of --audit-only, --example, or --data PATH.")

    audit_labels_dir = args.audit_labels
    if audit_labels_dir is None and (data_dir / "audit_labels").is_dir():
        audit_labels_dir = data_dir / "audit_labels"
    if audit_labels_dir is None:
        parser.error(
            "Audit label tables are required. Provide --audit-labels PATH "
            f"or place them in {data_dir / 'audit_labels'}."
        )
    audit_pools_path = args.audit_pools
    if audit_pools_path is None:
        if (data_dir / "audit_pools.xlsx").exists():
            audit_pools_path = data_dir / "audit_pools.xlsx"
        elif (data_dir / "audit_pools.csv").exists():
            audit_pools_path = data_dir / "audit_pools.csv"

    include_df, external_df, paired_df = _load_dataset(data_dir)
    if args.recalculate:
        paired_df = paired_df.copy()
        paired_df["abs_drop"] = paired_df["internal_value"].astype(float) - paired_df["external_value"].astype(float)
        paired_df["rel_drop"] = paired_df["abs_drop"] / paired_df["internal_value"].astype(float)

    run_audit_sensitivity(
        out,
        audit_labels_dir=audit_labels_dir,
        pools_path=audit_pools_path,
        include_df=include_df,
        paired_df=paired_df,
        draws=args.mc_draws,
        seed=args.seed,
    )
    plot_raincloud(
        paired_df,
        out,
        dpi=args.dpi,
        recalculate=args.recalculate,
        use_recorded=args.use_recorded_for_plots,
    )
    run_subgroup_declines(paired_df, out)
    run_temporal_trends(
        include_df,
        external_df,
        paired_df,
        out,
        bootstraps=args.bootstraps,
        permutations=args.permutations,
    )
    run_median_drop_sensitivity(paired_df, out)
    print(f"All outputs written to: {out}")


if __name__ == "__main__":
    main()
