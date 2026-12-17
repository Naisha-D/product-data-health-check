# Product Master Data Health Check

Checks the quality of chocolate and biscuit product data and proposes merges for likely duplicates.

**Data:** [Open Food Facts](https://world.openfoodfacts.org/) (Open Database Licence). Sample of 2,000 products (1,000 per category), taken in file order from the full export, so it is not a random sample.

## Method
1. Standardise brand, product name and pack size.
2. Compare products with the same brand and pack size. A name similarity of 0.85 or more makes a candidate pair.
3. Reject pairs whose numbers or variant words (milk, dark, white, reduced, sheep) differ.
4. Build a golden record: start from the most complete row and fill its gaps from the others.

## Results
| Measure | Value |
|---|---|
| Products checked | 2,000 |
| Records after proposed merges | 1,995 |
| Product name filled | 99.6% |
| Brand filled | 97.5% |
| Quantity filled | 41.6% |
| Pack size in a readable format | 27.0% |
| Distinct brand spellings | 796 |
| Candidate duplicate pairs | 5 |

**Matching accuracy:** the first rule was correct on 5 of 10 candidate pairs. It confused variants such as milk and dark chocolate. After adding variant checks, it proposed 5 pairs, the ones previously marked correct. The rule was tuned on this same sample, so it still needs testing on new data. Labels were judged mainly from product names.

## Recommendations
- **Automate:** standardising text and pack sizes, and suggesting candidate pairs.
- **Human approval:** every merge. Names alone cannot confirm that two barcodes are the same product.
- **Fix at source:** make quantity a required field with a standard unit format.

## Limitations and next steps
- Products without a brand or readable pack size were never compared, so duplicates are likely to have been missed.
- Read more pack formats, such as `4 x 25 g`.
- Test the rule on a new sample.

## Run
    pip install pandas openpyxl
    python healthcheck.py download
    python healthcheck.py check

## BigQuery check
`quality_checks.sql` on the 1,995 golden records: 1,167 missing quantity (58.5%) and 50 missing brand (2.5%).

## Metadata catalogue
`catalogue.py` profiles CSV/Excel files and drafts a classification for each. I ran it on 10 public Kaggle files (156 columns); results are in `metadata_catalogue.xlsx`.

- The rule-based labels matched the reviewed categories for 4 of 10 files. The rules miss many lookup, mapping and product files.
- Recommended dispositions: 5 automate, 3 retain, 2 consolidate.
- The coffee listings file has 402 duplicate rows.
- Refresh frequency, downstream consumers and approval process are recorded as unknown. Owner is the Kaggle publisher, not necessarily the data owner.
- Personal sample values were removed before publishing. Source files are not included.

Run: `python catalogue.py <folder>` (`.xls` files also need `pip install xlrd`). The script writes a fresh draft, so reviewed entries must be kept in a separate copy.