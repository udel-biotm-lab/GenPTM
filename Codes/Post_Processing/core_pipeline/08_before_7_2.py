"""before_7_2.py

Collects group-level protein sets.

For each (PMID, sentence) group, gathers the proteins already associated in that group, normalising trigger words with spaCy along the way.

Expects: 7_1_flagged.xlsx (step 7).
Produces: 7_2_group_proteins.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3
import re
import pandas as pd
import numpy as np
from collections import defaultdict
from pathlib import Path
import spacy
from typing import Dict, Tuple, List

# -------- paths --------
SRC_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_1_tion_linked.xlsx"
OUT_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_2_tion_linked_protein_filled.xlsx"

# -------- helpers --------
TAG_RE = re.compile(r"\[/?[SP]\]")

def strip_tags(text: str) -> str:
    """Remove [S][/S] and [P][/P] tags only; keep everything else."""
    return TAG_RE.sub("", str(text) if text is not None else "")

def norm_key(pmid, sent_index):
    """Normalize (pmid, sent_index) so all rows of a sentence group share the same key."""
    pmid_str = "" if pd.isna(pmid) else str(pmid).strip()
    try:
        sent_idx = "" if pd.isna(sent_index) else int(sent_index)
    except Exception:
        sent_idx = "" if pd.isna(sent_index) else str(sent_index).strip()
    return (pmid_str, sent_idx)

def get_group_proteins_from_column(rows_df) -> List[str]:
    """Collect non-empty 'protein' values from a sentence group, preserving order."""
    proteins, seen = [], set()
    for _, r in rows_df.iterrows():
        p = str(r.get("protein", "") or "").strip()
        if p and p not in seen:
            seen.add(p)
            proteins.append(p)
    return proteins

# ---------------- spaCy setup ----------------
def load_nlp():
    try:
        return spacy.load("en_core_web_sm", disable=["ner", "textcat", "entity_ruler"])
    except OSError as e:
        raise SystemExit(
            "spaCy model 'en_core_web_sm' not found. Install it via:\n"
            "  python -m spacy download en_core_web_sm"
        ) from e

# ---------------- triggers & objects ----------------
def _norm_trigger(s: str) -> str:
    return re.sub(r"[\s\-]+", "", s.lower())

TRIGGER_LEMMAS = {
    "enhance", "diminish", "regulate", "increase", "decrease",
    _norm_trigger("up-regulate"), _norm_trigger("down-regulate"),
    # optional nearby variants:
    "upregulate", "downregulate", "promote", "suppress", "inhibit", "impair", "augment", "reduce", "shift",
}

OBJECT_LEMMAS = {"function", "activity", "activation", "distribution"}

def is_trigger(tok) -> bool:
    lemma = tok.lemma_.lower() if tok.lemma_ else tok.text.lower()
    norm = _norm_trigger(lemma)
    return tok.pos_ in ("VERB", "AUX") and (norm in TRIGGER_LEMMAS or lemma in TRIGGER_LEMMAS)

def trigger_with_dobj_object_tokens(doc) -> List["spacy.tokens.Token"]:
    """Return dobj/obj tokens whose head is a trigger verb and whose lemma ∈ OBJECT_LEMMAS."""
    hits = []
    for tok in doc:
        if is_trigger(tok):
            for ch in tok.children:
                if ch.dep_ in ("dobj", "obj") and (ch.lemma_.lower() in OBJECT_LEMMAS):
                    hits.append(ch)
    return hits

# ---------------- surface patterns using the ACTUAL dobj ----------------
def noun_flex_regex(lemma: str) -> str:
    """Allow simple plural forms: activity/activities, function(s), activation(s)."""
    lemma = re.sub(r"[^\w-]", "", (lemma or "").lower())
    if lemma.endswith("y"):
        return rf"(?:{re.escape(lemma)}|{re.escape(lemma[:-1])}ies)"
    elif lemma.endswith("s"):
        base = lemma[:-1]
        return rf"(?:{re.escape(base)}|{re.escape(lemma)})"
    else:
        return rf"(?:{re.escape(lemma)}|{re.escape(lemma)}s)"

def build_surface_checkers_from_dobj(dobj_tok: "spacy.tokens.Token", protein: str):
    """Two regexes from the dobj lemma: '<dobj>(flex) of PROT' and 'PROT <dobj>(flex)'."""
    head = (dobj_tok.lemma_ or dobj_tok.text).lower()
    head_re = noun_flex_regex(head)
    prot_esc = re.escape(protein)
    pat_of  = re.compile(rf"\b{head_re}\b\s+of\s+{prot_esc}\b", re.IGNORECASE)
    pat_pfx = re.compile(rf"\b{prot_esc}\b\s+{head_re}\b", re.IGNORECASE)
    return pat_of, pat_pfx, head

def proteins_by_surface_with_dobj(clean_sentence: str, proteins: List[str], dobj_tokens: List["spacy.tokens.Token"]) -> List[str]:
    """Attach proteins via surface patterns built from each dobj lemma."""
    hits, seen = [], set()
    for dtok in dobj_tokens:
        for p in proteins:
            pat_of, pat_pfx, _ = build_surface_checkers_from_dobj(dtok, p)
            if pat_of.search(clean_sentence) or pat_pfx.search(clean_sentence):
                if p not in seen:
                    seen.add(p)
                    hits.append(p)
    return hits

if __name__ == "__main__":
    # Load
    df = pd.read_excel(SRC_PATH, engine="openpyxl")
    out = df.copy()

    # Group sentences
    groups = defaultdict(list)
    for i, r in out.iterrows():
        groups[norm_key(r.get("pmid"), r.get("sent_index"))].append(i)

    # Targets: tion_linked == "Yes" AND detected_protein empty
    mask_yes = out["tion_linked"].astype(str).str.strip().eq("Yes")
    mask_detp_empty = out["detected_protein"].astype(str).str.strip().isin(["", "nan"])
    target_idx = out.index[mask_yes & mask_detp_empty]

    # spaCy
    nlp = load_nlp()
    doc_cache: Dict[Tuple[str, int], object] = {}

    # ---- change counter ----
    changed_indices = []

    for idx in target_idx:
        row = out.loc[idx]
        key = norm_key(row.get("pmid"), row.get("sent_index"))
        group_rows = out.loc[groups[key]]

        proteins = get_group_proteins_from_column(group_rows)
        if not proteins:
            continue

        clean_sent = strip_tags(row.get("annotated_sent_text", ""))
        if not clean_sent.strip():
            continue

        # parse once per sentence
        if key not in doc_cache:
            doc_cache[key] = nlp(clean_sent)
        doc = doc_cache[key]

        # Gate: TRIGGER verb + dobj ∈ {function, activity, activation}
        dobj_tokens = trigger_with_dobj_object_tokens(doc)
        if not dobj_tokens:
            continue

        # Surface attach using the actual dobj lemma(s)
        matches = proteins_by_surface_with_dobj(clean_sent, proteins, dobj_tokens)
        if not matches:
            continue

        # Only write if we actually produce a non-empty value
        new_val = " | ".join(matches).strip()
        if new_val:
            out.at[idx, "detected_protein"] = new_val

            prev_rule = "" if pd.isna(out.at[idx, "protein_rule"]) else str(out.at[idx, "protein_rule"])
            dobj_heads = ",".join(sorted({(t.lemma_ or t.text).lower() for t in dobj_tokens}))
            rule_tag = f"action_on_S_affects_P"
            out.at[idx, "protein_rule"] = (prev_rule + " | " if prev_rule.strip() else "") + rule_tag

            changed_indices.append(idx)

    # Save
    Path(OUT_PATH).parent.mkdir(parents=True, exist_ok=True)
    out.to_excel(OUT_PATH, index=False, engine="openpyxl")

    # Report how many rows changed
    print(f"Saved: {OUT_PATH}")
    print(f"Rows changed: {len(changed_indices)}")
