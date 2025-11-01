"""Utility to parse OMNeT++ .sca and .vec result files and visualise them.

This script loads the textual result files produced by OMNeT++, converts
scalars/vectors into pandas ``DataFrame`` objects, and offers a flexible CLI to
filter the data and create Matplotlib figures.
"""
from __future__ import annotations

import argparse
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

try:  # pragma: no cover - import-time dependency validation
    import matplotlib.pyplot as plt
except ModuleNotFoundError as exc:  # pragma: no cover - runtime guard
    raise SystemExit(
        "matplotlib is required. Install it with 'python3 -m pip install matplotlib'."
    ) from exc

try:  # pragma: no cover - import-time dependency validation
    import pandas as pd
except ModuleNotFoundError as exc:  # pragma: no cover - runtime guard
    raise SystemExit("pandas is required. Install it with 'python3 -m pip install pandas'.") from exc


@dataclass
class ScalarRecord:
    module: str
    name: str
    value: float
    attrs: Dict[str, str] = field(default_factory=dict)


@dataclass
class VectorSeries:
    vector_id: int
    module: str
    name: str
    attrs: Dict[str, str] = field(default_factory=dict)
    samples: List[tuple] = field(default_factory=list)


def _shlex_split(line: str) -> List[str]:
    """Split a line using shell-like semantics while keeping OMNeT quoting."""
    try:
        return shlex.split(line, comments=False, posix=True)
    except ValueError:
        # Fallback: treat as whitespace separated tokens.
        return line.split()


def parse_scalar_file(path: Path) -> pd.DataFrame:
    """Parse an OMNeT++ ``.sca`` file into a DataFrame."""
    records: List[ScalarRecord] = []
    last_record: Optional[ScalarRecord] = None
    pending_attrs: Dict[str, str] = {}

    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            tokens = _shlex_split(line)
            if not tokens:
                continue

            keyword = tokens[0]
            if keyword == "attr" and len(tokens) >= 2:
                value = " ".join(tokens[2:]) if len(tokens) > 2 else ""
                value = value.strip("\"")
                target = last_record.attrs if last_record else pending_attrs
                target[tokens[1]] = value
            elif keyword == "scalar" and len(tokens) >= 4:
                module, name = tokens[1], tokens[2]
                try:
                    value = float(tokens[3])
                except ValueError:
                    continue
                attrs = pending_attrs if pending_attrs else {}
                record = ScalarRecord(module=module, name=name, value=value, attrs=attrs.copy())
                records.append(record)
                last_record = record
                pending_attrs.clear()
            else:
                # Unsupported entry types (e.g. statistics) are skipped for now.
                last_record = None
                pending_attrs.clear()

    data = {
        "module": [r.module for r in records],
        "name": [r.name for r in records],
        "value": [r.value for r in records],
        "attrs": [r.attrs for r in records],
    }
    return pd.DataFrame(data)


def parse_vector_file(path: Path) -> pd.DataFrame:
    """Parse an OMNeT++ ``.vec`` file into a DataFrame."""
    vectors: Dict[int, VectorSeries] = {}
    current_vector: Optional[VectorSeries] = None

    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            tokens = _shlex_split(line)
            if not tokens:
                continue

            keyword = tokens[0]
            if keyword == "vector" and len(tokens) >= 4:
                try:
                    vector_id = int(tokens[1])
                except ValueError:
                    continue
                module, name = tokens[2], tokens[3]
                current_vector = VectorSeries(vector_id=vector_id, module=module, name=name)
                vectors[vector_id] = current_vector
            elif keyword == "attr" and len(tokens) >= 2:
                value = " ".join(tokens[2:]) if len(tokens) > 2 else ""
                value = value.strip("\"")
                if current_vector is not None:
                    current_vector.attrs[tokens[1]] = value
            else:
                # Data sample. Format: <vector-id> <time> <value> (optionally more fields).
                parts = line.split()
                if len(parts) < 3:
                    continue
                try:
                    vector_id = int(parts[0])
                    time = float(parts[1])
                    value = float(parts[2])
                except ValueError:
                    continue
                vector = vectors.get(vector_id)
                if vector is None:
                    # Incomplete metadata, skip the sample.
                    continue
                vector.samples.append((time, value))

    rows = []
    for vector in vectors.values():
        for time, value in vector.samples:
            rows.append(
                {
                    "vector_id": vector.vector_id,
                    "module": vector.module,
                    "name": vector.name,
                    "time": time,
                    "value": value,
                    "attrs": vector.attrs,
                }
            )
    return pd.DataFrame(rows)


def _filter_df(
    df: pd.DataFrame,
    module_filter: Optional[str] = None,
    name_filter: Optional[str] = None,
    vector_ids: Optional[Iterable[int]] = None,
) -> pd.DataFrame:
    filtered = df
    if module_filter:
        filtered = filtered[filtered["module"].str.contains(module_filter, regex=True, na=False)]
    if name_filter:
        filtered = filtered[filtered["name"].str.contains(name_filter, regex=True, na=False)]
    if vector_ids is not None and "vector_id" in filtered.columns:
        vector_ids = list(vector_ids)
        filtered = filtered[filtered["vector_id"].isin(vector_ids)]
    return filtered


