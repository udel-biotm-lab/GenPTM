import pandas as pd

# Load the Excel file
file_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/row_site_gene_sep.xlsx"
df = pd.read_excel(file_path)

# Remove: SUMO, SUMO1, SUMO-1, SUMO_1, SUMO 1, SUMO2/3, etc., UFM1 (any case/spacing),
# and the long form "ubiquitin-fold modifier 1" (with hyphen/space variants).
PAT_REMOVE = r'''(?ix)
    (?<![A-Za-z0-9_])
    (             # SUMO, SUMO1, SUMO-1, SUMO_1, SUMO 1, SUMO2/3
      ufm(?:[-_ ]?1)                     # UFM1, UFM-1, UFM 1 (not bare "UFM")
      | ubiquitin[-\s]*fold\s*modifier\s*[-\s]?1   # "ubiquitin-fold modifier 1" (any spacing/hyphens)
    )
    (?![A-Za-z0-9_])
'''

def filter_out_sumo_genes(df):
    mask = df['gene'].astype(str).str.contains(PAT_REMOVE, regex=True, na=False)
    return df[~mask]

# Apply the filter
df_filtered = filter_out_sumo_genes(df)

# Save the filtered DataFrame to a new Excel file
output_file = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/updated_row_site_gene_sep.xlsx"
df_filtered.to_excel(output_file, index=False)
print(f"Filtered data saved to: {output_file}")
