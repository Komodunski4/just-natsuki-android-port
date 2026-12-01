#!/usr/bin/env python3
import glob
import json
import os
import shutil

ROOT = "/home/im_komod/.gemini/antigravity/scratch/just-natsuki-android-port"
TL_DIR = os.path.join(ROOT, "staged_jn/game/tl/russian")
MANIFEST_PATH = os.path.join(ROOT, "tools/tl_manifest.json")
SEEDED_PATH = os.path.join(ROOT, "tools/tl_seeded.json")
TR_CHUNKS = os.path.join(ROOT, "tr_chunks")


def escape_renpy_str(s):
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            continue
        else:
            out.append(ch)
    return "".join(out)


def main():
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    translations = json.load(open(SEEDED_PATH, encoding="utf-8"))

    tr_files = sorted(glob.glob(os.path.join(TR_CHUNKS, "chunk_*.json")))
    for p in tr_files:
        d = json.load(open(p, encoding="utf-8"))
        translations.update(d)

    missing = [k for k in manifest if k not in translations]
    if missing:
        print(f"WARNING: {len(missing)} manifest keys still missing translations! First 10: {missing[:10]}")

    by_file = {}
    for k, info in manifest.items():
        if k in translations:
            by_file.setdefault(info["file"], []).append((info["line"], info["prefix"], info["suffix"], translations[k]))

    applied = 0
    for rel, edits in sorted(by_file.items()):
        path = os.path.join(TL_DIR, rel)
        lines = open(path, encoding="utf-8").read().splitlines()
        for line_idx, prefix, suffix, tr_text in edits:
            esc = escape_renpy_str(tr_text)
            lines[line_idx] = f'{prefix}"{esc}"{suffix}'
            applied += 1
        open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

    print(f"Applied {applied} Russian translations across {len(by_file)} tl/russian files.")


if __name__ == "__main__":
    main()
