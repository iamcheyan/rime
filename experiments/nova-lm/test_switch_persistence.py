#!/usr/bin/env python3
"""Guard persistence of Nova and Japanese model switch state."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
text = (ROOT / "default.custom.yaml").read_text(encoding="utf-8")
match = re.search(r"(?m)^  switcher/save_options:\s*\n((?:    - [^\n]+\n)*)", text)
assert match, "default.custom.yaml must define switcher/save_options"
saved = {line.strip()[2:] for line in match.group(1).splitlines()}
assert {"sbzr_nova_on", "jp_gpt2_on"} <= saved, saved

# Ensure each persisted option exists in its schema so Rime can serialize it.
schema_options = {
    "sbzr_nova_on": ["sbzr.schema.yaml", "sbzr_pinyin.schema.yaml"],
    "jp_gpt2_on": ["jaroomaji.schema.yaml"],
}
for option, schemas in schema_options.items():
    for schema in schemas:
        schema_text = (ROOT / schema).read_text(encoding="utf-8")
        assert re.search(rf"(?m)^  - name: {re.escape(option)}$", schema_text), (option, schema)
print("Model switch persistence PASS: Nova and Japanese model options are saved")
