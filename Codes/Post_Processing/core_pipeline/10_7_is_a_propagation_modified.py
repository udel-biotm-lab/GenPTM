"""7_is_a_propagation_modified.py

Runs the main is-a propagation.

Finishes resolving the protein/site associations that the grammar rules and pre-passes above left open.

Expects: 7_3_mapping_of_prot_filled.xlsx (step 9).
Produces: 7_is_a_propagated.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


# Implement the propagation logic described by the user and apply it to the provided file.
import pandas as pd
import numpy as np

src = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_3_mapping_of_prot_filled.xlsx"
df = pd.read_excel(src)

# ------------------------
# Utilities
# ------------------------
def non_null_str(x):
    return str(x).strip() if pd.notna(x) else None

def split_pipe(s):
    """Split 'a | b | c' -> ['a','b','c'] with trimming; None/NaN -> []"""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return []
    return [t.strip() for t in str(s).split("|") if t.strip()]

def to_int_or_str(x):
    """Normalize offsets: 63, 63.0, '63', '63.0' -> 63; keep non-numeric as stripped str; None->None."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None

    # If it's already numeric, normalize cleanly
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return int(x) if float(x).is_integer() else str(x).strip()

    xs = str(x).strip()

    # Handle strings like "63" or "63.0"
    try:
        xf = float(xs)
        return int(xf) if xf.is_integer() else xs
    except Exception:
        return xs

def pair_values_offsets(values_str, offsets_str):
    """
    Align values and offsets by index.
    Example: 'residues | sites', '62 | 151' -> [('residues','62'), ('sites','151')]
    If lengths differ, pad offsets with None.
    """
    vals = split_pipe(values_str)
    offs = [to_int_or_str(o) for o in split_pipe(offsets_str)]
    if len(offs) < len(vals):
        offs = offs + [None] * (len(vals) - len(offs))
    return list(zip(vals, offs))

def any_value_offset_match(target_val, target_off, pairs):
    """
    Return True if any (val, off) in pairs matches target_val and (if both offsets present) target_off.
    Offsets match if either side is None or equal.
    """
    target_val_norm = (target_val or "").strip()
    target_off_norm = to_int_or_str(target_off)
    for val, off in pairs:
        if (val or "").strip() == target_val_norm:
            if off is None or target_off_norm is None or off == target_off_norm:
                return True
    return False

# ------------------------
# Preprocessing
# ------------------------
# Identify site rows and protein rows
is_site_row = df['site'].notna()
is_protein_row = df['protein'].notna()

# Build indices for quick lookup by (pmid, sent_index)
df['_pmid'] = df['pmid']
df['_sent'] = df['sent_index']

# Normalize matching keys (entity values and offsets)
df['_det_entity'] = df['detected_entity'].apply(non_null_str)
df['_det_entity_off'] = df['entitiy_offset'].where(pd.notna(df['entitiy_offset']), None)
df['_is_a_val'] = df['is_a'].apply(non_null_str)
df['_is_a_off'] = df['is_a_start_offset'].where(pd.notna(df['is_a_start_offset']), None)
df['_row_rule'] = df['rule'].apply(non_null_str)

# Prepare helper maps grouped by (pmid, sent_index)
grouped = {}
for idx, row in df.iterrows():
    key = (row['_pmid'], row['_sent'])
    grouped.setdefault(key, {"protein_rows": [], "site_rows": []})
    entry = {
        "idx": idx,
        "protein": non_null_str(row['protein']),
        "site": non_null_str(row['site']),
        "det_entity": row['_det_entity'],
        "det_off": row['_det_entity_off'],
        "is_a": row['_is_a_val'],
        "is_a_off": row['_is_a_off'],
        "rule": row['_row_rule'],
    }
    if pd.notna(row['protein']):
        grouped[key]["protein_rows"].append(entry)
    if pd.notna(row['site']):
        grouped[key]["site_rows"].append(entry)

# Function to join unique non-null values with " | "
def join_pipe(values):
    uniq = []
    for v in values:
        if v is None:
            continue
        if v not in uniq:
            uniq.append(v)
    return " | ".join(uniq) if uniq else None

