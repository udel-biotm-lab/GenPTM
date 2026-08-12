"""1_sent_annot.py

Tags each sentence with [P]/[S] spans.

Takes the model's Protein/Site predictions and re-annotates the source sentence with ordered span tags, giving post-processing a clean starting point (this is where Section 3.3 of the paper picks up).

Expects: A spreadsheet of predicted entities -- one row per candidate, with the BERT model's prediction.
Produces: 1_annot_sent.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import numpy as np
import re

# --- CONFIG ---
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/test_s2p.xlsx"     # <-- change if needed
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/1_annot_sent.xlsx"


df = pd.read_excel(INPUT_XLSX)

# Light column normalization for safety
rename_map = {c: c.lower() for c in df.columns}
df = df.rename(columns=rename_map)

required = ["sent_text", "instance_no"]
if not set(required).issubset(df.columns):
    raise ValueError("Required columns missing: 'sent_text', 'instance_no'")

# Optional columns: allow either 'protein'/'site' or capitalized variants
# (after lowering above, we expect 'protein' and/or 'site')
if "protein" not in df.columns:
    df["protein"] = np.nan
if "site" not in df.columns:
    df["site"] = np.nan

# Ensure types
df["instance_no"] = pd.to_numeric(df["instance_no"], errors="coerce")

def find_ordered_spans(sentence: str, mentions_ordered):
    """
    Given a sentence and ordered mentions [(idx, text, tag, row_idx)],
    find left-to-right, non-overlapping spans for each mention surface text.
    Returns dict: row_idx -> (start, end) (absolute indices in original sentence),
    or None if not found.
    """
    spans_by_row = {}
    if not isinstance(sentence, str):
        return {row_idx: None for (_, _, _, row_idx) in mentions_ordered}

    start_idx = 0
    for _, text, _, row_idx in mentions_ordered:
        if not isinstance(text, str) or not text.strip():
            spans_by_row[row_idx] = None
            continue

        patt = re.escape(text.strip())

        # Try case-sensitive first after current start
        m = re.search(patt, sentence[start_idx:])
        if not m:
            # fallback to case-insensitive to be robust
            m = re.search(patt, sentence[start_idx:], flags=re.IGNORECASE)

        if not m:
            spans_by_row[row_idx] = None
            continue

        abs_start = start_idx + m.start()
        abs_end   = start_idx + m.end()
        spans_by_row[row_idx] = (abs_start, abs_end)

        # Advance start to avoid matching same chars again
        start_idx = abs_end

    return spans_by_row

def annotate_row_with_span(sentence: str, span, tag):
    """
    Wrap exactly one span with entity tags, preserving the original surface text.
    tag: 'P' (protein) -> [P] ... [/P]
         'S' (site)    -> [S] ... [/S]
    """
    if not isinstance(sentence, str) or not span:
        return sentence

    s, e = span
    if tag == "P":
        open_tag, close_tag = "[P]", "[/P]"
    else:
        open_tag, close_tag = "[S]", "[/S]"

    return sentence[:s] + open_tag + sentence[s:e] + close_tag + sentence[e:]


    return sentence[:s] + replacement + sentence[e:]

def build_per_row_annotations(group: pd.DataFrame) -> pd.DataFrame:
    """
    For all rows sharing the same sent_text:
    1) Sort mentions by instance_no to resolve left-to-right positions.
    2) Find concrete spans for each mention in order.
    3) For each row, replace only that row's span with [P]PROTEIN[/P] or [S]SITE[/S].
    4) Record start/end indices for the actual mention in the original sentence.
    """
    sentence = group.iloc[0]["sent_text"]

    # Build ordered mentions with row indices for mapping back
    mentions = []
    for ridx, row in group.iterrows():
        inst = row["instance_no"]
        prot = row.get("protein", np.nan)
        site = row.get("site", np.nan)
        if isinstance(prot, str) and prot.strip():
            mentions.append((inst, prot.strip(), "P", ridx))
        elif isinstance(site, str) and site.strip():
            mentions.append((inst, site.strip(), "S", ridx))
        else:
            mentions.append((inst, None, None, ridx))

    # Sort by instance number (and text as tiebreaker for stability)
    mentions.sort(key=lambda x: (x[0], "" if x[1] is None else x[1]))

    # Compute spans in left-to-right order
    spans_by_row = find_ordered_spans(sentence, mentions)

    # Build per-row annotated sentences + span indices
    out = []
    for ridx, row in group.iterrows():
        prot = row.get("protein", np.nan)
        site = row.get("site", np.nan)

        # Determine this row's tag and span
        if isinstance(prot, str) and prot.strip():
            tag = "P"
        elif isinstance(site, str) and site.strip():
            tag = "S"
        else:
            tag = None

        span = spans_by_row.get(ridx, None)

        # Default NaNs for span columns
        p_start = p_end = s_start = s_end = np.nan

        if tag is None or span is None:
            annotated = sentence
        else:
            # record the actual mention indices
            if tag == "P":
                p_start, p_end = span
            else:
                s_start, s_end = span

            # do the replacement
            annotated = annotate_row_with_span(sentence, span, tag)

        out.append((ridx, annotated, p_start, p_end, s_start, s_end))

    # Return with same index as group
    ann = pd.DataFrame(
        out,
        columns=["__row_idx__", "annotated_sent_text", "protein_start", "protein_end", "site_start", "site_end"]
    ).set_index("__row_idx__")

    return group.join(ann, how="left")


# Apply per-sentence
result = (
    df.groupby("sent_text", dropna=False, group_keys=False)
      .apply(build_per_row_annotations)
      .sort_index()
)

# Save
result.to_excel(OUTPUT_XLSX, index=False)
print(f"Annotated file written to: {OUTPUT_XLSX}")
