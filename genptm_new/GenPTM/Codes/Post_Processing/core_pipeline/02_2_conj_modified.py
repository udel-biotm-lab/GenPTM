"""2_conj_modified.py

Expands conjunction lists.

Catches sentences like 'X and Y were ubiquitinated' and splits them so each conjunct is treated as its own modified entity.

Expects: 1_annot_sent.xlsx (step 1).
Produces: 2_conj_modified.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import numpy as np
import re
import spacy

# --- CONFIG ---
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/1_annot_sent.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/2_conj_add.xlsx"

# Load
df = pd.read_excel(INPUT_XLSX)

# Normalize column names (lowercase)
df = df.rename(columns={c: c.lower() for c in df.columns})

# Ensure required columns
required = {"sent_text", "instance_no"}
missing = required - set(df.columns)
if missing:
    raise ValueError(f"Required columns missing: {missing}")

# Ensure optional
if "protein" not in df.columns:
    df["protein"] = np.nan
if "site" not in df.columns:
    df["site"] = np.nan

# Types
df["instance_no"] = pd.to_numeric(df["instance_no"], errors="coerce")

# ---------- helpers ----------
def find_ordered_spans(sentence: str, mentions_ordered):
    """
    Given a sentence and ordered mentions [(idx, text, tag, row_idx)],
    find left-to-right spans for each mention surface string.
    Returns dict: row_idx -> (start, end) in the original sentence.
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

        # Try case-sensitive first from current cursor
        m = re.search(patt, sentence[start_idx:])
        if not m:
            # fallback to case-insensitive
            m = re.search(patt, sentence[start_idx:], flags=re.IGNORECASE)

        if not m:
            spans_by_row[row_idx] = None
            continue

        abs_start = start_idx + m.start()
        abs_end   = start_idx + m.end()
        spans_by_row[row_idx] = (abs_start, abs_end)

        # advance cursor to avoid re-hitting earlier text
        start_idx = abs_end

    return spans_by_row

def annotate_row_with_span(sentence: str, span, tag):
    """
    Wrap exactly one span with entity tags, preserving the original text.
    tag: 'P' -> [P] ... [/P], 'S' -> [S] ... [/S]
    """
    if not isinstance(sentence, str) or not span:
        return sentence
    s, e = span
    open_tag, close_tag = ("[P]", "[/P]") if tag == "P" else ("[S]", "[/S]")
    return sentence[:s] + open_tag + sentence[s:e] + close_tag + sentence[e:]

def build_per_row_annotations(group: pd.DataFrame) -> pd.DataFrame:
    """
    For all rows sharing the same sent_text:
      - resolve spans by instance_no (left-to-right)
      - for each row, wrap only that row's entity with [P]...[/P] or [S]...[/S]
      - OVERWRITE 'annotated_sent_text' (no join to avoid column collisions)
    """
    sentence = group.iloc[0]["sent_text"]

    mentions = []
    for ridx, row in group.iterrows():
        inst = row["instance_no"]
        inst_key = float("inf") if pd.isna(inst) else inst  # handle NaNs
        prot = row.get("protein", np.nan)
        site = row.get("site", np.nan)

        if isinstance(prot, str) and prot.strip():
            mentions.append((inst_key, prot.strip(), "P", ridx))
        elif isinstance(site, str) and site.strip():
            mentions.append((inst_key, site.strip(), "S", ridx))
        else:
            mentions.append((inst_key, None, None, ridx))

    mentions.sort(key=lambda x: (x[0], "" if x[1] is None else x[1]))
    spans_by_row = find_ordered_spans(sentence, mentions)

    ann_values = []
    ann_index = []
    for ridx, row in group.iterrows():
        prot = row.get("protein", np.nan)
        site = row.get("site", np.nan)

        if isinstance(prot, str) and prot.strip():
            tag = "P"
        elif isinstance(site, str) and site.strip():
            tag = "S"
        else:
            tag = None

        span = spans_by_row.get(ridx, None)
        annotated = sentence if (tag is None or span is None) else annotate_row_with_span(sentence, span, tag)

        ann_values.append(annotated)
        ann_index.append(ridx)

    group = group.copy()
    group.loc[ann_index, "annotated_sent_text"] = ann_values
    return group

# ---------- build per-row annotated sentences ----------
result = (
    df.groupby("sent_text", dropna=False, group_keys=False)
      .apply(build_per_row_annotations)
      .sort_index()
)

# ---------- conj: Yes/No WITH propagation across the whole chain ----------
OPEN_S, CLOSE_S = "[S]", "[/S]"
OPEN_P, CLOSE_P = "[P]", "[/P]"

