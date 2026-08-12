"""13_mod_prop.py

Final cleanup pass.

Fills down a confirmed Associated_Protein value to any remaining rows for the same site that were left blank, and writes the finished output.

Expects: 12_mod_of_P_processed.xlsx (step 15).
Produces: 13_mod_of_P_prop.xlsx -- the final result, ready for scoring against Table 2.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd

# Load file
df = pd.read_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/12_mod_of_P_processed.xlsx")

# Fill missing Associated_Protein for rows with non-empty site and empty Associated_Protein
for idx, row in df.iterrows():
    site_val = row.get("site", "")
    assoc_prot = row.get("Associated_Protein", "")
    
    if pd.notna(site_val) and str(site_val).strip() != "" and (pd.isna(assoc_prot) or str(assoc_prot).strip() == ""):
        pmid = row["pmid"]
        # Filter all rows of same PMID
        pmid_block = df[df["pmid"] == pmid].copy()
        
        # Sort by sent_index
        pmid_block = pmid_block.sort_values("sent_index")

        # Flag to check if matched
        found = False

        for _, cand_row in pmid_block.iterrows():
            if cand_row.get("mod_of_P", "") == "Yes":
                protein_val = cand_row.get("protein", "")
                if pd.notna(protein_val) and str(protein_val).strip() != "":
                    df.at[idx, "Associated_Protein"] = protein_val.strip()
                    found = True
                    break  # Priority: take first match in sent_index order

# Save final result
df.to_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/13_mod_of_P_prop.xlsx", index=False)
