# Instance Creation

This is where raw PubMed abstracts become the model-ready sentences the
BERT classifier trains and predicts on (paper Section 3.2.1, Figure 1).
Run the whole thing with:

```bash
bash run_pipeline.sh
```

which walks through the 13 scripts in `core_pipeline/`, in order. Here's
what each one does:

| # | Script | What it does |
|---|---|---|
| 1 | `01_1_pubtator_api.py` | Downloads abstracts (BioC-XML + plain text) for a list of PMIDs |
| 2 | `02_3_get_sentence.py` | Splits abstracts into sentences, builds a sentence index |
| 3 | `03_3_site_detector_tool.py` | Finds candidate modification sites with a regex-based recognizer |
| 4 | `04_4_site_filter.py` | Cleans up the raw site hits |
| 5 | `05_5_xml_to_json_gene.py` | Pulls protein/gene mentions out of PubTator3's output |
| 6 | `06_6_gene_sent_index.py` | Lines up each gene mention with its sentence |
| 7 | `07_7_gene_and_site.py` | Merges the gene and site annotations |
| 8 | `08_8_site_gene_sep_row.py` | Splits into one candidate entity per row |
| 9 | `09_9_filter_out_ptm.py` | Removes PTM-group names (SUMO, UFM1, ...) mistagged as genes |
| 10 | `10_10_sent_fill.py` | Attaches the full sentence text to every row |
| 11 | `11_14_html_file.py` | Builds a colour-highlighted HTML file for a human to review |
| 12 | `12_annotation_file.py` | Parses the reviewed HTML back into `[E]...[/E]`-tagged spreadsheets |
| 13 | `13_apply_mapping.py` | Replaces PTM-specific words with the `MODIFICATION`/`GROUP`/`PROTEIN`/`SITE` placeholders (Table 1) |

## Mapping tables

Step 13 needs a mapping table for the PTM you're processing --
`mapping_tables/` has one `Trigger` -> `Replaced_String` spreadsheet per
PTM type (e.g. `sumo_trigger.xlsx`, `Trig_Replace_AMP.xlsx`). Point
`MAPPING_TABLE` in `config.py` at the table for your PTM. If you're
adding a PTM type that isn't covered yet, build a new table with the
same two columns and add it to `mapping_tables/`. Instances still get
labeled by hand afterward, per Section 4.1.

## What's in `auxiliary/`

These scripts aren't called by `run_pipeline.sh`. Most of them are
earlier or alternate takes on a step that got superseded later (for
example, `11_ae.py` and `11_abbrev.py` are two different approaches to
handling aliases that ended up folded into `annotation_file.py`), or
small one-off utilities. Each file explains itself at the top. A couple
of them, like `add_sent_text.py`, are genuinely useful if you're setting
up data for a new PTM, even though they're outside the numbered flow.

## Before you run this

Every script reads its file paths from `config.py`, so that's the one
file to edit:

- Put your PMIDs in `pmids.txt` (one per line) -- `config.py` points
  step 1 at it.
- Set `MAPPING_TABLE` to the table for the PTM you're processing (see
  Mapping tables above).
- Everything in between reads and writes to `Outputs/`, created next to
  this README the first time you run the pipeline.
