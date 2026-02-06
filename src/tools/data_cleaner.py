import io
import json
import os
import textwrap
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


try:
    import seaborn as sns  # type: ignore
    import matplotlib.pyplot as plt  # type: ignore
except Exception:
    sns = None
    plt = None


@dataclass
class CleaningResult:
    cleaned_df: pd.DataFrame
    plan: Dict[str, Any]
    applied_steps: List[str]
    warnings: List[str] = field(default_factory=list)
    summary_md: str = ""
    cleaned_file: Optional[Dict[str, Any]] = None
    matrix_file: Optional[Dict[str, Any]] = None
    visualizations: List[Dict[str, Any]] = field(default_factory=list)


def _get_openai_client():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")
    try:
        from openai import OpenAI
    except Exception as exc:
        raise RuntimeError("openai package is required. Install with `pip install openai`.") from exc
    return OpenAI(api_key=api_key)


def _build_schema_prompt(df: pd.DataFrame) -> str:
    preview = df.head(8)
    info_lines = [
        f"- rows: {len(df)}",
        f"- columns: {', '.join(df.columns.astype(str).tolist())}",
        f"- dtypes: {json.dumps({c: str(t) for c, t in df.dtypes.items()}, ensure_ascii=False)}",
        "- preview:",
        preview.to_string(index=False)
    ]
    return "\n".join(info_lines)


def generate_cleaning_plan(df: pd.DataFrame, instructions: str, model_override: Optional[str] = None) -> Dict[str, Any]:
    """
    Use LLM to produce a constrained JSON cleaning plan.

    Allowed actions:
    - drop_columns: {columns: [col]}
    - rename_columns: {mapping: {old: new}}
    - fillna: {columns: {col: value}}
    - drop_duplicates: {subset: [col]|null, keep: "first"|"last"|"none"}
    - filter_rows: {conditions: [{column, op, value}]}, ops: eq, ne, gt, gte, lt, lte, contains
    - astype: {types: {col: dtype}}
    - sort_rows: {by: [col], ascending: true|false}
    """
    client = _get_openai_client()
    model = model_override or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    schema_prompt = _build_schema_prompt(df)

    system_prompt = textwrap.dedent(
        """You generate safe, minimal data-cleaning plans for pandas DataFrames.
Respond with STRICT JSON only, matching this shape:
{"steps":[{"action":"drop_columns","columns":["colA"]},{"action":"fillna","columns":{"colB":0}},{"action":"filter_rows","conditions":[{"column":"country","op":"eq","value":"Mongolia"}]}]}
Use at most 6 steps. If no changes are needed, return {"steps":[]}.
Supported actions: drop_columns, rename_columns, fillna, drop_duplicates, filter_rows, astype, sort_rows.
Use simple values; avoid code. Never include text outside JSON."""
    )

    user_prompt = f"""User instructions:
{instructions}

Dataset context:
{schema_prompt}

Return JSON only."""

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )

    if not completion.choices:
        return {"steps": []}

    raw = completion.choices[0].message.content or "{}"
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError:
        plan = {"steps": []}

    if not isinstance(plan, dict):
        plan = {"steps": []}

    plan.setdefault("steps", [])
    return plan


def _apply_filter(df: pd.DataFrame, condition: Dict[str, Any]) -> pd.DataFrame:
    col = condition.get("column")
    op = condition.get("op")
    value = condition.get("value")
    if col not in df.columns:
        return df
    if op == "eq":
        return df[df[col] == value]
    if op == "ne":
        return df[df[col] != value]
    if op == "gt":
        return df[df[col] > value]
    if op == "gte":
        return df[df[col] >= value]
    if op == "lt":
        return df[df[col] < value]
    if op == "lte":
        return df[df[col] <= value]
    if op == "contains":
        return df[df[col].astype(str).str.contains(str(value), case=False, na=False)]
    return df


