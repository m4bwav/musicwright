---
date: 2026-12-22
op: release
---
# 0.1.77: lora-check from #215, chord names that do not overlap

`scripts/avclip.py` had stayed at 0.1.1 while its home in procwright went to 0.1.2. The three copies (procwright, musicwright, sfxwright) are byte for byte the same file now, and its header says where to change it. Compared on one frame of a 32-chord progression: the old file wrote the small chord names over each other.