# ------------------------
# Propagation
# ------------------------
df_out = df.copy()

# Only propagate for site rows where detected_protein is empty/NaN
for idx, row in df_out[is_site_row].iterrows():
    if pd.notna(row.get('detected_protein')) and str(row.get('detected_protein')).strip() != "":
        continue  # already has value
    
    key = (row['_pmid'], row['_sent'])
    prots = grouped.get(key, {}).get("protein_rows", [])
    
    collected_proteins = []
    collected_rules = []
    
    # Helper to add a protein with a specific rule suffix "+is_a"
    def add_protein(protein_value, base_rule, use_site_rule=False):
        if protein_value is None:
            return
        collected_proteins.append(protein_value)
        rule_base = row['_row_rule'] if use_site_rule else base_rule
        # If base is None but we still need to add +is_a, fall back to empty string gracefully
        if rule_base is None or rule_base == "":
            rule_final = "+is_a"
        else:
            rule_final = f"{rule_base}+is_a"
        collected_rules.append(rule_final)
    
    # Condition 1:
    # any protein row where protein_row.detected_entity == site_row.detected_entity
    # AND (optionally) offsets equal when both present
    site_det = row['_det_entity']
    site_det_off = row['_det_entity_off']
    for pr in prots:
        if site_det is not None and pr["det_entity"] is not None and pr["det_entity"] == site_det:
            # If either offset missing, treat as match; if both present, require equality
            offsets_match = (
                pr["det_off"] is None or site_det_off is None or pr["det_off"] == site_det_off
            )
            if offsets_match:
                add_protein(pr["protein"], pr["rule"], use_site_rule=False)
    
    # If nothing found, Condition 2:
    # protein_row has value in is_a and the same value is in detected_entity of the site row
    # UPDATED to handle piped detected_entity / offsets on the SITE row
    if not collected_proteins and site_det is not None:
        # Split site detected_entity and offsets into aligned (val, off) pairs
        site_det_pairs = pair_values_offsets(site_det, site_det_off)  # [(val, off), ...]

        for pr in prots:
            pr_is_a_pairs = pair_values_offsets(pr["is_a"], pr["is_a_off"])  # [(val, off), ...]

            matched = False
            # Try matching ANY site detected_entity item against ANY protein is_a item
            for s_val, s_off in site_det_pairs:
                if any_value_offset_match(s_val, s_off, pr_is_a_pairs):
                    matched = True
                    break

            if matched:
                add_protein(pr["protein"], pr["rule"], use_site_rule=True)  # site row's rule + is_a

    
    # If still nothing, Condition 3:
    # site row has value in is_a and the same value is in detected_entity of the protein row
    # UPDATED to handle piped detected_entity / offsets on the PROTEIN row
    if not collected_proteins:
        site_is_a_pairs = pair_values_offsets(row['_is_a_val'], row['_is_a_off'])  # [(val, off), ...]

        for pr in prots:
            if pr["det_entity"] is None:
                continue

            # Split protein detected_entity and offsets into aligned (val, off) pairs
            pr_det_pairs = pair_values_offsets(pr["det_entity"], pr["det_off"])  # [(val, off), ...]

            matched = False
            # Try matching ANY protein detected_entity item against ANY site is_a item
            for p_val, p_off in pr_det_pairs:
                if any_value_offset_match(p_val, p_off, site_is_a_pairs):
                    matched = True
                    break

            if matched:
                add_protein(pr["protein"], pr["rule"], use_site_rule=False)

    
    # Write results if we found any
    if collected_proteins:
        df_out.at[idx, 'detected_protein'] = join_pipe(collected_proteins)
        df_out.at[idx, 'protein_rule'] = join_pipe(collected_rules)

# ------------------------
# Save
# ------------------------
out_path = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_is_a_propagated.xlsx"
df_out.drop(columns=[c for c in df_out.columns if c.startswith('_')], inplace=True, errors='ignore')
df_out.to_excel(out_path, index=False)
print(f"Saved: {out_path}")
