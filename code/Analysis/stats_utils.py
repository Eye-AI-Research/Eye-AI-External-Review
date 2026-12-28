"""Utility functions and shared constants."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

DISEASES = (
    "DR",
    "Glaucoma",
    "AMD",
    "Cataract",
    "Ocular surface diseases",
    "ROP",
    "Oculomics",
)

SETTINGS = (
    "Non-real-world",
    "Real-world retrospective",
    "Real-world prospective",
    "RCT",
)

REGIONS = (
    "Asia",
    "Europe",
    "North America",
    "South America",
    "Africa",
    "Oceania",
)

MODALITIES = (
    "CFP",
    "OCT",
    "Slit-lamp imaging",
    "Other single modalities",
    "Multiple modalities",
)

ARCHITECTURES = (
    "CNN",
    "ViT",
    "Hybrid",
    "Unclear/Others",
)

COHORT_SETTINGS = (
    "Community screening",
    "Primary care",
    "Hospital or eye clinic",
    "Research cohort or biobank",
    "Mixed settings within cohorts",
    "Non-clinical sources",
    "Multiple setting categories",
    "Unclear",
)

METRIC_ORDER = ("AUC", "Accuracy", "Sensitivity", "Specificity", "Other")
TASK_ORDER = ("Diagnosis/Screening/Classification", "Prediction/Prognosis")

_DISEASE_MAP = {
    "dr": "DR",
    "dr&dme": "DR",
    "diabetic retinopathy": "DR",
    "glaucoma": "Glaucoma",
    "amd": "AMD",
    "cataract": "Cataract",
    "ocular surface diseases": "Ocular surface diseases",
    "ocular surface disease": "Ocular surface diseases",
    "rop": "ROP",
    "oculomics": "Oculomics",
}

_SETTING_MAP = {
    "non-real-world": "Non-real-world",
    "non real world": "Non-real-world",
    "real-world retrospective": "Real-world retrospective",
    "retrospective real-world": "Real-world retrospective",
    "real-world prospective": "Real-world prospective",
    "prospective real-world": "Real-world prospective",
    "rct": "RCT",
}


def normalize_disease(value: object) -> str:
    """标准化病种分类标签。"""
    key = str(value).strip().lower()
    if key in _DISEASE_MAP:
        return _DISEASE_MAP[key]
    raise ValueError(f"Unrecognized disease label: {value!r}")


def normalize_setting(value: object) -> str:
    """标准化验证场景标签。"""
    key = str(value).strip().lower()
    if key in _SETTING_MAP:
        return _SETTING_MAP[key]
    raise ValueError(f"Unrecognized validation setting label: {value!r}")


def q7(values: Iterable[float], probs: Iterable[float] = (0.25, 0.5, 0.75)) -> np.ndarray:
    """计算 Type-7 分位数（线性插值，与 R 默认及 NumPy 一致）。"""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return np.full(len(list(probs)), np.nan)
    return np.quantile(arr, list(probs), method="linear")


def rhu(value: float, digits: int = 3) -> str:
    """使用精确四舍五入（ROUND_HALF_UP）与 ASCII 负号格式化浮点数。"""
    if not np.isfinite(value):
        return "—"
    quant = Decimal("1").scaleb(-digits)
    cleaned = round(float(value), 12)
    rounded = Decimal(str(cleaned)).quantize(quant, rounding=ROUND_HALF_UP)
    if rounded == 0:
        rounded = Decimal("0").quantize(quant)
    return format(rounded, "f")


def fmt_median_iqr(values: Iterable[float], digits: int = 3, pct: bool = False) -> str:
    """格式化中位数（Q1–Q3），可选乘以 100 显示为百分比。"""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return "—"
    if pct:
        arr = arr * 100.0
    q1, med, q3 = q7(arr, (0.25, 0.5, 0.75))
    suffix = "%" if pct else ""
    return f"{rhu(med, digits)}{suffix} ({rhu(q1, digits)}{suffix}–{rhu(q3, digits)}{suffix})"


def fmt_count_pct(count: int, total: int, digits: int = 1) -> str:
    """格式化计数与百分比为 n (xx.x%)。"""
    if total <= 0:
        return f"{count} (—)"
    return f"{count} ({rhu(100.0 * count / total, digits)}%)"


def count_ge(values: Iterable[float], threshold: float) -> int:
    """先修约到 12 位小数消除浮点误差，再统计 >= 阈值的数量。"""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    return int((np.round(arr, 12) >= threshold).sum())


def summarize_paired(df: pd.DataFrame, abs_col: str = "abs_drop", rel_col: str = "rel_drop") -> dict[str, object]:
    """汇总单个亚组的绝对下降与相对下降统计量。"""
    abs_vals = df[abs_col].to_numpy(dtype=float)
    rel_vals = df[rel_col].to_numpy(dtype=float)
    n = int(len(df))
    n_abs_ge10 = count_ge(abs_vals, 0.10)
    n_rel_ge10 = count_ge(rel_vals, 0.10)
    q1_a, med_a, q3_a = q7(abs_vals)
    q1_r, med_r, q3_r = q7(rel_vals * 100.0)
    return {
        "n_evals": n,
        "abs_median": round(float(med_a), 6) if np.isfinite(med_a) else np.nan,
        "abs_q1": round(float(q1_a), 6) if np.isfinite(q1_a) else np.nan,
        "abs_q3": round(float(q3_a), 6) if np.isfinite(q3_a) else np.nan,
        "abs_median_iqr": fmt_median_iqr(abs_vals, digits=3, pct=False),
        "abs_ge_010_n": n_abs_ge10,
        "abs_ge_010_pct": round(100.0 * n_abs_ge10 / n, 4) if n else np.nan,
        "abs_ge_010_str": fmt_count_pct(n_abs_ge10, n, digits=1),
        "rel_median_pct": round(float(med_r), 4) if np.isfinite(med_r) else np.nan,
        "rel_q1_pct": round(float(q1_r), 4) if np.isfinite(q1_r) else np.nan,
        "rel_q3_pct": round(float(q3_r), 4) if np.isfinite(q3_r) else np.nan,
        "rel_median_iqr": fmt_median_iqr(rel_vals, digits=2, pct=True),
        "rel_ge_10pct_n": n_rel_ge10,
        "rel_ge_10pct_pct": round(100.0 * n_rel_ge10 / n, 4) if n else np.nan,
        "rel_ge_10pct_str": fmt_count_pct(n_rel_ge10, n, digits=1),
    }


def fmt_p(p: float) -> str:
    """格式化双侧 p 值。"""
    if not np.isfinite(p):
        return "—"
    if p < 0.001:
        return "<0.001"
    return rhu(p, 3)


def study_ids(df: pd.DataFrame, name: str) -> pd.Series:
    check_required_columns(df, ["study_id"], name)
    ids = df["study_id"].astype("string").str.strip()
    if ids.fillna("").eq("").any():
        raise ValueError(f"Missing study_id in {name}")
    return ids


def check_required_columns(df: pd.DataFrame, required: Iterable[str], name: str) -> None:
    """当输入表缺少必选列时抛出明确错误。"""
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s) in {name}: {missing}")


def read_table(path_or_dir: str | Path, stem: str | None = None) -> tuple[pd.DataFrame, str]:
    """读取 Excel（.xlsx/.xls）或 CSV 表格，返回 (DataFrame, 文件名)。

    传入 ``stem`` 时，在目录内优先查找 ``<stem>.xlsx``，其次 ``<stem>.csv``；
    未传入 ``stem`` 时直接按路径扩展名读取。
    """
    base = Path(path_or_dir)
    if stem is None:
        if not base.exists():
            raise FileNotFoundError(f"Table file not found: {base}")
        target = base
    else:
        xlsx_path = base / f"{stem}.xlsx"
        csv_path = base / f"{stem}.csv"
        if xlsx_path.exists():
            target = xlsx_path
        elif csv_path.exists():
            target = csv_path
        else:
            raise FileNotFoundError(f"Expected {xlsx_path.name} or {csv_path.name} in {base}")

    if target.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(target), target.name
    if target.suffix.lower() == ".csv":
        return pd.read_csv(target), target.name
    raise ValueError(f"Unsupported table format: {target.name} (expected .xlsx, .xls, or .csv)")
