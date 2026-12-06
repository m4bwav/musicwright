# 2026-12-05 ACE-Step 1.5 docs harvest

Harvested the official ACE-Step 1.5 docs/en (ACE-Music/ACE-Step-1.5 @ ca1e85f) via harvestwright, three items in technique-harvest (acestep15-docs-prompting, -inference, -training), all adopt-partly. Doc fixes, `scripts/lora_plan.py`, `skills/musicwright/scripts/promptlint.py` + tests. Nothing generated; the REST server was down, so API facts are unverified live.

Left for later (backlog): `mw.py ace-status` (/health, /v1/models, /v1/stats; warn turbo ignores cfg, DCW on), `mw.py gen` REST route always sending batch_size and audio_format, `--dcw` and `--model` flags; retrain the slide LoKr at 500 epochs and rerun the blind test (L-003).
Note: the acestep-music skill exists only in ~/.claude/plugins/.trash, but the comfyui-music description still points to it.
