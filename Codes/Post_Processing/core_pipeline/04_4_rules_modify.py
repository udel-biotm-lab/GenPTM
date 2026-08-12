"""4_rules_modify.py

Applies the site-to-protein grammar rules.

The heart of Section 3.3.2: dependency/POS-based rules, modeled on the Extended Dependency Graph (EDG) tool, that connect a site to its substrate protein across active, passive, and nominalised sentence forms.

Expects: 3_is_a_pairs.xlsx (step 3).
Produces: 4_site_protein_pairs.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import re
import spacy
import pandas as pd
from pathlib import Path

# ---------------- CONFIG ----------------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/3_is_a_rel.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/4_detected_entity.xlsx"

# ---------------- spaCy -----------------
nlp = spacy.load("en_core_web_sm")

TAG_RE = re.compile(r"\[/?[SP]\]")

#For multi-word issue
def _tag_span_and_start_in_stripped(ann: str, tag: str):
    """
    Returns (span_text, start_index_in_tag_stripped_sentence).
    Uses the tag boundaries so it always targets the correct occurrence.
    """
    m = re.search(rf"\[{tag}\](.*?)\[/{tag}\]", ann or "")
    if not m:
        return None, None
    span = m.group(1)
    # compute start position in the TAG-STRIPPED string
    before_stripped = TAG_RE.sub("", ann[:m.start(1)])
    return span, len(before_stripped)

def _replace_at(clean_text: str, start: int, old: str, new: str):
    """Replace exact substring at start, raise if mismatch."""
    if start is None or old is None:
        return clean_text
    if clean_text[start:start+len(old)] != old:
        # fallback: try to find exact old (rare mismatch due to spacing)
        pos = clean_text.find(old)
        if pos == -1:
            return clean_text
        start = pos
    return clean_text[:start] + new + clean_text[start+len(old):]

def _needs_placeholder(span_text: str) -> bool:
    """True if span is more than one spaCy token (covers IL-2 receptor, Ser-247 sometimes, etc.)."""
    if not span_text:
        return False
    return len([t for t in nlp(span_text) if not t.is_space]) > 1

def _decode_placeholders(text: str, mapping: dict):
    if not text:
        return text
    out = text
    for ph, orig in mapping.items():
        if orig:
            out = out.replace(ph, orig)
    return out

def _all_spans_substring(clean_text: str, target: str):
    """
    Return list of (start,end) for ALL occurrences of target as a substring.
    Uses word-boundary-ish guards so we don't match inside longer words.
    Works for single and multiword targets.
    """
    if not target:
        return []
    pat = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)")
    return [(m.start(), m.end()) for m in pat.finditer(clean_text)]

def _closest_span_to_anchor_substring(ann: str, target_text: str, anchor_text: str):
    """
    Like your old _closest_offset_to_anchor but works for multiword.
    Anchors and targets are found by substring spans in the tag-stripped sentence.
    """
    clean = TAG_RE.sub("", ann)
    targets = _all_spans_substring(clean, target_text)
    if not targets:
        return None
    if not anchor_text:
        return targets[0]
    anchors = _all_spans_substring(clean, anchor_text)
    if not anchors:
        return targets[0]
    anchor_start = anchors[0][0]
    return min(targets, key=lambda sp: abs(sp[0] - anchor_start))

# helpers end here


def _mask_outside_marked(ann: str, tag_letter: str, target: str) -> str:
    
    if not target:
        return TAG_RE.sub("", ann)

    m = re.search(rf"\[{tag_letter}\](.*?)\[/{tag_letter}\]", ann)
    if not m:
        # No such tag — just strip tags and return
        return TAG_RE.sub("", ann)

    before = ann[:m.start(1)]
    marked = m.group(1)            # exact text inside the tag
    after  = ann[m.end(1):]

    # Replace full-token matches only (no letters around).
    # This also catches things like `Tat-associated` because '-' is not \w.
    pat = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)")

    # Use a SYM placeholder so your rules will never consider it equal to `target`
    mask = lambda mo: "§" * len(mo.group(0))

    before = pat.sub(mask, before)
    after  = pat.sub(mask, after)

    # Recombine and remove tags
    masked_annotated = before + marked + after
    return TAG_RE.sub("", masked_annotated)


def _prepare_clean_for_rules(ann: str, site: str, protein: str) -> str:
    """
    Build the exact string to parse so rules apply to the *marked* mention only.
    """
    if "[P]" in ann and "[S]" not in ann and protein:
        return _mask_outside_marked(ann, "P", protein)
    if "[S]" in ann and "[P]" not in ann and site:
        return _mask_outside_marked(ann, "S", site)
    # both tags or none: just strip tags (you already handle both-tags as blank downstream)
    return TAG_RE.sub("", ann)


def _extract_rule_name(trail_text):
    m = re.search(r"matched by '([^']+)'", trail_text or "")
    return m.group(1) if m else "?"

# ---------------- Helpers ----------------
def extract_site_protein(sentence):
    site_match = re.search(r"\[S\](.*?)\[/S\]", sentence)
    protein_match = re.search(r"\[P\](.*?)\[/P\]", sentence)
    site = site_match.group(1) if site_match else None
    protein = protein_match.group(1) if protein_match else None
    clean_sentence = re.sub(r"\[/?[SP]\]", "", sentence)
    return site, protein, clean_sentence

GENERIC_PROTEIN_HEADS = {
    "domain", "domains", "region", "regions", "motif", "motifs", "terminal", "terminals"
}

# capture "X is a part|site of Y (matched by ...)"
REL_LINE_RE = re.compile(
    r"^(?P<a>.+?) is a (?P<kind>part|site) of (?P<b>.+?) \((?P<trail>matched by '.*')\)$"
)

def _first_offset_in_clean(sentence, token_text):
    """Return (start, end) of the FIRST matching token in the clean sentence."""
    clean = re.sub(r"\[/?[SP]\]", "", sentence)
    for tok in nlp(clean):
        if tok.text == token_text:
            return tok.idx, tok.idx + len(tok.text)
    return None

def _all_offsets_in_clean(sentence, token_text):
    """Return list of (start, end) for ALL matching tokens in the clean sentence."""
    clean = TAG_RE.sub("", sentence)
    spans = []
    for tok in nlp(clean):
        if tok.text == token_text:
            spans.append((tok.idx, tok.idx + len(tok.text)))
    return spans

def _closest_offset_to_anchor(ann, target_text, anchor_text):
    """
    Among all offsets of target_text, pick the one closest (by start index)
    to the anchor_text occurrence (e.g., [S] site or [P] protein).
    Falls back to the first match if anchor not found.
    """
    if not target_text:
        return None
    anchor_off = _first_offset_in_clean(ann, anchor_text) if anchor_text else None
    offs = _all_offsets_in_clean(ann, target_text)
    if not offs:
        return None
    if not anchor_off:
        return offs[0]
    anchor_start = anchor_off[0]
    return min(offs, key=lambda span: abs(span[0] - anchor_start))


# ---------------- Your rules (UNCHANGED) ----------------
def two_part_ofs(tok, generic_heads, allowed_pos = {"NOUN", "PROPN"}):
    if tok.pos_ in {"NOUN", "PROPN"} and tok.lemma_ in generic_heads:
        for ch in tok.children:
            if ch.dep_ == "prep" and ch.text in {"of"}:
                for pobj in ch.children:
                    if pobj.dep_ == "pobj" and pobj.pos_ in allowed_pos:
                        return True, pobj.text
    if tok.pos_ in {"NOUN", "PROPN"} and tok.lemma_ in generic_heads:
        for ch in tok.children:
            if ch.dep_ == "compound" and ch.pos_ in allowed_pos:
                return True, ch.text
    return False, None

# --- 1a1 ---
def y_nsubjpass_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            protein_match = site_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif child.dep_ == "nsubjpass" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "nsubjpass" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "nsubjpass" and child.text != protein:
                    y_token = child.text; y_match = True
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "on", "in", "within"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_nsubjpass_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_nsubjpass_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_nsubjpass_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_nsubjpass_verb_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1a2 ---
def y_relcl_acl_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB" and token.dep_ in {"relcl", "acl"}:
            verb = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "on", "in"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            for parent in verb.ancestors:
                match_bool, matched_token = two_part_ofs(parent, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif parent.pos_ in {"NOUN", "PROPN"} and parent.text == protein:
                    protein_match = True
                elif parent.pos_ in {"NOUN", "PROPN"} and parent.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif parent.pos_ in {"NOUN", "PROPN"} and parent.text != protein:
                    y_token = parent.text; y_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_relcl_acl_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_relcl_acl_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_relcl_acl_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_relcl_acl_verb_prep_x')")
    return "\n".join(relations) if relations else None


# --- 1a3 ---
def y_nsubj_aux_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "AUX":
            aux = token
            protein_match = site_match = x_match = y_match = False
            x_token = y_token = None
            for child in aux.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif child.dep_ == "nsubj" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "nsubj" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "nsubj" and child.text != protein:
                    y_token = child.text; y_match = True
            for child in aux.children:
                if child.dep_ == "acomp" and child.pos_ == "ADJ":
                    adj = child
                    for achild in adj.children:
                        if achild.dep_ == "prep" and achild.text in {"at", "on", "in", "within"}:
                            for pobj in achild.children:
                                if pobj.dep_ == "pobj" and pobj.text == site:
                                    site_match = True
                                elif pobj.dep_ == "pobj" and pobj.text != site:
                                    x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_nsubj_aux_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_nsubj_aux_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_nsubj_aux_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_nsubj_aux_verb_prep_x')")
    return "\n".join(relations) if relations else None


# --- 1a4 ---
def y_verb_noun_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            protein_match = site_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif child.dep_ == "compound" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "compound" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "compound" and child.text != protein:
                    y_token = child.text; y_match = True
            if verb.dep_ == "compound" and verb.head.pos_ in {"NOUN", "PROPN"}:
                for child in verb.head.children:
                    if child.dep_ == "prep" and child.text in {"at", "on", "in", "within"}:
                        for pobj in child.children:
                            if pobj.dep_ == "pobj" and pobj.text == site:
                                site_match = True
                            elif pobj.dep_ == "pobj" and pobj.text != site:
                                x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_verb_noun_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_verb_noun_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_verb_noun_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_verb_noun_prep_x')")
    return "\n".join(relations) if relations else None


# --- 1b1 ---
def verb_y_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "on", "in"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            for child in verb.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif child.dep_ == "dobj" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "dobj" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "dobj" and child.text != protein:
                    y_token = child.text; y_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'verb_y_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'verb_y_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'verb_y_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_y_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1b2 ---
def verb_x_prep_y(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"of", "on", "in"}:
                    for pobj in child.children:
                        match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                        if matched_token == protein and match_bool:
                            protein_match = True
                        if pobj.dep_ == "pobj" and pobj.text == protein:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein and match_bool:
                            y_token = matched_token; y_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein:
                            y_token = pobj.text; y_match = True
            for child in verb.children:
                if child.dep_ == "dobj" and child.text == site:
                    site_match = True
                elif child.dep_ == "dobj" and child.text != site:
                    x_token = child.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'verb_x_prep_y')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'verb_x_prep_y')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'verb_x_prep_y')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_x_prep_y')")
    return "\n".join(relations) if relations else None

# --- 1b3 ---
def verb_prep_y_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"to"}:
                    for pobj in child.children:
                        match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                        if matched_token == protein and match_bool:
                            protein_match = True
                        if pobj.dep_ == "pobj" and pobj.lemma_ == protein:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.lemma_ != protein and match_bool:
                            y_token = matched_token; y_match = True
                        elif pobj.dep_ == "pobj" and pobj.lemma_ != protein:
                            y_token = pobj.text; y_match = True
            for child in verb.children:
                if child.dep_ == "prep" and child.pos_ == "ADP":
                    for pobj in child.children:
                        if pobj.lemma_ == site:
                            site_match = True
                        elif pobj.lemma_ != site:
                            x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'verb_prep_y_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'verb_prep_y_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'verb_prep_y_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_prep_y_verb_prep_x')")
    return "\n".join(relations) if relations else None


# --- 1c1 ---
def noun_prep_y_noun_acl_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB" and token.dep_ in {"acl", "relcl", "advcl"}:
            verb = token
            token_head = token.head.text
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "on", "in"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            for parent in verb.ancestors:
                if parent.pos_ == "NOUN" and parent.text == token_head:
                    noun = parent
                    for child in noun.children:
                        if child.dep_ == "prep" and child.text == "of":
                            for pobj in child.children:
                                match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                                if matched_token == protein and match_bool:
                                    protein_match = True
                                elif pobj.dep_ == "pobj" and pobj.text == protein:
                                    protein_match = True
                                elif pobj.dep_ == "pobj" and pobj.text != protein and match_bool:
                                    y_token = matched_token; y_match = True
                                elif pobj.dep_ == "pobj" and pobj.text != protein:
                                    y_token = pobj.text; y_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'noun_prep_y_noun_acl_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'noun_prep_y_noun_acl_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'noun_prep_y_noun_acl_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'noun_prep_y_noun_acl_verb_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1c2 ---
def verb_noun_prep_y_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "NOUN" and token.head.pos_ == "VERB" and token.dep_ == "dobj":
            noun = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for prep in noun.children:
                if prep.dep_ == "prep" and prep.text == "of":
                    for pobj in prep.children:
                        match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                        if matched_token == protein and match_bool:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.text == protein:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein and match_bool:
                            y_token = matched_token; y_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein:
                            y_token = pobj.text; y_match = True
            for prep in noun.head.children:
                if prep.dep_ == "prep" and prep.text in {"at", "in", "on"}:
                    for pobj in prep.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'verb_noun_prep_y_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'verb_noun_prep_y_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'verb_noun_prep_y_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_noun_prep_y_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1c3 ---
def noun_prep_y_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB":
            verb = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "in", "on"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            for child in verb.children:
                if child.dep_ == "nsubj" and child.pos_ == "NOUN":
                    if child.text.lower().endswith(("tion", "ing")):
                        for prep in child.children:
                            if prep.dep_ == "prep" and prep.text.lower() == "of":
                                for pobj in prep.children:
                                    match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                                    if matched_token == protein and match_bool:
                                        protein_match = True
                                    elif pobj.dep_ == "pobj" and pobj.text == protein:
                                        protein_match = True
                                    elif pobj.dep_ == "pobj" and pobj.text != protein and match_bool:
                                        y_token = matched_token; y_match = True
                                    elif pobj.dep_ == "pobj" and pobj.text != protein:
                                        y_token = pobj.text; y_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'noun_prep_y_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'noun_prep_y_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'noun_prep_y_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'noun_prep_y_verb_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1c4 ---
def noun_prep_y_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ in {"NOUN", "PROPN"}:
            noun = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for prep in noun.children:
                if prep.dep_ == "prep" and prep.text == "of":
                    for pobj in prep.children:
                        match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                        if matched_token == protein and match_bool:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.text == protein:
                            protein_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein and match_bool:
                            y_token = matched_token; y_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != protein:
                            y_token = pobj.text; y_match = True
            for prep in noun.children:
                if prep.dep_ == "prep" and prep.text in {"at", "in", "on"}:
                    for pobj in prep.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'noun_prep_y_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'noun_prep_y_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'noun_prep_y_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'noun_prep_y_prep_x')")
    return "\n".join(relations) if relations else None

# --- 1c5 ---
def noun_prep_x_prep_y(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ in {"NOUN", "PROPN"}:
            noun = token
            site_match = protein_match = x_match = y_match = False
            x_token = y_token = None
            for prep in noun.children:
                if prep.dep_ == "prep" and prep.text == "of":
                    for pobj in prep.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
                        for child in pobj.children:
                            if child.dep_ == "prep" and child.text in {"of", "in", "on", "within"}:
                                for pobj2 in child.children:
                                    match_bool, matched_token = two_part_ofs(pobj2, GENERIC_PROTEIN_HEADS)
                                    if matched_token == protein and match_bool:
                                        protein_match = True
                                    elif pobj2.dep_ == "pobj" and pobj2.text == protein:
                                        protein_match = True
                                    elif pobj2.dep_ == "pobj" and pobj2.text != protein and match_bool:
                                        y_token = matched_token; y_match = True
                                    elif pobj2.dep_ == "pobj" and pobj2.text != protein:
                                        y_token = pobj2.text; y_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'noun_prep_x_prep_y')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'noun_prep_x_prep_y')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'noun_prep_x_prep_y')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'noun_prep_x_prep_y')")
    return "\n".join(relations) if relations else None

# --- 1c6 ---
def x_noun_prep_y(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.dep_ == "compound" and token.head.pos_ == "NOUN":
            noun = token.head
            x_token = y_token = None
            site_match = protein_match = x_match = y_match = False
            if token.text == site:
                site_match = True
            elif token.text != site:
                x_token = token.text; x_match = True
            if noun.text.lower().endswith(("tion", "ing")):
                for prep in noun.children:
                    if prep.dep_ == "prep" and prep.text.lower() in {"of", "in", "on"}:
                        for pobj in prep.children:
                            if pobj.dep_ != "pobj":
                                continue
                            match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                            if matched_token == protein and match_bool:
                                protein_match = True; y_token = protein
                            elif pobj.text == protein:
                                protein_match = True; y_token = protein
                            elif pobj.text != protein and match_bool:
                                y_token = matched_token; y_match = True
                            elif pobj.text != protein:
                                y_token = pobj.text; y_match = True
            if site_match and protein_match:
                relations.append(f"{site} is a site of {protein} (matched by 'x_noun_prep_y')")
            elif x_match and y_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'x_noun_prep_y')")
            elif x_match and protein_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'x_noun_prep_y')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'x_noun_prep_y')")
    return "\n".join(relations) if relations else None

# --- 1c7 ---
def y_noun_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.dep_ == "compound" and token.head.pos_ == "NOUN":
            noun = token.head
            x_token = y_token = None
            site_match = protein_match = x_match = y_match = False
            match_bool, matched_token = two_part_ofs(token, GENERIC_PROTEIN_HEADS)
            if matched_token == protein and match_bool:
                protein_match = True
            elif token.text == protein:
                protein_match = True
            elif token.text != protein and match_bool:
                y_token = matched_token; y_match = True
            elif token.text != protein:
                y_token = token.text; y_match = True
            if noun.text.lower().endswith(("tion", "ing")):
                for prep in noun.children:
                    if prep.dep_ == "prep" and prep.text.lower() in {"at", "in", "on"}:
                        for pobj in prep.children:
                            if pobj.dep_ != "pobj":
                                continue
                            if pobj.text == site:
                                site_match = True
                            elif pobj.text != site:
                                x_token = pobj.text; x_match = True
            if site_match and protein_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_noun_prep_x')")
            elif x_match and y_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_noun_prep_x')")
            elif x_match and protein_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_noun_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_noun_prep_x')")
    return "\n".join(relations) if relations else None


# --- 1c8 ---
def verb_noun_y_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []

    def norm(s: str) -> str:
        return (s or "").strip().strip(".,;:()[]{}")

    site_n = norm(site)
    protein_n = norm(protein)

    for token in doc:
        if token.pos_ != "VERB":
            continue

        verb = token
        site_match = protein_match = x_match = y_match = False
        x_token = y_token = None

        # --- X from VERB >prep(at|in|on|within) >pobj ---
        for child in verb.children:
            if child.dep_ == "prep" and child.text.lower() in {"at", "in", "on", "within"}:
                for pobj in child.children:
                    if pobj.dep_ != "pobj":
                        continue
                    pobj_text = norm(pobj.text)
                    if site_n and pobj_text == site_n:
                        site_match = True
                    else:
                        x_token = pobj_text
                        x_match = True

        # --- Y from VERB >dobj NOUN(tion/ing) and NOUN >compound Y ---
        for child in verb.children:
            if child.dep_ == "dobj" and child.pos_ == "NOUN":
                if child.text.lower().endswith(("tion", "ing")):
                    for cmp in child.children:
                        if cmp.dep_ == "compound":
                            cmp_text = norm(cmp.text)
                            if protein_n and cmp_text == protein_n:
                                protein_match = True
                            else:
                                y_token = cmp_text
                                y_match = True

        # --- Keep your original 4-way outputs ---
        if protein_match and site_match:
            relations.append(f"{site} is a site of {protein} (matched by 'verb_noun_y_verb_prep_x')")
        elif protein_match and x_match:
            relations.append(f"{x_token} is a part of {protein} (matched by 'verb_noun_y_verb_prep_x')")
        elif site_match and y_match:
            relations.append(f"{site} is a part of {y_token} (matched by 'verb_noun_y_verb_prep_x')")
        elif y_match and x_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_noun_y_verb_prep_x')")

    return "\n".join(relations) if relations else None


# --- 1c9 ---
def verb_noun_y_something_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []

    def norm(s: str) -> str:
        return (s or "").strip().strip(".,;:()[]{}")

    site_n = norm(site)
    protein_n = norm(protein)

    for token in doc:
        if token.pos_ != "VERB":
            continue

        verb = token
        site_match = protein_match = x_match = y_match = False
        x_token = y_token = None

        # --- X from VERB >prep(at|in|on|within) >pobj ---
        for child in verb.children:
            if child.dep_ == "prep" and child.text.lower() == "of":
                for pobj in child.children:
                    if pobj.dep_ != "pobj":
                        continue
                    pobj_text = norm(pobj.text)
                    if site_n and pobj_text == site_n:
                        site_match = True
                    else:
                        x_token = pobj_text
                        x_match = True


        for child in verb.children:
            if child.dep_ == "dobj" and child.pos_ in {"NOUN", "PROPN"}:
                for cmp in child.children:
                    if cmp.dep_ == "compound":
                        cmp_text = norm(cmp.text)
                        if protein_n and cmp_text == protein_n:
                            protein_match = True
                        else:
                            y_token = cmp_text
                            y_match = True

        # --- Keep your original 4-way outputs ---
        if protein_match and site_match:
            relations.append(f"{site} is a site of {protein} (matched by 'verb_noun_y_something_prep_x')")
        elif protein_match and x_match:
            relations.append(f"{x_token} is a part of {protein} (matched by 'verb_noun_y_something_prep_x')")
        elif site_match and y_match:
            relations.append(f"{site} is a part of {y_token} (matched by 'verb_noun_y_something_prep_x')")
        elif y_match and x_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'verb_noun_y_something_prep_x')")

    return "\n".join(relations) if relations else None

# --- 2a ---
def x_prep_y(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    site_lemma = nlp(site)[0].lemma_ if site else None
    for token in doc:
        x_token = y_token = None
        site_match = protein_match = x_match = y_match = False
        if token.text == site and (token.lemma_ == site_lemma):
            x_token = site; site_match = True
        elif token.text != site:
            x_token = token.text; x_match = True
        for child in token.children:
            if child.dep_ == "prep" and child.text in {"of", "on", "in", "within"}:
                for pobj in child.children:
                    if pobj.dep_ != "pobj":
                        continue
                    match_bool, matched_token = two_part_ofs(pobj, GENERIC_PROTEIN_HEADS)
                    if matched_token == protein and match_bool:
                        protein_match = True; y_token = protein
                    elif pobj.text != protein and match_bool:
                        y_token = matched_token; y_match = True
                    elif pobj.text == protein:
                        protein_match = True; y_token = protein
                    elif pobj.text != protein:
                        y_token = pobj.text; y_match = True
        if site_match and protein_match:
            relations.append(f"{x_token} is a site of {y_token} (matched by 'x_prep_y')")
        elif x_match and y_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'x_prep_y')")
        elif x_match and protein_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'x_prep_y')")
        elif site_match and y_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'x_prep_y')")
    return "\n".join(relations) if relations else None

# --- 3b ---
def y_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    site_lemma = nlp(site)[0].lemma_ if site else None
    for token in doc:
        y_token = x_token = None
        site_match = protein_match = y_match = x_match = False
        match_bool, matched_token = two_part_ofs(token, GENERIC_PROTEIN_HEADS)
        if matched_token == protein and match_bool:
            protein_match = True
        elif token.text != protein and match_bool:
            y_token = matched_token; y_match = True
        elif token.text == protein:
            protein_match = True
        elif token.text != protein:
            y_token = token.text; y_match = True
        for child in token.children:
            if child.dep_ == "prep" and child.text in {"at", "on"}:
                for pobj in child.children:
                    if pobj.dep_ != "pobj":
                        continue
                    if pobj.text == site and (pobj.lemma_ == site_lemma):
                        site_match = True; x_token = site
                    elif pobj.text != site:
                        x_match = True; x_token = pobj.text
        if site_match and protein_match:
            relations.append(f"{site} is a site of {protein} (matched by 'y_prep_x')")
        elif x_match and y_match:
            relations.append(f"{x_token} is a part of {y_token} (matched by 'y_prep_x')")
        elif x_match and protein_match:
            relations.append(f"{x_token} is a part of {protein} (matched by 'y_prep_x')")
        elif site_match and y_match:
            relations.append(f"{site} is a part of {y_token} (matched by 'y_prep_x')")
    return "\n".join(relations) if relations else None

# --- 4a ---
def y_nsubj_verb_prep_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB" and token.tag_ == "VBN":
            verb = token
            protein_match = site_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if matched_token == protein and match_bool:
                    protein_match = True
                elif child.dep_ == "nsubj" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "nsubj" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "nsubj" and child.text != protein:
                    y_token = child.text; y_match = True
            for child in verb.children:
                if child.dep_ == "prep" and child.text in {"at", "on", "in", "within"}:
                    for pobj in child.children:
                        if pobj.dep_ == "pobj" and pobj.text == site:
                            site_match = True
                        elif pobj.dep_ == "pobj" and pobj.text != site:
                            x_token = pobj.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_nsubj_verb_prep_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_nsubj_verb_prep_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_nsubj_verb_prep_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_nsubj_verb_prep_x')")
    return "\n".join(relations) if relations else None



#-------------------4a2----------------------
def y_nsubj_verb_dobj_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.pos_ == "VERB" and token.tag_ == "VBZ":
            verb = token
            protein_match = site_match = x_match = y_match = False
            x_token = y_token = None
            for child in verb.children:
                match_bool, matched_token = two_part_ofs(child, GENERIC_PROTEIN_HEADS)
                if child.dep_ == "nsubj" and child.text == protein:
                    protein_match = True
                elif child.dep_ == "nsubj" and child.text != protein and match_bool:
                    y_token = matched_token; y_match = True
                elif child.dep_ == "nsubj" and child.text != protein:
                    y_token = child.text; y_match = True
            for child2 in verb.children:
                if child2.dep_ == "dobj" and child2.text == site:
                    site_match = True
                elif child2.dep_ == "dobj" and child2.text != site:
                    x_token = child2.text; x_match = True
            if protein_match and site_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_nsubj_verb_dobj_x')")
            elif protein_match and x_match:
                relations.append(f"{x_token} is a part of {protein} (matched by 'y_nsubj_verb_dobj_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a part of {y_token} (matched by 'y_nsubj_verb_dobj_x')")
            elif y_match and x_match:
                relations.append(f"{x_token} is a part of {y_token} (matched by 'y_nsubj_verb_dobj_x')")
    return "\n".join(relations) if relations else None

# --- 4b1 ---
def y_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    for token in doc:
        if token.dep_ == "compound":
            if token.text == protein and token.head.text == site:
                relations.append(f"{site} is a site of {protein} (matched by 'y_x')")
            elif token.text == protein and token.head.pos_ in {"PROPN", "NOUN"}:
                relations.append(f"{token.head.text} is a part of {protein} (matched by 'y_x')")
            elif token.pos_ in {"NOUN", "PROPN"} and token.head.text == site:
                relations.append(f"{site} is a part of {token.text} (matched by 'y_x')")
            else:
                relations.append(f"{token.head.text} is a part of {token.text} (matched by 'y_x')")
    return "\n".join(relations) if relations else None

# --- 4b2 ---
def y_appos_x(site, protein, clean_sentence):
    doc = nlp(clean_sentence)
    relations = []
    site_lemma = nlp(site)[0].lemma_ if site else None
    protein_lemma = nlp(protein)[0].lemma_ if protein else None
    for token in doc:
        if token.dep_ in {"appos", "nmod"}:
            x_token = token.text
            y_token = token.head.text
            x_lemma = token.lemma_
            y_lemma = token.head.lemma_
            site_match = protein_match = x_match = y_match = False
            if site and x_lemma == site_lemma:
                site_match = True
            elif not site:
                x_match = True
            if protein and y_lemma == protein_lemma:
                protein_match = True
            elif not protein:
                y_match = True
            if site_match and protein_match:
                relations.append(f"{site} is a site of {protein} (matched by 'y_appos_x')")
            elif x_match and y_match:
                relations.append(f"{x_token} is a {y_token} (matched by 'y_appos_x')")
            elif x_match and protein_match:
                relations.append(f"{x_token} is a {protein} (matched by 'y_appos_x')")
            elif site_match and y_match:
                relations.append(f"{site} is a {y_token} (matched by 'y_appos_x')")
    return "\n".join(relations) if relations else None

# --- Rule runner (UNCHANGED) ---
def run_all_rules(site, protein, clean_sentence):
    rules = [
        y_nsubjpass_verb_prep_x,
        y_x,
        y_relcl_acl_verb_prep_x,
        y_nsubj_verb_prep_x,
        verb_y_prep_x,
        verb_x_prep_y,
        noun_prep_y_noun_acl_verb_prep_x,
        verb_noun_prep_y_prep_x,
        noun_prep_y_verb_prep_x,
        noun_prep_y_prep_x,
        noun_prep_x_prep_y,
        x_noun_prep_y,
        y_noun_prep_x,
        y_appos_x,
        x_prep_y,
        y_prep_x,
        verb_prep_y_verb_prep_x,
        y_nsubj_aux_verb_prep_x,
        y_verb_noun_prep_x,
        verb_noun_y_verb_prep_x,
        y_nsubj_verb_dobj_x,
        verb_noun_y_something_prep_x
    ]
    results = []
    for rule in rules:
        res = rule(site, protein, clean_sentence)
        if res:
            results.append(res)
    return "\n".join(results) if results else None

# ---------------- Batch over Excel ----------------
df = pd.read_excel(INPUT_XLSX)
if "annotated_sent_text" not in df.columns:
    raise ValueError("Missing column: annotated_sent_text")

df["detected_entity"] = ""   # entity strings only
df["entitiy_offset"]  = ""   # start offsets only (aligned to detected_entity by order)
df["rule"]            = ""   # rule names only (aligned)

for idx, ann in df["annotated_sent_text"].items():
    if not isinstance(ann, str) or ("[S]" not in ann and "[P]" not in ann):
        continue  # only process rows where a site or protein is tagged

    site, protein, _ = extract_site_protein(ann)
    clean_sentence = _prepare_clean_for_rules(ann, site, protein)

    decode_map = {}

    # Use exact tagged span positions so we always replace the correct occurrence
    p_span, p_start = _tag_span_and_start_in_stripped(ann, "P")
    s_span, s_start = _tag_span_and_start_in_stripped(ann, "S")

    site_for_rules = site
    protein_for_rules = protein

    if p_span and _needs_placeholder(p_span):
        clean_sentence = _replace_at(clean_sentence, p_start, p_span, "PROT0")
        decode_map["PROT0"] = p_span
        protein_for_rules = "PROT0"

    if s_span and _needs_placeholder(s_span):
        clean_sentence = _replace_at(clean_sentence, s_start, s_span, "SITE0")
        decode_map["SITE0"] = s_span
        site_for_rules = "SITE0"

    relations_text = run_all_rules(site_for_rules, protein_for_rules, clean_sentence)
    relations_text = _decode_placeholders(relations_text, decode_map)


    if not relations_text:
        continue

    entities = []
    offsets = []
    rules_applied = []

    # Branch 1: SITE-marked row (collect parts that relate to the marked site)
    if "[S]" in ann and "[P]" not in ann and site:
        for line in relations_text.splitlines():
            m = REL_LINE_RE.match(line.strip())
            if not m:
                continue
            a = m.group("a").strip()
            kind = m.group("kind").strip()
            b = m.group("b").strip()
            trail = m.group("trail")
            if kind != "part":
                continue
            if a != site:
                continue
            off = _closest_span_to_anchor_substring(ann, b, site)  # start offset of detected entity
            rule_name = _extract_rule_name(trail)
            entities.append(b)
            offsets.append(str(off[0]) if off else "NA")
            rules_applied.append(rule_name)

    # Branch 2: PROTEIN-marked row (collect parts that belong to the marked protein)
    elif "[P]" in ann and "[S]" not in ann and protein:
        for line in relations_text.splitlines():
            m = REL_LINE_RE.match(line.strip())
            if not m:
                continue
            a = m.group("a").strip()
            kind = m.group("kind").strip()
            b = m.group("b").strip()
            trail = m.group("trail")
            if kind != "part":
                continue
            if b != protein:
                continue
            off = _closest_span_to_anchor_substring(ann, a, protein)   # start offset of detected entity
            rule_name = _extract_rule_name(trail)
            entities.append(a)
            offsets.append(str(off[0]) if off else "NA")
            rules_applied.append(rule_name)

    # (If both tags are present in the same row, we leave it blank by design.)

    if entities:
        df.at[idx, "detected_entity"] = " | ".join(entities)
        df.at[idx, "entitiy_offset"]  = " | ".join(offsets)
        df.at[idx, "rule"]            = " | ".join(rules_applied)

# ---------------- Save ----------------
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
df.to_excel(OUTPUT_XLSX, index=False)
print(f"Wrote detected_entity, entitiy_offset, rule to: {OUTPUT_XLSX}")
