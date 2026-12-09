# Recognition 8.8A corpus

- Development: independently authored CC0 lm386-fragment.svg and separate manually specified oracle. It is a symbol-localization exercise, not a functioning amplifier schematic. Tests never import detector templates to create expected answers.
- Private development: the user's local VH-ONE-Schematic-Parts_page_11.png, with independently inspected annotations in local-lm386.oracle.json. Source redistribution permission is not established; original image, baseline OCR output and local screenshots remain in ignored build evidence. Tests do not require this private file.
- Diagnostic validation: unmodified OpAmp.jpg by KjellElec, public-domain dedication, manually annotated component subset. Inspected during development; this is not an untouched evaluation set.
- Evaluation: unmodified Op-Amp Summing Amplifier.svg by Inductiveload, public-domain dedication. First executed after detector feature freeze e448cd8, using the explicit --evaluate-holdout option. The existing importer rejected its defs element. This unsuccessful import remains an evaluation failure; the detector was not tuned to it. It is no longer an unused holdout.

Provenance, hashes and split assignments are in sources.json. Source permission pages:

- https://commons.wikimedia.org/wiki/File:OpAmp.jpg
- https://commons.wikimedia.org/wiki/File:Op-Amp_Summing_Amplifier.svg

Earlier licensed real-world fixtures remain under tests/fixtures/net_real. They already informed previous development and are regression/development evidence rather than untouched holdouts. Synthetic and private-source measurements must not be advertised as broad real-world recognition accuracy.
