import pandas as pd

# Load the Excel file
file_path = "/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/Step1_New_Palmitoylation_Test.xlsx"
df = pd.read_excel(file_path)

'''
# Ensure sentences end with a period
df['Sentence Text'] = df['Sentence Text'].astype(str).apply(
    lambda x: x.strip() + '.' if x.strip() and not x.strip().endswith('.') else x.strip()
)
'''

df['Sentence'] = df['Sentence'].astype(str).apply(
    lambda x: x.strip() + '.' if x.strip() and not x.strip().endswith('.') else x.strip()
)

# Save the updated file (optional)
df.to_excel("/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/Step1_New_Palmitoylation_Test.xlsx", index=False)

print("Periods added where missing in 'Sentence Text' column.")
