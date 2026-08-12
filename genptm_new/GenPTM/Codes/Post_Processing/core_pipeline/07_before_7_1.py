"""before_7_1.py

Flags nominalised PTM mentions.

A short pre-pass that marks sentences matching nominalised patterns (like '...-ation of ...') that the later is-a propagation step needs to handle differently.

Expects: 6_protein_propagated.xlsx (step 6).
Produces: 7_1_flagged.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3
import re
import pandas as pd
import numpy as np

# -------- paths (edit if needed) --------
SRC_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/6_detected_protein_propagated.xlsx"
OUT_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_1_tion_linked.xlsx"

# -------- tag-aware cleaning (keeps exact [S] occurrence) --------
OPEN_S, CLOSE_S = "[S]", "[/S]"
OPEN_P, CLOSE_P = "[P]", "[/P]"

def clean_and_site_span(annotated: str):
    """
    Return (clean_text, (site_start, site_end) or None).
    Removes [S][/S] and [P][/P], preserves all other characters.
    Tracks the FIRST [S]...[/S] occurrence's offsets in clean_text.
    """
    if not isinstance(annotated, str):
        return "", None
    i = 0
    clean_chars = []
    site_span = None
    in_s = False
    s_start_clean = None

    while i < len(annotated):
        # [S]
        if annotated.startswith(OPEN_S, i):
            in_s = True
            s_start_clean = len(clean_chars)
            i += len(OPEN_S)
            continue
        # [/S]
        if annotated.startswith(CLOSE_S, i):
            if in_s and site_span is None:
                site_span = (s_start_clean, len(clean_chars))
            in_s = False
            s_start_clean = None
            i += len(CLOSE_S)
            continue
        # [P] ... [/P] → just strip tags
        if annotated.startswith(OPEN_P, i):
            i += len(OPEN_P)
            continue
        if annotated.startswith(CLOSE_P, i):
            i += len(CLOSE_P)
            continue

        clean_chars.append(annotated[i])
        i += 1

    return "".join(clean_chars), site_span

def is_empty(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and np.isnan(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False

def matches_tion_patterns_strict(annotated_sent_text: str) -> bool:
    """
    Strict version:
      A)  <...tion(s)> + (of|at) + <[S]site[/S]>
      B)  <[S]site[/S]> + <...tion(s)>
    BUT: Only accept if the matched 'site' substring is the EXACT [S] span
         (by character offsets in the clean sentence), so other occurrences
         of the same text do not trigger the rule.
    """
    clean, site_span = clean_and_site_span(annotated_sent_text)
    if not clean or site_span is None:
        return False

    s0, s1 = site_span
    site_text = clean[s0:s1]
    if not site_text:
        return False

    # Build regexes with a named group around the site text
    site_esc = re.escape(site_text)

    patA = re.compile(
        rf"\b(?P<tion>\w+?tions?)\b\s+(?:of|at)\s+(?P<site>{site_esc})\b",
        re.IGNORECASE
    )
    patB = re.compile(
        rf"(?P<site>{site_esc})\s+\b(?P<tion>\w+?tions?)\b",
        re.IGNORECASE
    )

    # Check pattern A and ensure the group 'site' aligns with [S] span
    for m in patA.finditer(clean):
        s_start, s_end = m.span("site")
        if s_start == s0 and s_end == s1:
            return True

    # Check pattern B with the same alignment requirement
    for m in patB.finditer(clean):
        s_start, s_end = m.span("site")
        if s_start == s0 and s_end == s1:
            return True

    return False

# -------- main --------
if __name__ == "__main__":
    df = pd.read_excel(SRC_PATH, engine="openpyxl")

    # gate: site non-empty AND detected_protein empty AND sentence has an [S] span
    mask_site_nonempty = ~df["site"].apply(is_empty)
    mask_detp_empty    = df["detected_protein"].apply(is_empty)
    # Quick presence check for [S]...[/S] to avoid parsing everything
    mask_has_S         = df["annotated_sent_text"].astype(str).str.contains(r"\[S\].+?\[/S\]", regex=True, na=False)

    target_mask = mask_site_nonempty & mask_detp_empty & mask_has_S

    df["tion_linked"] = ""
    df.loc[target_mask, "tion_linked"] = df.loc[target_mask, "annotated_sent_text"] \
        .apply(lambda s: "Yes" if matches_tion_patterns_strict(str(s)) else "")

    df.to_excel(OUT_PATH, index=False, engine="openpyxl")

    n_target = int(target_mask.sum())
    n_yes    = int((df["tion_linked"] == "Yes").sum())
    print(f"Saved: {OUT_PATH}")
    print(f"Target rows: {n_target}")
    print(f"Marked 'Yes': {n_yes}")
