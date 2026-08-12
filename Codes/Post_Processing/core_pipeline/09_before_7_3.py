"""before_7_3.py

Maps leftover sites to group proteins.

For sites that are still unresolved, checks whether the group-level mapping from the previous step has a plausible candidate.

Expects: 7_2_group_proteins.xlsx (step 8).
Produces: 7_3_mapping_of_prot_filled.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3
import re
import pandas as pd
from collections import defaultdict
from pathlib import Path

# -------- paths (edit if needed) --------
SRC_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_2_tion_linked_protein_filled.xlsx"
OUT_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_3_mapping_of_prot_filled.xlsx"

# -------- helpers --------
TAG_P = re.compile(r"\[/?P\]")
TAG_S = re.compile(r"\[/?S\]")

# detect "mapping/analysis of [P]...[/P]" (case-insensitive)
PAT_MAP_ANALYZE_OF_P = re.compile(
    r"\b(?:mapping|analysis|maps)\s+of\s+\[P\](?P<prot>.+?)\[/P\]",
    re.IGNORECASE
)

def strip_p_tags(text: str) -> str:
    """Remove [P][/P] tags; keep inner text."""
    return TAG_P.sub("", str(text) if text is not None else "")

def has_p_tag(text: str) -> bool:
    return "[P]" in str(text) and "[/P]" in str(text)

def has_s_tag(text: str) -> bool:
    return "[S]" in str(text) and "[/S]" in str(text)

def norm_key(pmid, sent_index):
    """Normalize (pmid, sent_index) for consistent grouping keys."""
    pmid_str = "" if pd.isna(pmid) else str(pmid).strip()
    try:
        sent_idx = "" if pd.isna(sent_index) else int(sent_index)
    except Exception:
        sent_idx = "" if pd.isna(sent_index) else str(sent_index).strip()
    return (pmid_str, sent_idx)

def proteins_from_mapping_or_analysis(sentence_with_tags: str):
    """
    From a *protein-row* annotated sentence, extract proteins that appear in
    'mapping/analysis of [P]PROT[/P]' patterns. Returns a list (can be multiple).
    """
    text = str(sentence_with_tags or "")
    hits = []
    for m in PAT_MAP_ANALYZE_OF_P.finditer(text):
        prot = strip_p_tags(m.group("prot")).strip()
        if prot:
            hits.append(prot)
    return hits

if __name__ == "__main__":
    # Load
    df = pd.read_excel(SRC_PATH, engine="openpyxl")
    out = df.copy()

    # Ensure target columns exist
    if "detected_protein" not in out.columns:
        out["detected_protein"] = ""
    if "protein_rule" not in out.columns:
        out["protein_rule"] = ""

    # Group row indices by (pmid, sent_index)
    groups = defaultdict(list)
    for i, r in out.iterrows():
        groups[norm_key(r.get("pmid"), r.get("sent_index"))].append(i)

    changed = []

    # Build per-group cache of proteins gleaned from "mapping/analysis of [P]...[/P]"
    group_to_proteins = {}

    for key, idxs in groups.items():
        # Collect candidate proteins only from rows that have [P] tags
        prot_candidates = []
        seen = set()
        for i in idxs:
            sent = out.at[i, "annotated_sent_text"] if "annotated_sent_text" in out.columns else ""
            if has_p_tag(sent):
                for p in proteins_from_mapping_or_analysis(sent):
                    if p not in seen:
                        seen.add(p)
                        prot_candidates.append(p)
        group_to_proteins[key] = prot_candidates

    # Now, for each *site row* with empty detected_protein, fill from group candidates
    for key, idxs in groups.items():
        candidates = group_to_proteins.get(key, [])
        if not candidates:
            continue

        for i in idxs:
            row = out.loc[i]
            sent = row.get("annotated_sent_text", "")
            # Consider it a "site row" if it contains [S] tags (and NOT just a pure protein row)
            if not has_s_tag(sent):
                continue

            # Only fill when detected_protein is empty
            detp = str(row.get("detected_protein", "") or "").strip().lower()
            if detp and detp != "nan":
                continue

            # Write detected proteins
            new_val = " | ".join(candidates)
            if not new_val.strip():
                continue

            out.at[i, "detected_protein"] = new_val

            prev_val = row.get("protein_rule", "")
            prev_rule = "" if pd.isna(prev_val) else str(prev_val).strip()
            if prev_rule.lower() in {"nan", "none"}:
                prev_rule = ""

            rule_tag = "mapping_of_prot"
            out.at[i, "protein_rule"] = (prev_rule + " | " if prev_rule else "") + rule_tag


            changed.append(i)

    # Save
    Path(OUT_PATH).parent.mkdir(parents=True, exist_ok=True)
    out.to_excel(OUT_PATH, index=False, engine="openpyxl")

    # Report
    print(f"Saved: {OUT_PATH}")
    print(f"Rows changed: {len(changed)}")
