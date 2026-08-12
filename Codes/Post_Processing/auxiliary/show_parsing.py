"""show_parsing.py

Renders spaCy/benepar parse trees to SVG (see trees_output/), handy for figuring out why a rule in step 3 or 4 did or didn't fire.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


#!/usr/bin/env python3
import spacy, benepar, nltk, svgling
from spacy import displacy
from pathlib import Path

# Load spaCy and benepar
nlp = spacy.load("en_core_web_sm")



nlp.add_pipe("benepar", config={"model": "benepar_en3"})
'''
# Example sentences
sentences = [
    "Akt1 phosphorylates Smad2 at Ser32, Ser75, and Ser100.",
    "We demonstrate that ISGylation of BECN1 at Lys117/Lys224, as well as Lys263, Lys265, and Lys266 serve an important role.",
    "SOCS3 catalyzes K48-linked polyubiquitination of TBK1 at Lys341 and Lys344 and promotes subsequent TBK1 degradation.",
    "S-nitrosylation of PDE5 occurs at Cys220, which is located in the GAFA domain.",
    "Our results thus suggest that a major role of ubiquitin(Phospho-Ser65) is to promote PINK1-mediated phosphorylation of Parkin at Ser(65), leading to maximal activation of Parkin E3 ligase activity.",
    "Mutation of Lys562 in TAK1 leads to a decrease in TAK1 phosphorylation and specific inhibition of the MAPK pathway, but has no effect on formation of the TAK1-containing complex."

]
'''

sentences = [
    "Here, we report that human TIM-3 is palmitoylated by the palmitoyltransferase DHHC9 at residue cysteine 296 (Cys296)."
]

output_dir = Path("trees_output")
output_dir.mkdir(exist_ok=True)


for i, sentence in enumerate(sentences, 1):
    doc = nlp(sentence)
    sent = list(doc.sents)[0]

    # Dependency SVG
    dep_svg = displacy.render(sent, style="dep", jupyter=False)
    Path(output_dir / f"dep_{i}.svg").write_text(dep_svg)


    if hasattr(sent._, "parse_tree"):
        tree = sent._.parse_tree
    elif hasattr(sent._, "parse_string"):
        tree = nltk.Tree.fromstring(sent._.parse_string)
    else:
        tree = sent._.constituent.convert()

    print(f"\nASCII Tree for Sentence {i}:\n")
    tree.pretty_print()

    
    const_svg = svgling.draw_tree(tree)._repr_svg_()
    Path(output_dir / f"const_{i}.svg").write_text(const_svg)

print(f"\n✓ Dependency and constituency trees saved in: {output_dir}")
