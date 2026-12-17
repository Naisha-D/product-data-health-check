"""Profile CSV/Excel files and draft a metadata catalogue.
Usage: python catalogue.py <folder_with_files>
"""
import sys, re
from pathlib import Path
import pandas as pd

def load(path):
    if path.suffix.lower() == ".csv":
        try:
            return {"": pd.read_csv(path, low_memory=False)}
        except UnicodeDecodeError:
            return {"": pd.read_csv(path, low_memory=False, encoding="latin-1")}
    return pd.read_excel(path, sheet_name=None)

def classify(name, df):
    """Rule-based first guess. Review every row by hand."""
    name = name.lower()
    cols = [str(c).lower() for c in df.columns]
    rows = len(df)
    has_date = any(re.search(r"date|time|_at$", c) for c in cols)
    has_amount = any(re.search(r"amount|price|qty|quantity|total|sales", c) for c in cols)
    unique_id = any(re.search(r"(^|_| )id$|code$", c) and df.iloc[:, i].is_unique
                    for i, c in enumerate(cols))
    if re.search(r"map|crosswalk|xref", name):
        return "Mapping", "Medium", "file name suggests a mapping"
    if re.search(r"config|param|setting|threshold", name):
        return "Operational parameter", "Medium", "file name suggests settings"
    if re.search(r"vendor_feed|external|third.?party", name):
        return "External-provider", "Medium", "file name suggests outside source"
    if has_date and has_amount:
        return "Transactional", "Medium", "has date and amount/quantity columns"
    if unique_id and len(cols) >= 4:
        return "Master", "Medium", "unique ID plus descriptive columns"
    if rows <= 500 and len(cols) <= 4:
        return "Reference", "Low", "small lookup-style table"
    return "Unclassified", "Low", "no rule matched; review manually"

def main(folder):
    files, columns, errors = [], [], []
    for path in sorted(Path(folder).iterdir()):
        if path.suffix.lower() not in {".csv", ".xlsx", ".xls"}:
            continue
        try:
            sheets = load(path)
        except Exception as e:
            errors.append({"file": path.name, "error": str(e)})
            continue
        for sheet, df in sheets.items():
            category, confidence, evidence = classify(f"{path.stem} {sheet}", df)
            dupes = int(df.duplicated().sum())
            files.append({
                "file": path.name, "sheet": sheet, "rows": len(df), "columns": df.shape[1],
                "duplicate_rows": dupes, "category": category, "confidence": confidence,
                "evidence": evidence,
                # Fill these by hand: they cannot be read from the data
                "owner": "", "refresh_frequency": "", "source_system": "",
                "downstream_consumers": "", "approval_process": "",
                "disposition": "", "disposition_reason": "",
            })
            for i, col in enumerate(df.columns):
                s = df.iloc[:, i]
                columns.append({
                    "file": path.name, "sheet": sheet, "column": str(col),
                    "data_type": str(s.dtype),
                    "null_pct": round(float(s.isna().mean() * 100), 2) if len(s) else 0,
                    "distinct": int(s.nunique()),
                    "samples": "; ".join(s.dropna().astype(str).unique()[:3])[:200],
                })
    if not files:
        sys.exit("No readable CSV/Excel files found.")
    with pd.ExcelWriter("metadata_catalogue.xlsx") as w:
        pd.DataFrame(files).to_excel(w, sheet_name="Files", index=False)
        pd.DataFrame(columns).to_excel(w, sheet_name="Columns", index=False)
        if errors:
            pd.DataFrame(errors).to_excel(w, sheet_name="Errors", index=False)
    pd.DataFrame(files).to_csv("files.csv", index=False)
    pd.DataFrame(columns).to_csv("columns.csv", index=False)
    print(f"{len(files)} tables, {len(columns)} columns profiled, {len(errors)} errors")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data")