def apply_cleaning_plan(df: pd.DataFrame, plan: Dict[str, Any]) -> Tuple[pd.DataFrame, List[str], List[str]]:
    steps = plan.get("steps", []) if isinstance(plan, dict) else []
    applied: List[str] = []
    warnings: List[str] = []
    clean_df = df.copy()

    for step in steps:
        action = step.get("action")
        try:
            if action == "drop_columns":
                cols = [c for c in step.get("columns", []) if c in clean_df.columns]
                clean_df = clean_df.drop(columns=cols)
                applied.append(f"dropped columns: {cols}")

            elif action == "rename_columns":
                mapping = step.get("mapping", {}) or step.get("columns", {})
                mapping = {k: v for k, v in mapping.items() if k in clean_df.columns}
                clean_df = clean_df.rename(columns=mapping)
                applied.append(f"renamed columns: {mapping}")

            elif action == "fillna":
                fillmap = step.get("columns", {})
                clean_df = clean_df.fillna(fillmap)
                applied.append(f"filled missing values for: {list(fillmap.keys())}")

            elif action == "drop_duplicates":
                subset = step.get("subset")
                keep = step.get("keep", "first")
                keep = keep if keep in ("first", "last") else False
                clean_df = clean_df.drop_duplicates(subset=subset, keep=keep)
                applied.append(f"dropped duplicates (subset={subset}, keep={keep})")

            elif action == "filter_rows":
                conditions = step.get("conditions", [])
                for cond in conditions:
                    clean_df = _apply_filter(clean_df, cond)
                applied.append(f"filtered rows with {len(conditions)} condition(s)")

            elif action == "astype":
                types = step.get("types", {})
                for col, dtype in types.items():
                    if col in clean_df.columns:
                        clean_df[col] = clean_df[col].astype(dtype, errors="ignore")
                applied.append(f"converted dtypes for: {list(types.keys())}")

            elif action == "sort_rows":
                by = step.get("by") or []
                ascending = bool(step.get("ascending", True))
                sort_cols = [c for c in by if c in clean_df.columns]
                if sort_cols:
                    clean_df = clean_df.sort_values(by=sort_cols, ascending=ascending)
                    applied.append(f"sorted by {sort_cols} (ascending={ascending})")
            else:
                warnings.append(f"Ignored unsupported action: {action}")

        except Exception as exc:
            warnings.append(f"Step '{action}' failed: {exc}")

    return clean_df, applied, warnings