def extract_clean_text_spans(annotated: str):
    """
    Remove tags, return (clean_text, site_spans, protein_spans) in clean_text coords.
    """
    if pd.isna(annotated):
        return "", [], []
    text = str(annotated)
    i = 0
    clean_chars = []
    site_spans, prot_spans = [], []
    in_site = in_prot = False
    s_start = p_start = None

    while i < len(text):
        if text.startswith(OPEN_S, i):
            in_site = True
            s_start = len(clean_chars)
            i += len(OPEN_S)
            continue
        if text.startswith(CLOSE_S, i):
            if in_site:
                site_spans.append((s_start, len(clean_chars)))
            in_site = False
            s_start = None
            i += len(CLOSE_S)
            continue

        if text.startswith(OPEN_P, i):
            in_prot = True
            p_start = len(clean_chars)
            i += len(OPEN_P)
            continue
        if text.startswith(CLOSE_P, i):
            if in_prot:
                prot_spans.append((p_start, len(clean_chars)))
            in_prot = False
            p_start = None
            i += len(CLOSE_P)
            continue

        clean_chars.append(text[i])
        i += 1

    return "".join(clean_chars), site_spans, prot_spans

# Parse with spaCy once
nlp = spacy.load("en_core_web_sm")

# Initialize all to "No"
result["conj"] = "No"

# Grouping scope for conj propagation:
# prefer (pmid, sent_index, sent_text) if pmid/sent_index exist; else just sent_text
grp_cols = []
for c in ("pmid", "sent_index"):
    if c in result.columns:
        grp_cols.append(c)
grp_cols.append("sent_text")
grouped = result.groupby(grp_cols, dropna=False)

def span_for_row(annotated: str):
    """
    Return (clean_text, single_span) where span is the site/protein span
    for that row in clean-text coords.
    """
    clean, s_spans, p_spans = extract_clean_text_spans(annotated)
    if s_spans and not p_spans:
        span = s_spans[0]
    elif p_spans and not s_spans:
        span = p_spans[0]
    else:
        span = (s_spans + p_spans)[0] if (s_spans or p_spans) else None
    return clean, span

def token_overlaps_span(tok, span):
    if not span:
        return False
    t0, t1 = tok.idx, tok.idx + len(tok)
    s0, s1 = span
    return not (t1 <= s0 or t0 >= s1)

for key, g in grouped:
    if g["annotated_sent_text"].isna().all():
        continue

    # Clean text should be identical across rows in the group (tags removed)
    clean0, _ = span_for_row(g["annotated_sent_text"].iloc[0])
    if not clean0:
        continue

    # Collect each row's single entity span (site or protein) in clean-text coords
    spans = {}
    for ridx, ann in g["annotated_sent_text"].items():
        _, sp = span_for_row(ann if isinstance(ann, str) else "")
        spans[ridx] = sp

    # Parse once per sentence
    doc = nlp(clean0)

    # Map tokens to the row index whose span they overlap
    def tok_to_row(tok):
        for ridx, sp in spans.items():
            if token_overlaps_span(tok, sp):
                return ridx
        return None

    # Build undirected edges between rows connected by conj/appos
    edges = []
    solo_yes = set()  # rows overlapping a conj/appos token whose counterpart isn't annotated
    for tok in doc:
        if tok.dep_ in {"conj", "appos"}:
            a = tok_to_row(tok)       # dependent
            b = tok_to_row(tok.head)  # head (anchor)
            if a is not None and b is not None and a != b:
                edges.append((a, b))
            elif a is not None:
                solo_yes.add(a)
            elif b is not None:
                solo_yes.add(b)

    # Find connected components and mark entire chains as Yes
    yes_nodes = set(solo_yes)
    if edges:
        adj = {}
        for i, j in edges:
            adj.setdefault(i, set()).add(j)
            adj.setdefault(j, set()).add(i)

        seen = set()
        for start in adj:
            if start in seen:
                continue
            comp = set()
            stack = [start]
            while stack:
                u = stack.pop()
                if u in seen:
                    continue
                seen.add(u)
                comp.add(u)
                stack.extend(adj.get(u, ()))
            yes_nodes |= comp  # mark the entire chain/component

    if yes_nodes:
        result.loc[result.index.isin(yes_nodes), "conj"] = "Yes"

# ---------- Save ----------
result.to_excel(OUTPUT_XLSX, index=False)
print(f"Annotated file written to: {OUTPUT_XLSX}")
