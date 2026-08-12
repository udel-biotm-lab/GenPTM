"""3_is_a_extractor.py

Extracts is-a / apposition pairs.

Runs a spaCy dependency parse over each sentence to catch constructions like 'the site, S148,' that tie a generic mention to a specific residue.

Expects: 2_conj_modified.xlsx (step 2).
Produces: 3_is_a_pairs.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import re
import pandas as pd
import spacy
from pathlib import Path

# --- CONFIG ---
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/2_conj_add.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/3_is_a_rel.xlsx"

# Load spaCy (use your existing model)
nlp = spacy.load("en_core_web_sm")

# -------- tag parsing helpers --------
OPEN_S, CLOSE_S = "[S]", "[/S]"
OPEN_P, CLOSE_P = "[P]", "[/P]"

def extract_clean_text_spans(annotated: str):
    """
    From an annotated string with [S]...[/S] and/or [P]...[/P],
    return (clean_text, site_spans, protein_spans) where spans are
    0-based [start, end) character offsets in the clean_text.
    """
    if not isinstance(annotated, str):
        return "", [], []
    text = annotated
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

def token_overlaps_any_span(tok, spans):
    """True if token char span overlaps any span in spans (all in same clean_text)."""
    t0, t1 = tok.idx, tok.idx + len(tok)
    for s0, s1 in spans:
        if not (t1 <= s0 or t0 >= s1):
            return True
    return False

# -------- is_a rule helpers (exactly your rules A/B/C) --------
VALID_POS = {"NOUN", "PROPN"}

def pick_word(tok):
    """
    Return a single-token 'word' to output:
    - if tok is NOUN/PROPN, return tok
    - else prefer a NOUN/PROPN child (covers some 'as' or head shapes)
    """
    if tok.pos_ in VALID_POS:
        return tok
    for ch in tok.children:
        if ch.pos_ in VALID_POS:
            return ch
    return None

def collect_pairs_by_rules(doc):
    """
    Apply your three rules and return list of (generic_tok, specific_tok) spaCy tokens.
    - Rule A: is_a_attr (specific attr with AUX 'be'; subj=specific, attr=generic)
    - Rule B: is_a_appos (generic head with appos/compound child = specific)
    - Rule C: is_a_as (X as Y) → Y=generic, X=specific
    """
    pairs_ids = set()
    token_pairs = []

    # --- Rule A ---
    for tok in doc:
        if tok.pos_ in VALID_POS and tok.dep_ == "attr":
            aux = None
            for anc in tok.ancestors:
                if anc.pos_ == "AUX":
                    aux = anc
                    break
            if not aux:
                continue
            subj = None
            for ch in aux.children:
                if ch.dep_ == "nsubj":
                    subj = ch
                    break
            if subj:
                generic = tok
                specific = subj
                key = (id(generic), id(specific))
                if key not in pairs_ids:
                    pairs_ids.add(key)
                    token_pairs.append((generic, specific))

    # --- Rule B ---
    for tok in doc:
        if tok.pos_ in VALID_POS:
            for ch in tok.children:
                if ch.dep_ in {"appos", "compound", "conj"} and ch.pos_ in VALID_POS:
                    generic = tok
                    specific = ch
                    key = (id(generic), id(specific))
                    if key not in pairs_ids:
                        pairs_ids.add(key)
                        token_pairs.append((generic, specific))
    
    # --- Rule B1 ---
    for tok in doc:
        if tok.pos_ in VALID_POS:
            for ch in tok.children:
                if ch.dep_ in {"nummod", "amod"} and ch.pos_ in {"NUM", "PROPN"}:
                    generic = ch
                    specific = tok
                    key = (id(generic), id(specific))
                    if key not in pairs_ids:
                        pairs_ids.add(key)
                        token_pairs.append((generic, specific))
    
    # --- Rule 1a: two_is_a_appos ---

        # --- Rule 1a: two_is_a_appos (keep separate) ---
    # Pattern:
    #   NOUN >relcl AUX
    #   AUX >attr Y
    #   NOUN >(appos|nmod) X
    # Action: X >> is_a >> Y
    for head_noun in doc:
        if head_noun.pos_ != "NOUN":
            continue

        # relcl child that's an auxiliary/verb (often "is/was/been")
        aux = next((c for c in head_noun.children
                    if c.dep_ == "relcl" and c.pos_ in {"AUX", "VERB"}), None)
        if aux is None:
            continue

        # Y = attr under that AUX; must be a nominal class
        y = next((c for c in aux.children
                  if c.dep_ == "attr" and c.pos_ in VALID_POS), None)
        if y is None:
            continue

        # X = an appos/nmod child (e.g., Lys-75) of the NOUN anchor (e.g., residue)
        for x in (c for c in head_noun.children
                  if c.dep_ in {"appos", "nmod"} and c.pos_ in VALID_POS):
            generic = y     # class
            specific = x    # instance
            key = (id(generic), id(specific))
            if key not in pairs_ids:
                pairs_ids.add(key)
                token_pairs.append((generic, specific))




    # --- Rule C ---
    for prep in doc:
        if prep.dep_ == "prep" and prep.lemma_ == "as":
            head = prep.head
            if head.pos_ not in VALID_POS:
                continue
            pobj = next((c for c in prep.children if c.dep_ == "pobj" and c.pos_ in VALID_POS), None)
            if pobj is None:
                continue
            generic = pobj
            specific = head
            key = (id(generic), id(specific))
            if key not in pairs_ids:
                pairs_ids.add(key)
                token_pairs.append((generic, specific))
    
    # --- Rule D: X identified as Y ---
    # Pattern:
    #   VERB >nsubjpass X
    #   VERB >prep(as) PREP
    #   PREP >pobj Y
    # Action: X >> is_a >> Y
    for prep in doc:
        if prep.dep_ == "prep" and prep.lemma_ == "as":
            v = prep.head
            # Ensure the governing head is a VERB (the "same VERB" constraint)
            if v.pos_ != "VERB":
                continue

            # Y: pobj of "as", must be NOUN/PROPN
            y = next((c for c in prep.children
                      if c.dep_ == "pobj" and c.pos_ in VALID_POS), None)
            if y is None:
                continue

            # X: passive subject of the same VERB, must be NOUN/PROPN
            x = next((c for c in v.children
                      if c.dep_ == "nsubjpass" and c.pos_ in VALID_POS), None)
            if x is None:
                continue

            generic = y    # Y is the class
            specific = x   # X is the instance
            key = (id(generic), id(specific))
            if key not in pairs_ids:
                pairs_ids.add(key)
                token_pairs.append((generic, specific))


    return token_pairs

def extract_words_for_tagged_entity(doc, tagged_spans):
    """
    Keep only pairs where ONE SIDE overlaps the tagged entity span(s).
    If SPECIFIC overlaps tagged spans -> output GENERIC.word
    If GENERIC overlaps tagged spans -> output SPECIFIC.word
    Returns list of (word_text, start_char).
    """
    results = []
    seen = set()
    for generic, specific in collect_pairs_by_rules(doc):
        generic_overlaps = token_overlaps_any_span(generic, tagged_spans)
        specific_overlaps = token_overlaps_any_span(specific, tagged_spans)

        if not (generic_overlaps or specific_overlaps):
            continue

        if specific_overlaps and not generic_overlaps:
            # X is a [entity]  -> take X = generic
            head = pick_word(generic)
        elif generic_overlaps and not specific_overlaps:
            # [entity] is a X  -> take X = specific
            head = pick_word(specific)
        else:
            # both/neither overlap -> skip to stay precise
            head = None

        if head:
            key = (head.text, head.idx)
            if key not in seen:
                seen.add(key)
                results.append(key)

    return results

# -------- main --------
df = pd.read_excel(INPUT_XLSX)
if "annotated_sent_text" not in df.columns:
    raise ValueError("Missing column: annotated_sent_text")

df["is_a"] = ""
df["is_a_start_offset"] = ""

rows = []
spans_list = []   # spans-of-interest per row (either [S]... or [P]..., or both if present)

for idx, ann in df["annotated_sent_text"].items():
    if not isinstance(ann, str):
        continue
    if "[S]" in ann or "[P]" in ann:
        clean, s_spans, p_spans = extract_clean_text_spans(ann)
        # In your per-row pipeline, typically only one entity is tagged.
        # If both appear, allow both as anchors.
        spans = s_spans + p_spans
        rows.append((idx, clean))
        spans_list.append(spans)

# Parse in batch
docs = list(nlp.pipe((clean for _, clean in rows), disable=["ner", "textcat"]))

for (idx, clean), spans, doc in zip(rows, spans_list, docs):
    if not clean or not spans:
        continue
    words = extract_words_for_tagged_entity(doc, spans)  # [(text, start_char)]
    if words:
        df.at[idx, "is_a"] = " | ".join(t for t, _ in words)
        df.at[idx, "is_a_start_offset"] = " | ".join(str(s) for _, s in words)

# Save
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
df.to_excel(OUTPUT_XLSX, index=False)
print(f"Saved with is_a columns: {OUTPUT_XLSX}")