def _plot_scalars(df: pd.DataFrame, args: argparse.Namespace, title: str) -> plt.Figure:
    df = df.copy()
    df["label"] = df["module"] + ":" + df["name"]
    df = df.sort_values("label")
    fig, ax = plt.subplots(figsize=(max(6, len(df) * 0.6), 4))
    ax.bar(df["label"], df["value"], color=args.color)
    ax.set_title(title)
    ax.set_ylabel("Value")
    ax.set_xlabel("Module:Name")
    ax.tick_params(axis="x", rotation=45, labelsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    return fig


def _plot_vectors(df: pd.DataFrame, args: argparse.Namespace, title: str) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7, 4))
    for vector_id, group in df.groupby("vector_id"):
        label = f"{group.iloc[0]['module']}:{group.iloc[0]['name']} (#{vector_id})"
        if args.kind == "scatter":
            ax.scatter(group["time"], group["value"], label=label, s=20)
        else:
            linestyle = "--" if args.kind == "step" else "-"
            drawstyle = "steps-post" if args.kind == "step" else "default"
            ax.plot(group["time"], group["value"], label=label, linestyle=linestyle, drawstyle=drawstyle)
    ax.set_title(title)
    ax.set_xlabel("Simulation time")
    ax.set_ylabel("Value")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    return fig


def _prepare_output_path(base: Optional[Path], source: Path) -> Optional[Path]:
    if base is None:
        return None
    if base.suffix:
        if base.exists() and base.is_dir():
            return base / f"{source.stem}.png"
        return base
    # treat as directory
    base.mkdir(parents=True, exist_ok=True)
    return base / f"{source.stem}.png"


def _describe_dataframe(df: pd.DataFrame) -> str:
    if df.empty:
        return "<no data>"
    lines = [f"rows: {len(df)}"]
    if "value" in df.columns:
        values = df["value"].astype(float)
        lines.append(
            "value stats: min={:.4g} max={:.4g} mean={:.4g} std={:.4g}".format(
                values.min(), values.max(), values.mean(), values.std(ddof=0) if len(values) > 1 else 0.0
            )
        )
    modules = ", ".join(sorted(df["module"].unique()))
    lines.append(f"modules: {modules}")
    names = ", ".join(sorted(df["name"].unique()))
    lines.append(f"names: {names}")
    return " | ".join(lines)


def create_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="Paths to .sca/.vec files or directories containing them")
    parser.add_argument("--filter-module", dest="filter_module", help="Regular expression to match module paths")
    parser.add_argument("--filter-name", dest="filter_name", help="Regular expression to match result names")
    parser.add_argument(
        "--vectors",
        dest="vector_ids",
        nargs="*",
        type=int,
        help="Vector IDs to plot (defaults to all present IDs)",
    )
    parser.add_argument(
        "--kind",
        choices=["line", "scatter", "step"],
        default="line",
        help="Plot style for vector data",
    )
    parser.add_argument("--color", default="#4472C4", help="Color for scalar bar charts")
    parser.add_argument("--output", help="Output file or directory for saved figures")
    parser.add_argument("--dpi", type=int, default=120, help="Resolution for saved figures")
    parser.add_argument("--show", action="store_true", help="Display the plot window instead of saving it")
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print dataframe summaries instead of plotting",
    )
    return parser


def discover_input_files(paths: Iterable[str]) -> List[Path]:
    files: List[Path] = []
    for input_path in paths:
        path = Path(input_path)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.sca")))
            files.extend(sorted(path.rglob("*.vec")))
        elif path.suffix in {".sca", ".vec"}:
            files.append(path)
    return files


def main(argv: Optional[List[str]] = None) -> int:
    parser = create_arg_parser()
    args = parser.parse_args(argv)

    files = discover_input_files(args.paths)
    if not files:
        parser.error("No .sca or .vec files found in the provided paths")

    output_base = Path(args.output) if args.output else None

    for file_path in files:
        if file_path.suffix == ".sca":
            df = parse_scalar_file(file_path)
        else:
            df = parse_vector_file(file_path)
        df = _filter_df(df, args.filter_module, args.filter_name, args.vector_ids)

        if args.summary:
            print(f"Summary for {file_path} -> {_describe_dataframe(df)}")
            continue

        if df.empty:
            print(f"Skipping {file_path}: no data after filtering")
            continue

        title = f"{file_path.name}" if not (args.filter_module or args.filter_name) else f"{file_path.name} (filtered)"
        if file_path.suffix == ".sca":
            fig = _plot_scalars(df, args, title)
        else:
            fig = _plot_vectors(df, args, title)

        if args.show:
            plt.show()
        else:
            output_path = _prepare_output_path(output_base, file_path)
            if output_path is None:
                output_path = file_path.with_suffix(".png")
            fig.savefig(output_path, dpi=args.dpi)
            print(f"Saved plot to {output_path}")
        plt.close(fig)

    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    raise SystemExit(main())
