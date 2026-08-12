"""12_modify.py

An earlier version of the modification-check step, superseded by 12_mod_of_P.py.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import spacy
import re

# Load spaCy model
nlp = spacy.load("en_core_web_sm")

# Load Excel file
df = pd.read_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/11_annot_sent_with_assoc_protein.xlsx")

# Blacklist of -tion nouns that should NOT trigger the rule
TION_BLACKLIST = {
    "activation",
    "transfection",
    # add more as needed
}

def is_valid_tion_noun(token):
    """
    Check if token ends with 'tion' AND is not in blacklist
    """
    text = token.text.lower()
    return text.endswith("tion") and text not in TION_BLACKLIST


def find_protein_token_span(doc, protein_text):
    """Find token span matching the protein string (handles cases like c-Jun, ERK1/2, etc.)"""
    normalized_protein = protein_text.lower().replace(" ", "").replace("-", "")
    for i in range(len(doc)):
        for j in range(i+1, min(i+4, len(doc))+1):
            span = doc[i:j]
            span_text = "".join([t.text for t in span]).lower().replace("-", "")
            if span_text == normalized_protein:
                return span
    return None

def check_rule_based_match(sentence, protein):
    # Clean sentence
    clean_sent = re.sub(r"\[/?P\]", "", sentence)
    doc = nlp(clean_sent)

    # Locate protein span
    protein_span = find_protein_token_span(doc, protein)
    if protein_span is None:
        return "No"

    token = protein_span[-1]  # use the rightmost token

    # Rule 1: Passive subject
    if token.dep_ == "nsubjpass" and token.head.pos_ == "VERB":
        return "Yes"

    # Rule 2: Compound of NOUN/PROPN ending in 'tion'
    if (
        token.dep_ == "compound"
        and token.head.pos_ in {"NOUN", "PROPN"}
        and is_valid_tion_noun(token.head)
    ):
        return "Yes"


    # Rule 3: NOUN(tion) >prep (of|on) >pobj P
    for ancestor in token.ancestors:
        if ancestor.pos_ == "NOUN" and is_valid_tion_noun(ancestor):
            for child in ancestor.children:
                if child.dep_ == "prep" and child.text.lower() in {"of", "on"}:
                    for pobj in child.children:
                        if pobj == token:
                            return "Yes"

    # Rule 4: NOUN(tion) >prep of >pobj X >prep (of|on) >pobj P
    for ancestor in token.ancestors:
        if ancestor.pos_ == "NOUN" and is_valid_tion_noun(ancestor):
            for first_prep in ancestor.children:
                if first_prep.dep_ == "prep" and first_prep.text.lower() == "of":
                    for intermediate in first_prep.children:
                        if intermediate.dep_ == "pobj":
                            for second_prep in intermediate.children:
                                if second_prep.dep_ == "prep" and second_prep.text.lower() in {"of", "on"}:
                                    for final_pobj in second_prep.children:
                                        if final_pobj == token:
                                            return "Yes"

    return "No"

# Apply rule to each row
results = []
for _, row in df.iterrows():
    prot = row.get("protein", "")
    sent = row.get("annotated_sent_text", "")

    if pd.isna(prot) or pd.isna(sent):
        results.append("No")
        continue

    result = check_rule_based_match(sent, prot.strip())
    results.append(result)

# Add results and save
df["mod_of_P"] = results
df.to_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/12_mod_of_P_processed.xlsx", index=False)
