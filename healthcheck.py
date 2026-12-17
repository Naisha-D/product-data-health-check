"""Product Master Data Health Check (data: Open Food Facts).
  python healthcheck.py download   # fetch products into data/products.csv
  python healthcheck.py check      # profile, find duplicates, build golden records
  python healthcheck.py score      # precision, after you fill review_sample.csv
"""
import sys, re, json, time, unicodedata
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import pandas as pd

FIELDS = ["code", "product_name", "brands", "quantity", "categories", "countries"]

def download():
    import csv, gzip, io
    csv.field_size_limit(10_000_000)
    url = "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"
    req = Request(url, headers={"User-Agent": "MDMHealthCheck/1.0 (davenaisha@gmail.com)"})
    rows, count = [], {"chocolates": 0, "biscuits": 0}
    with urlopen(req, timeout=120) as r:
        text = io.TextIOWrapper(gzip.GzipFile(fileobj=r), encoding="utf-8", errors="replace")
        for n, p in enumerate(csv.DictReader(text, delimiter="\t", quoting=csv.QUOTE_NONE), 1):
            tags = (p.get("categories_tags") or "").split(",")
            for cat in count:
                if "en:" + cat in tags and count[cat] < 1000:
                    count[cat] += 1
                    rows.append({"code": p.get("code"), "product_name": p.get("product_name"),
                                 "brands": p.get("brands"), "quantity": p.get("quantity"),
                                 "categories": p.get("categories_tags"),
                                 "countries": p.get("countries_en")})
                    break
            if n % 50000 == 0:
                print("read", n, "found", count, flush=True)
            if all(v >= 1000 for v in count.values()):
                break
    Path("data").mkdir(exist_ok=True)
    pd.DataFrame(rows, columns=FIELDS).to_csv("data/products.csv", index=False)
    print("saved", len(rows), "products")

def clean(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", x).split())

def pack_size(q):
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(kg|g|gr|ml|cl|l)\s*e?\s*", str(q).lower())
    if not m:
        return ""
    value, unit = float(m[1].replace(",", ".")), m[2]
    factor = {"kg": 1000, "g": 1, "gr": 1, "l": 1000, "cl": 10, "ml": 1}[unit]
    base = "ml" if unit in ("ml", "cl", "l") else "g"
    return f"{value * factor:g} {base}"

def quality(df):
    out = {c + " filled %": round(df[c].ne("").mean() * 100, 1) for c in FIELDS}
    out["records"] = len(df)
    out["standard pack size %"] = round(df["quantity"].map(pack_size).ne("").mean() * 100, 1)
    out["distinct brand spellings"] = df.loc[df["brands"].ne(""), "brands"].nunique()
    return out

def variant(name):
    return set(re.findall(r"\d+|\b(?:milk|dark|white|reduced|sheep)\b", name))

def check():
    df = pd.read_csv("data/products.csv", dtype=str).fillna("")
    df["brand_std"] = df["brands"].str.split(",").str[0].map(clean)
    df["name_std"] = df["product_name"].map(clean)
    df["size_std"] = df["quantity"].map(pack_size)

    # Candidates: same brand and pack size, similar name
    parent = list(range(len(df)))
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    pairs = []
    usable = df[df.brand_std.ne("") & df.name_std.ne("") & df.size_std.ne("")]
    for _, g in usable.groupby(["brand_std", "size_std"]):
        for i, j in combinations(g.index, 2):
            a, b = (" ".join(sorted(df.at[k, "name_std"].split())) for k in (i, j))
            score = SequenceMatcher(None, a, b).ratio()
            if score >= 0.85 and variant(df.at[i, "name_std"]) == variant(df.at[j, "name_std"]):
                pairs.append((i, j, round(score, 2)))
                parent[root(j)] = root(i)
    df["group"] = [root(i) for i in range(len(df))]

    # Golden record: start from the most complete row, fill its gaps from the others
    golden, decisions = [], []
    df["completeness"] = df[FIELDS].ne("").sum(axis=1)
    for gid, g in df.groupby("group"):
        g = g.sort_values("completeness", ascending=False, kind="stable")
        rec = {f: next((v for v in g[f] if v), "") for f in FIELDS}
        golden.append(rec)
        if len(g) > 1:
            decisions.append({"kept_code": rec["code"], "merged_codes": "; ".join(g["code"]),
                              "action": "Needs human approval"})
    golden = pd.DataFrame(golden)

    before, after = quality(df), quality(golden)
    pd.DataFrame({"before": before, "after": after}).to_csv("quality_report.csv")
    df.drop(columns="completeness").to_csv("standardised.csv", index=False)
    golden.to_csv("golden_records.csv", index=False)
    pd.DataFrame(decisions, columns=["kept_code", "merged_codes", "action"]).to_csv("merges.csv", index=False)

    review = [{"score": s, "code_a": df.at[i, "code"], "name_a": df.at[i, "product_name"],
               "code_b": df.at[j, "code"], "name_b": df.at[j, "product_name"],
               "brand": df.at[i, "brand_std"], "size": df.at[i, "size_std"],
               "same_product (y/n)": ""} for i, j, s in pairs]
    review = pd.DataFrame(review)
    if len(review):
        review = review.sample(min(100, len(review)), random_state=42)
    review.to_csv("review_sample.csv", index=False)
    print(pd.DataFrame({"before": before, "after": after}))
    print(len(pairs), "candidate duplicate pairs")

def score():
    r = pd.read_csv("review_sample.csv", dtype=str).fillna("")
    a = r["same_product (y/n)"].str.strip().str.lower()
    done = a.isin(["y", "n"])
    if not done.any():
        sys.exit("Fill the same_product column with y or n first.")
    print(f"Precision: {(a[done] == 'y').mean():.1%} on {done.sum()} checked pairs")

if __name__ == "__main__":
    {"download": download, "check": check, "score": score}[sys.argv[1]]()
