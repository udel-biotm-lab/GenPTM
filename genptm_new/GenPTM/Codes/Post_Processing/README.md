# Post-Processing

The BERT model only makes one decision at a time: is this one marked
protein or site actually modified? This stage turns that into the whole
picture -- resolving references and figuring out which protein each site
belongs to -- which is where the abstract-level numbers in Table 2 come
from (paper Section 3.3, Figure 4). Run it with:

```bash
bash run_pipeline.sh
```

which calls the 16 scripts in `core_pipeline/`, in order:

| # | Script | What it does |
|---|---|---|
| 1 | `01_1_sent_annot.py` | Tags each sentence with ordered `[P]`/`[S]` spans from the predictions |
| 2 | `02_2_conj_modified.py` | Expands conjunctively listed entities ("X and Y were ubiquitinated") |
| 3 | `03_3_is_a_extractor.py` | Extracts is-a / apposition pairs with a spaCy dependency parse |
| 4 | `04_4_rules_modify.py` | Applies the site-to-protein grammar rules (Section 3.3.2) |
| 5 | `05_5_associated_prot.py` | Resolves the protein associations the rules missed |
| 6 | `06_6_protein_propagate.py` | Propagates a confirmed association to repeated site mentions |
| 7 | `07_before_7_1.py` | Flags nominalised-PTM sentences ahead of step 10 |
| 8 | `08_before_7_2.py` | Collects group-level protein sets per sentence |
| 9 | `09_before_7_3.py` | Maps leftover sites to a group-level protein candidate |
| 10 | `10_7_is_a_propagation_modified.py` | Runs the main is-a / apposition propagation |
| 11 | `11_8_conj_prop.py` | Propagates across conjunctive lists |
| 12 | `12_9_final_output.py` | Collapses everything to unique, abstract-level predictions |
| 13 | `13_10_detected_from_other_sent.py` | Resolves references across sentences (Section 3.3.1) |
| 14 | `14_11_associate_protein.py` | Merges the cross-sentence associations back in |
| 15 | `15_12_mod_of_P.py` | Double-checks the modification actually applies to the entity |
| 16 | `16_13_mod_prop.py` | Final fill-down, produces the finished predictions |

## What's in `auxiliary/`

`4_rules.py` and `12_modify.py` are earlier versions of steps 4 and 15,
kept around mostly for comparison -- `run_pipeline.sh` calls the newer
`4_rules_modify.py` and `12_mod_of_P.py` instead. `prepare_before_1.py`
is a one-off helper for building the input step 1 expects when you're
setting up a new PTM. `show_parsing.py` renders spaCy/benepar parse
trees to SVG (see `trees_output/`), which is useful for figuring out why
a rule in step 3 or 4 fired or didn't.

## Before you run this

As with Instance Creation, most of these scripts have absolute paths
left over from the original author's machine (things like
`/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/...` -- the
"UFM" there is just whichever PTM was being processed at the time, not a
requirement). Update the paths near the top of each `core_pipeline/`
script before running, keeping each step's output filename consistent
with what the next step expects.
