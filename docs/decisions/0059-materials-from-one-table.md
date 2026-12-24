# 0059 — The materials a geological text names come from one table

- Date: 2026-12-24 · Status: accepted · MASTER_PLAN §4.3, §4.4
- Context: the 1:50,000 geological map says what the ground is in free text ("Arenas,
  arcillas y cantos calcáreos"), differently in each sheet, with no permeability class.
- Decision: `config/defaults/materials.yaml` lists the materials, the words that name them
  and how easily each gives water (0-1, expert judgement with its reason). A text's class is
  the mean of its materials, each weighing half the one before. No word, no class.
- Rejected: the 1:200,000 permeability map (one class over a whole farm); a language model
  reading each text (not repeatable, and nothing to check it against).

Copyright (c) 2026 Almoon-D. All rights reserved.
