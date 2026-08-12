"""6_protein_propagate.py

Propagates confirmed associations.

If a site's protein was resolved once, applies that same association to any other mention of that site in the abstract.

Expects: 5_detected_protein.xlsx (step 5).
Produces: 6_protein_propagated.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3
import pandas as pd
import re

# --------- CONFIG ---------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/5_detected_protein.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/6_detected_protein_propagated.xlsx"

# If True, only fill site rows where detected_protein is empty
ONLY_IF_EMPTY = False

# --------- Helpers ---------
def normalize_str(x):
    if pd.isna(x):
        return None
    s = str(x).strip()
    return s if s else None

def to_list_from_pipe(s):
    """Split 'a | b | c' into ['a','b','c']."""
    if pd.isna(s):
        return []
    return [p.strip() for p in str(s).split("|") if p.strip()]

def parse_int_list_from_pipe(s):
    """Parse '12 | 45' → [12,45], robust to spaces/floats/NA."""
    vals = []
    for p in to_list_from_pipe(s):
        try:
            vals.append(int(float(p)))
        except Exception:
            m = re.match(r"\s*(-?\d+)", p)
            if m:
                vals.append(int(m.group(1)))
    return vals

def join_unique(existing, new_vals):
    """Append new_vals into 'existing' pipe string without duplicates."""
    base = to_list_from_pipe(existing)
    seen = set(base)
    out = list(base)
    for v in new_vals:
        if v and v not in seen:
            out.append(v)
            seen.add(v)
    return " | ".join(out) if out else None

def is_empty_cell(val):
    return (val is None) or (pd.isna(val)) or (str(val).strip() == "")

# --------- Main ---------
def main():
    df = pd.read_excel(INPUT_XLSX)

    required = ["pmid","sent_index","site","site_start","protein",
                "detected_entity","entitiy_offset","detected_protein",
                "protein_rule","rule"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # Build grouping index
    grouped = {}
    for i, row in df.iterrows():
        key = (row["pmid"], row["sent_index"])
        grouped.setdefault(key, {"protein_rows": [], "site_rows": []})

        rec = {
            "idx": i,
            "protein": normalize_str(row.get("protein")),
            "site": normalize_str(row.get("site")),
            "site_start": row.get("site_start"),
            "detected_entity": normalize_str(row.get("detected_entity")),
            "entitiy_offsets": parse_int_list_from_pipe(row.get("entitiy_offset")),
            "rules_list": to_list_from_pipe(row.get("rule")),  # <-- align rule by offset index
        }
        if rec["protein"]:
            grouped[key]["protein_rows"].append(rec)
        if rec["site"]:
            grouped[key]["site_rows"].append(rec)

    updates = 0

    # Propagate protein→site when an entitiy_offset == site_start
    for key, bucket in grouped.items():
        prots = bucket["protein_rows"]
        sites = bucket["site_rows"]
        if not prots or not sites:
            continue

        for srow in sites:
            # Must have a valid site_start
            try:
                sstart = int(srow["site_start"])
            except Exception:
                continue

            proteins_to_add = []
            rules_to_add = []

            # For each protein row, select ONLY the rule aligned to the matching offset index
            for prow in prots:
                offs = prow.get("entitiy_offsets") or []
                rlist = prow.get("rules_list") or []
                for i, off in enumerate(offs):
                    if off == sstart:
                        if prow["protein"]:
                            proteins_to_add.append(prow["protein"])
                        # add aligned rule ONLY if present for this offset index
                        if i < len(rlist) and rlist[i]:
                            rules_to_add.append(rlist[i])

            if not proteins_to_add and not rules_to_add:
                continue

            idx = srow["idx"]

            if ONLY_IF_EMPTY and not is_empty_cell(df.at[idx, "detected_protein"]):
                continue

            new_detected = join_unique(df.at[idx, "detected_protein"], proteins_to_add)
            new_rule     = join_unique(df.at[idx, "protein_rule"], rules_to_add)

            if new_detected is not None:
                df.at[idx, "detected_protein"] = new_detected
            if new_rule is not None:
                df.at[idx, "protein_rule"] = new_rule

            updates += 1

    df.to_excel(OUTPUT_XLSX, index=False)
    print(f"Done. Updated {updates} site rows → {OUTPUT_XLSX}")

if __name__ == "__main__":
    main()
