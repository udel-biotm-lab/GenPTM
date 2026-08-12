import pandas as pd
import re

# === File paths ===
sentence_file = "/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Input/Set1_AMPylation.xlsx"
trigger_file = "/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Triggers/Trig_Replace_AMP.xlsx"
output_excel = "/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/Set1_AMPylation_annotation.xlsx"
output_csv = output_excel.replace(".xlsx", ".csv")

# === Load files ===
df = pd.read_excel(sentence_file)
trigger_df = pd.read_excel(trigger_file)

# === Prepare trigger mapping ===
trigger_df.dropna(subset=['Trigger', 'Replaced_String'], inplace=True)
trigger_df.sort_values(by='Trigger', key=lambda x: x.str.len(), ascending=False, inplace=True)
trigger_map = pd.Series(trigger_df.Replaced_String.values, index=trigger_df.Trigger.str.lower()).to_dict()

# === Replace [E]entity[/E] with PROTEIN or SITE ===
def replace_entity_tag(sentence, protein, site):
    match = re.search(r'\[E\](.*?)\[/E\]', sentence)
    if not match:
        return sentence, "No"
    entity_text = match.group(1).strip()
    if isinstance(protein, str) and entity_text.lower() == protein.strip().lower():
        return sentence.replace(match.group(0), "[E]PROTEIN[/E]"), "Yes"
    elif isinstance(site, str) and entity_text.lower() == site.strip().lower():
        return sentence.replace(match.group(0), "[E]SITE[/E]"), "Yes"
    return sentence, "No"

df[['Sentence', 'Entity Replaced']] = df.apply(
    lambda row: replace_entity_tag(row['Sentence'], row.get('Protein'), row.get('Site')),
    axis=1, result_type='expand'
)

# === Replace trigger terms ===
def replace_triggers(sentence, trigger_map):
    original = sentence
    for trigger, repl in trigger_map.items():
        pattern = re.compile(r'\b{}\b'.format(re.escape(trigger)), flags=re.IGNORECASE)
        sentence = pattern.sub(repl, sentence)
    return sentence, "Yes" if sentence != original else "No"

df[['Sentence', 'Trigger Replaced']] = df.apply(
    lambda row: replace_triggers(row['Sentence'], trigger_map),
    axis=1, result_type='expand'
)
#df["Label"] = df["Annotation"].apply(lambda x: 1 if str(x).strip().upper() == "Y" else 0)


# === Save final output ===
df.to_excel(output_excel, index=False)
df.to_csv(output_csv, index=False)

print(f"✅ Excel saved to: {output_excel}")
print(f"✅ CSV saved to:   {output_csv}")