def _save_csv(df: pd.DataFrame, out_dir: Path, filename_prefix: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{filename_prefix}_cleaned.csv"
    df.to_csv(path, index=False)
    file_data = path.read_bytes()
    return path, file_data


def _corr_heatmap(df: pd.DataFrame, out_dir: Path, filename_prefix: str):
    if sns is None or plt is None:
        raise RuntimeError("matplotlib and seaborn are required for plotting. Install with `pip install matplotlib seaborn`.")
    numeric = df.select_dtypes(include=["number"])
    if numeric.shape[1] < 2:
        raise RuntimeError("Not enough numeric columns for a correlation matrix.")

    corr = numeric.corr()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{filename_prefix}_corr.png"

    plt.figure(figsize=(8, 6))
    sns.heatmap(corr, annot=True, cmap="Blues", fmt=".2f")
    plt.title("Correlation Matrix")
    plt.tight_layout()
    plt.savefig(path, dpi=200)
    plt.close()

    file_data = path.read_bytes()
    return path, file_data


def _histograms(df: pd.DataFrame, out_dir: Path, filename_prefix: str):
    if plt is None:
        raise RuntimeError("matplotlib is required for plotting. Install with `pip install matplotlib`.")
    numeric = df.select_dtypes(include=["number"])
    if numeric.empty:
        raise RuntimeError("No numeric columns for histograms.")

    cols = list(numeric.columns)
    n_cols = min(3, max(1, len(cols)))
    n_rows = (len(cols) + n_cols - 1) // n_cols

    plt.figure(figsize=(4 * n_cols, 3 * n_rows))
    for idx, col in enumerate(cols, 1):
        plt.subplot(n_rows, n_cols, idx)
        plt.hist(numeric[col].dropna(), bins=20, color="#4F8BFF", alpha=0.8)
        plt.title(col)
        plt.tight_layout()

    path = out_dir / f"{filename_prefix}_hist.png"
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(path, dpi=200)
    plt.close()

    return path, path.read_bytes()


def _boxplot(df: pd.DataFrame, out_dir: Path, filename_prefix: str):
    if sns is None or plt is None:
        raise RuntimeError("matplotlib and seaborn are required for plotting. Install with `pip install matplotlib seaborn`.")
    numeric = df.select_dtypes(include=["number"])
    if numeric.empty:
        raise RuntimeError("No numeric columns for boxplots.")

    plt.figure(figsize=(max(6, len(numeric.columns) * 1.5), 5))
    sns.boxplot(data=numeric, orient="h", palette="Blues")
    plt.title("Numeric Distribution (Boxplots)")
    plt.tight_layout()

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{filename_prefix}_boxplot.png"
    plt.savefig(path, dpi=200)
    plt.close()

    return path, path.read_bytes()


def _pairplot(df: pd.DataFrame, out_dir: Path, filename_prefix: str):
    if sns is None:
        raise RuntimeError("seaborn is required for pair plots. Install with `pip install seaborn`.")
    numeric = df.select_dtypes(include=["number"])
    if numeric.shape[1] < 2:
        raise RuntimeError("At least two numeric columns are required for a pair plot.")

    pair = sns.pairplot(numeric, corner=True)
    pair.fig.suptitle("Pair Plot", y=1.02)

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{filename_prefix}_pairplot.png"
    pair.savefig(path, dpi=180)
    plt.close("all")

    return path, path.read_bytes()


def _upload_file(filename: str, file_data: bytes, content_type: str) -> Optional[str]:
    try:
        from src.tools.output_formatter import OutputFormatterTool
        uploader = OutputFormatterTool()
        return uploader._upload_to_storage(filename=filename, file_data=file_data, content_type=content_type)
    except Exception:
        return None


def _preview_table(df: pd.DataFrame, rows: int = 30) -> str:
    preview = df.head(rows)
    return preview.to_string(index=False)


def _build_summary_md(applied: List[str], warnings: List[str], plan: Dict[str, Any], cleaned_df: pd.DataFrame) -> str:
    parts = [
        "## Cleaning Summary",
        f"- Rows after cleaning: {len(cleaned_df)}",
        f"- Columns: {', '.join(cleaned_df.columns.astype(str).tolist())}",
        "",
        "### Applied steps",
    ]
    if applied:
        parts.extend([f"- {step}" for step in applied])
    else:
        parts.append("- No transformations applied")

    if warnings:
        parts.append("\n### Warnings")
        parts.extend([f"- {w}" for w in warnings])

    parts.append("\n### Plan")
    parts.append(f"```json\n{json.dumps(plan, ensure_ascii=False, indent=2)}\n```")

    parts.append("\n### Preview (first rows)")
    parts.append(_preview_table(cleaned_df))

    return "\n".join(parts)


def clean_and_visualize_dataset(
    file_path: str,
    instructions: str,
    model_override: Optional[str] = None,
    out_dir: str = "data/outputs",
    filename_prefix: Optional[str] = None,
    visualizations: Optional[List[str]] = None,
) -> CleaningResult:
    df = pd.read_csv(file_path) if file_path.lower().endswith(".csv") else pd.read_excel(file_path)

    plan = generate_cleaning_plan(df, instructions, model_override=model_override)
    cleaned_df, applied_steps, warnings = apply_cleaning_plan(df, plan)

    prefix = filename_prefix or f"cleaned_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    output_dir = Path(out_dir)

    # Save cleaned CSV
    cleaned_path, cleaned_bytes = _save_csv(cleaned_df, output_dir, prefix)
    cleaned_url = _upload_file(cleaned_path.name, cleaned_bytes, "text/csv")
    cleaned_file_info = {
        "path": str(cleaned_path),
        "download_url": cleaned_url or f"file://{cleaned_path}",
        "size_bytes": len(cleaned_bytes),
        "filename": cleaned_path.name,
    }

    # Plot correlation matrix (optional)
    matrix_info = None
    viz_files: List[Dict[str, Any]] = []
    requested_viz = visualizations or ["correlation_heatmap", "histogram", "boxplot"]

    # Deduplicate while preserving order
    seen = set()
    requested_viz = [v for v in requested_viz if not (v in seen or seen.add(v))]

    for viz in requested_viz:
        try:
            if viz == "correlation_heatmap":
                matrix_path, matrix_bytes = _corr_heatmap(cleaned_df, output_dir, prefix)
                matrix_url = _upload_file(matrix_path.name, matrix_bytes, "image/png")
                matrix_info = {
                    "path": str(matrix_path),
                    "download_url": matrix_url or f"file://{matrix_path}",
                    "size_bytes": len(matrix_bytes),
                    "filename": matrix_path.name,
                    "type": "correlation_heatmap",
                    "title": "Correlation Matrix",
                }
                viz_files.append(matrix_info)
            elif viz == "histogram":
                hist_path, hist_bytes = _histograms(cleaned_df, output_dir, prefix)
                hist_url = _upload_file(hist_path.name, hist_bytes, "image/png")
                viz_files.append(
                    {
                        "path": str(hist_path),
                        "download_url": hist_url or f"file://{hist_path}",
                        "size_bytes": len(hist_bytes),
                        "filename": hist_path.name,
                        "type": "histogram",
                        "title": "Histograms (numeric columns)",
                    }
                )
            elif viz == "boxplot":
                box_path, box_bytes = _boxplot(cleaned_df, output_dir, prefix)
                box_url = _upload_file(box_path.name, box_bytes, "image/png")
                viz_files.append(
                    {
                        "path": str(box_path),
                        "download_url": box_url or f"file://{box_path}",
                        "size_bytes": len(box_bytes),
                        "filename": box_path.name,
                        "type": "boxplot",
                        "title": "Boxplots (numeric columns)",
                    }
                )
            elif viz == "pairplot":
                pair_path, pair_bytes = _pairplot(cleaned_df, output_dir, prefix)
                pair_url = _upload_file(pair_path.name, pair_bytes, "image/png")
                viz_files.append(
                    {
                        "path": str(pair_path),
                        "download_url": pair_url or f"file://{pair_path}",
                        "size_bytes": len(pair_bytes),
                        "filename": pair_path.name,
                        "type": "pairplot",
                        "title": "Pair Plot (numeric columns)",
                    }
                )
            else:
                warnings.append(f"Ignored unknown visualization type: {viz}")
        except Exception as exc:
            warnings.append(f"{viz} failed: {exc}")

    summary_md = _build_summary_md(applied_steps, warnings, plan, cleaned_df)

    return CleaningResult(
        cleaned_df=cleaned_df,
        plan=plan,
        applied_steps=applied_steps,
        warnings=warnings,
        summary_md=summary_md,
        cleaned_file=cleaned_file_info,
        matrix_file=matrix_info,
        visualizations=viz_files,
    )
