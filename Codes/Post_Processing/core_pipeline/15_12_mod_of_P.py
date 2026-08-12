"""12_mod_of_P.py

Double-checks the modification actually applies.

A rule-based sanity check (spaCy again) that the modification phrase genuinely predicates the associated protein/site, rather than an unrelated nearby mention -- this is what guards against the pathway-enumeration false positives discussed in Section 6.1.

Expects: 11_annot_sent_with_assoc_protein.xlsx (step 14).
Produces: 12_mod_of_P_processed.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import spacy
import re

nlp = spacy.load("en_core_web_sm")

# Load Excel file
df = pd.read_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/11_annot_sent_with_assoc_protein.xlsx")

def check_rule_based_match(sentence, protein):
    clean_sent = re.sub(r"\[/?P\]", "", sentence)
    doc = nlp(clean_sent)

    for token in doc:
        if token.text.lower() != protein.lower():
            continue

        # Rule 1: Passive subject
        if token.dep_ == "nsubjpass" and token.head.pos_ == "VERB":
            return "Yes"

        # Rule 2: Compound of NOUN ending in 'tion'
        if token.dep_ == "compound" and token.head.pos_ in {"NOUN", "PROPN"} and token.head.text.endswith("tion"):
            return "Yes"

        # Rule 3: NOUN(tion) >prep (of|on) >pobj P
        for ancestor in token.ancestors:
            if ancestor.pos_ == "NOUN" and ancestor.text.endswith("tion"):
                for child in ancestor.children:
                    if child.dep_ == "prep" and child.text.lower() in {"of", "on"}:
                        for pobj in child.children:
                            if pobj == token:
                                return "Yes"

        # Rule 4: NOUN(tion) >prep of >pobj X >prep (of|on) >pobj P
        for ancestor in token.ancestors:
            if ancestor.pos_ == "NOUN" and ancestor.text.endswith("tion"):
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

# Apply rules
results = []
for _, row in df.iterrows():
    prot = row.get("protein", "")
    sent = row.get("annotated_sent_text", "")

    if pd.isna(prot) or pd.isna(sent):
        results.append("No")
        continue

    result = check_rule_based_match(sent, prot.strip())
    results.append(result)

df["mod_of_P"] = results

# Save output
df.to_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/12_mod_of_P_processed.xlsx", index=False)
