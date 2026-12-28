"""Raincloud figure plotting."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.cbook import boxplot_stats
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator, PercentFormatter

from stats_utils import (
    DISEASES,
    SETTINGS,
    check_required_columns,
    normalize_disease,
    normalize_setting,
)

OUTPUT_STEM = "raincloud_performance_drop"
PNG_DPI = 600
MIN_DENSITY_N = 10  # 小样本组（如 ROP、RCT）仅绘制箱线图与散点

DISEASE_TICK_LABELS = (
    "DR",
    "Glaucoma",
    "AMD",
    "Cataract",
    "Ocular\nsurface diseases",
    "ROP",
    "Oculomics",
)
SETTING_TICK_LABELS = {
    "Non-real-world": "Non-real-world",
    "Real-world retrospective": "Real-world\nretrospective",
    "Real-world prospective": "Real-world\nprospective",
    "RCT": "RCT",
}
METRICS = ("abs_drop", "rel_drop_pct")
Y_LABELS = (
    "Absolute performance drop\n(internal − external)",
    "Relative performance drop (%)",
)
TITLES = (
    "A  Absolute drop by disease",
    "B  Relative drop by disease",
    "C  Absolute drop by validation setting",
    "D  Relative drop by validation setting",
)


@dataclass(frozen=True)
class Palette:
    fill: str
    edge: str
    dots: str
    box: str


DISEASE_PALETTE = Palette(fill="#BCA1CE", edge="#9B6DAD", dots="#9B6DAD", box="#39214F")
SETTING_PALETTE = Palette(fill="#627FBB", edge="#004A95", dots="#004A95", box="#103B58")
BOX_MEDIAN_COLOR = "#C6353D"
OVERALL_MEDIAN_COLOR = "#AC2936"

TITLE_PT, LABEL_PT, TICK_PT = 18, 15, 13
DOT_PT = 2.0  # 所有散点统一使用固定直径（排版磅值 pt）

STYLE = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "text.color": "#21212A",
    "axes.labelcolor": "#21212A",
    "axes.edgecolor": "#51515B",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": "#292934",
    "ytick.color": "#292934",
}


def load_raincloud_input(path: str | Path) -> pd.DataFrame:
    """读取脱敏 CSV 或原始 Excel 工作簿为 DataFrame。

    对包含 ``final_is_{rwd,prospective,rct}_external`` 列的原始 Excel 文件，
    按以下优先级推导 ``setting``：
    RCT > Real-world prospective > Real-world retrospective > Non-real-world。
    """
    src = Path(path)
    if src.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(src)
        if all(f"final_is_{f}_external" in df.columns for f in ("rwd", "prospective", "rct")):
            flags: dict[str, pd.Series] = {}
            for field in ("rwd", "prospective", "rct"):
                col = f"final_is_{field}_external"
                values = df[col].astype(str).str.strip().str.lower()
                if not values.isin(["yes", "no"]).all():
                    raise ValueError(f"Unexpected or missing Yes/No values in {col}")
                flags[field] = values.eq("yes")
            df["setting"] = np.select(
                [flags["rct"], flags["rwd"] & flags["prospective"], flags["rwd"]],
                [SETTINGS[3], SETTINGS[2], SETTINGS[1]],
                default=SETTINGS[0],
            )
        if "degradation" in df.columns and "abs_drop" not in df.columns:
            df["abs_drop"] = df["degradation"]
        if "degradation_pct" in df.columns and "rel_drop" not in df.columns:
            df["rel_drop"] = df["degradation_pct"]
        return df
    return pd.read_csv(src)


def prepare_raincloud_data(
    paired_df: pd.DataFrame,
    *,
    recalculate: bool = False,
    use_recorded: bool = False,
) -> pd.DataFrame:
    """校验并标准化云雨图绘图所需列。

    下降列取值优先级：
    1. ``recalculate=True``：由 ``internal_value`` 与 ``external_value`` 重新计算。
    2. ``use_recorded=True``：优先使用 ``recorded_abs_drop``/``recorded_rel_drop``
       （或原始 ``degradation``/``degradation_pct``）。
    3. 默认：使用 ``abs_drop`` 与 ``rel_drop``（原始 Excel 回退到 ``degradation``/
       ``degradation_pct``）。
    """
    if recalculate and use_recorded:
        raise ValueError("Specify at most one of recalculate=True or use_recorded=True")

    df = paired_df.copy()
    if recalculate:
        check_required_columns(df, ["internal_value", "external_value"], "raincloud input")
        internal = df["internal_value"].astype(float)
        external = df["external_value"].astype(float)
        df["abs_drop"] = internal - external
        df["rel_drop"] = df["abs_drop"] / internal
    elif use_recorded:
        if "recorded_abs_drop" in df.columns and "recorded_rel_drop" in df.columns:
            df["abs_drop"] = df["recorded_abs_drop"]
            df["rel_drop"] = df["recorded_rel_drop"]
        elif "degradation" in df.columns and "degradation_pct" in df.columns:
            df["abs_drop"] = df["degradation"]
            df["rel_drop"] = df["degradation_pct"]
        else:
            raise ValueError(
                "use_recorded=True requires recorded_abs_drop/recorded_rel_drop "
                "or degradation/degradation_pct columns"
            )
    else:
        if "abs_drop" not in df.columns and "degradation" in df.columns:
            df["abs_drop"] = df["degradation"]
        if "rel_drop" not in df.columns and "degradation_pct" in df.columns:
            df["rel_drop"] = df["degradation_pct"]

    check_required_columns(df, ["disease", "setting", "abs_drop", "rel_drop"], "raincloud input")
    df["disease"] = df["disease"].map(normalize_disease)
    df["setting"] = df["setting"].map(normalize_setting)
    df["abs_drop"] = df["abs_drop"].astype(float)
    df["rel_drop_pct"] = df["rel_drop"].astype(float) * 100.0

    for field, expected in (("disease", DISEASES), ("setting", SETTINGS)):
        missing = set(expected) - set(df[field])
        extra = set(df[field]) - set(expected)
        if missing or extra:
            raise ValueError(
                f"Unexpected or missing {field} group: missing={sorted(missing)}, extra={sorted(extra)}"
            )
    if not np.isfinite(df[list(METRICS)].to_numpy(dtype=float)).all():
        raise ValueError("Missing or non-finite performance drop values in raincloud input")
    return df


def _half_density(
    ax: mpl.axes.Axes,
    values: np.ndarray,
    stats: dict,
    right: float,
    width: float,
    palette: Palette,
) -> None:
    """在 Tukey 须线范围内绘制左侧半小提琴核密度曲线（Silverman 稳健带宽）。"""
    spread = min(float(values.std(ddof=1)), float(stats["iqr"]) / 1.349)
    if len(values) < MIN_DENSITY_N or spread <= 0:
        return
    bandwidth = 0.9 * spread * (len(values) ** -0.2)
    y = np.linspace(stats["whislo"], stats["whishi"], 512)
    z = (y[:, None] - values) / bandwidth
    density = np.exp(-0.5 * z**2).mean(axis=1)
    peak = density.max()
    if peak <= 0:
        return
    ax.fill_betweenx(
        y,
        right - width * density / peak,
        right,
        facecolor=palette.fill,
        edgecolor=palette.edge,
        linewidth=0.72,
        zorder=2,
    )


def _swarm_offsets(y: np.ndarray, spacing: float) -> np.ndarray:
    """按排版磅值（pt）将排序后的散点向右紧凑排列，保持纵坐标完全不变。"""
    offsets = np.zeros_like(y, dtype=float)
    for j in range(len(y)):
        dy = y[j] - y[:j]
        near = dy < spacing
        if not np.any(near):
            continue
        delta = np.sqrt(spacing**2 - dy[near] ** 2)
        left = offsets[:j][near] - delta
        right = offsets[:j][near] + delta
        for k in np.argsort(left):
            if left[k] > offsets[j] + 1e-9:
                break
            offsets[j] = max(offsets[j], right[k])
    return offsets


def _plot_swarm(
    ax: mpl.axes.Axes,
    values: np.ndarray,
    start: float,
    stop: float,
    color: str,
) -> None:
    """以固定 2.0 pt 点径排列全部散点，仅调节水平间距避免重叠。"""
    points_per_x, points_per_y = (
        ax.get_window_extent().size
        * 72.0
        / ax.figure.dpi
        / np.array([np.ptp(ax.get_xlim()), np.ptp(ax.get_ylim())])
    )
    y = values * points_per_y
    x0 = start + (6.5 if len(values) < MIN_DENSITY_N else 3.5) / points_per_x
    room = (stop - x0) * points_per_x

    for spacing in DOT_PT + np.linspace(0.75, 0.15, 13):
        offsets = _swarm_offsets(y, spacing)
        if offsets.max() + DOT_PT / 2 <= room:
            break
    else:
        # 仅在极度拥挤的合成数据集中启用水平压缩兜底
        offsets = _swarm_offsets(y, DOT_PT + 0.1)
        if offsets.max() > 0:
            offsets = offsets * max(room - DOT_PT / 2, 0.0) / offsets.max()

    ax.scatter(
        x0 + offsets / points_per_x,
        values,
        s=DOT_PT**2,
        facecolors=color,
        edgecolors="none",
        zorder=5,
    )


def _plot_group(ax: mpl.axes.Axes, index: int, values: np.ndarray, *, by_setting: bool) -> None:
    """绘制单个分组的半核密度曲线、箱线图与散点群。"""
    palette = SETTING_PALETTE if by_setting else DISEASE_PALETTE
    stats = boxplot_stats(values, whis=1.5)[0]

    # 固定水平锚点位置，为高密度的 DR 组预留更宽的散点空间
    if by_setting:
        center, stop = index - 0.065, index + 0.47
        box_width, kde_gap, kde_width = 0.106, 0.09, 0.31
    else:
        if index == 0:
            center, stop = -0.38, 0.545
        else:
            center, stop = index - 0.01, index + 0.47
        if len(values) < MIN_DENSITY_N:
            center = index - 0.08
        box_width, kde_gap, kde_width = 0.135, 0.113, 0.25

    _half_density(ax, values, stats, center - kde_gap, kde_width, palette)
    line_style = {"color": palette.box, "linewidth": 0.84}
    ax.bxp(
        [stats],
        positions=[center],
        widths=[box_width],
        capwidths=[box_width * 0.6],
        patch_artist=True,
        showfliers=False,  # 异常点已在散点群中完整展示，避免重复绘制
        manage_ticks=False,
        zorder=3,
        boxprops={"facecolor": "white", "edgecolor": palette.box, "linewidth": 0.84},
        whiskerprops=line_style,
        capprops=line_style,
        medianprops={
            "color": BOX_MEDIAN_COLOR,
            "linewidth": 1.75,
            "solid_capstyle": "butt",
        },
    )
    _plot_swarm(ax, values, center + box_width / 2.0, stop, palette.dots)


def build_raincloud_figure(data: pd.DataFrame) -> Figure:
    """先设置坐标轴范围、参考线和图例，再按物理磅值排列散点群。"""
    fig = Figure(figsize=(14, 9.5), dpi=100)
    axes = fig.subplots(2, 2)
    setting_counts = data["setting"].value_counts()

    for panel, ax in enumerate(axes.flat):
        row, col = divmod(panel, 2)
        if row:
            labels = [f"{SETTING_TICK_LABELS[s]}\n(n={int(setting_counts[s])})" for s in SETTINGS]
            ax.set_xticks(range(len(labels)), labels)
            ax.set_xlim(-0.5, len(labels) - 0.5)
        else:
            ax.set_xticks([-0.11, *range(1, len(DISEASE_TICK_LABELS))], DISEASE_TICK_LABELS)
            ax.set_xlim(-0.80, len(DISEASE_TICK_LABELS) - 0.5)

        values = data[METRICS[col]]
        pad = 0.05 * (values.max() - values.min())
        ax.set_ylim(values.min() - pad, values.max() + pad)
        ax.yaxis.set_major_locator(MultipleLocator(20 if col else 0.1))
        if col:
            ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
        ax.set_ylabel(Y_LABELS[col], fontsize=LABEL_PT)
        ax.set_title(TITLES[panel], loc="left", fontsize=TITLE_PT, fontweight="bold", pad=8)
        ax.tick_params(axis="both", labelsize=TICK_PT, length=0, pad=6)
        ax.set_axisbelow(True)
        ax.yaxis.grid(True, linewidth=0.45, color="#E4E4EB")
        ax.axhline(0, color="#858592", linewidth=0.8, zorder=0.7)

        # 分组前先基于全部配对评估计算总体中位数
        median = float(values.median())
        median_label = (f"{median:.2f}%" if col else f"{median:.3f}").replace(".", "·")
        ax.axhline(
            median,
            color=OVERALL_MEDIAN_COLOR,
            linestyle=(0, (5, 3)),
            linewidth=1.12,
            zorder=2.5,
            label=f"Overall median {median_label}",
        )
        ax.legend(
            loc="center right",
            bbox_to_anchor=(1, 0.16),
            frameon=False,
            fontsize=12.5,
            handlelength=2.25,
            handletextpad=0.55,
            borderaxespad=0.18,
        )

    fig.tight_layout(pad=1.05, w_pad=1.5, h_pad=1.35)
    for row, (field, groups) in enumerate((("disease", DISEASES), ("setting", SETTINGS))):
        for col, metric in enumerate(METRICS):
            for index, name in enumerate(groups):
                group_vals = data.loc[data[field] == name, metric].to_numpy(dtype=float)
                _plot_group(axes[row, col], index, np.sort(group_vals), by_setting=bool(row))
    return fig


def plot_raincloud(
    paired_df: pd.DataFrame,
    output_dir: str | Path,
    dpi: int = PNG_DPI,
    recalculate: bool = False,
    use_recorded: bool = False,
    stem: str = OUTPUT_STEM,
) -> tuple[Path, Path]:
    """生成云雨图 PNG 与矢量 PDF 文件并返回输出路径。"""
    data = prepare_raincloud_data(
        paired_df,
        recalculate=recalculate,
        use_recorded=use_recorded,
    )
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    png_path = out / f"{stem}.png"
    pdf_path = out / f"{stem}.pdf"
    with mpl.rc_context(STYLE):
        fig = build_raincloud_figure(data)
        for path in (png_path, pdf_path):
            fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    return png_path, pdf_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Draw raincloud plots of external-validation performance decline."
    )
    parser.add_argument("--input", required=True, type=Path, help="Path to paired.xlsx/.csv or raw Excel workbook.")
    parser.add_argument("--out", required=True, type=Path, help="Output directory for PNG and PDF.")
    parser.add_argument("--dpi", type=int, default=PNG_DPI, help=f"PNG resolution (default: {PNG_DPI}).")
    parser.add_argument("--stem", default=OUTPUT_STEM, help=f"Output filename stem (default: {OUTPUT_STEM}).")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--recalculate", action="store_true", help="Recompute drops from internal_value and external_value.")
    mode.add_argument("--use-recorded", action="store_true", help="Plot recorded_abs_drop/recorded_rel_drop (or degradation/degradation_pct).")
    args = parser.parse_args()

    df = load_raincloud_input(args.input)
    png_path, pdf_path = plot_raincloud(
        df,
        args.out,
        dpi=args.dpi,
        recalculate=args.recalculate,
        use_recorded=args.use_recorded,
        stem=args.stem,
    )
    print(f"Saved: {png_path}")
    print(f"Saved: {pdf_path}")


if __name__ == "__main__":
    main()
