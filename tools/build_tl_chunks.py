#!/usr/bin/env python3
import glob
import json
import os
import re
from collections import Counter

ROOT = "/home/im_komod/.gemini/antigravity/scratch/just-natsuki-android-port"
TL_DIR = os.path.join(ROOT, "staged_jn/game/tl/russian")
MAS_TL_DIR = "/home/im_komod/.gemini/antigravity/scratch/mas-android-port/SRC/staged_mas/game/tl/russian"
CHUNKS_DIR = os.path.join(ROOT, "tl_chunks")
TR_CHUNKS_DIR = os.path.join(ROOT, "tr_chunks")
MANIFEST_PATH = os.path.join(ROOT, "tools/tl_manifest.json")
SEEDED_PATH = os.path.join(ROOT, "tools/tl_seeded.json")

LINE_RE = re.compile(r'^(    (?:[A-Za-z_][A-Za-z0-9_ ]*\s+)?)"((?:\\.|[^"\\])*)"(\s*(?:nointeract)?\s*)$')
NEW_RE = re.compile(r'^    new "((?:\\.|[^"\\])*)"\s*$')

# Put UI/core/minigames/poems/outfits/intro first, then dialogues & topics
FILE_PRIORITY = [
    "common.rpy",
    "screens.rpy",
    "preferences.rpy",
    "splash.rpy",
    "script.rpy",
    "aa_early/zz_extra_tl_keys.rpy",
    "script-poems.rpy",
    "outfits.rpy",
    "custom-music.rpy",
    "random_music.rpy",
    "activity.rpy",
    "atmosphere.rpy",
    "definitions.rpy",
    "script-ch30.rpy",
    "script-introduction.rpy",
    "script-blackjack.rpy",
    "script-snap.rpy",
    "script-headpats.rpy",
    "script-compliments.rpy",
    "script-admissions.rpy",
    "script-apologies.rpy",
    "script-greetings.rpy",
    "script-farewells.rpy",
    "script-idles.rpy",
    "script-jokes.rpy",
    "script-events.rpy",
    "script-topics.rpy",
]


def extract_vars_tags(s):
    # Remove escaped [[ before extracting [vars]
    s_no_esc = s.replace("[[", "")
    vars_c = Counter(re.findall(r'\[([^\]]+)\]', s_no_esc))
    s_no_esc_brace = s.replace("{{", "")
    tags_c = Counter(re.findall(r'\{([^}]*)\}', s_no_esc_brace))
    return vars_c, tags_c


def has_english_letters(s):
    s2 = re.sub(r'\{[^}]*\}', '', s.replace("{{", ""))
    s2 = re.sub(r'\[[^\]]*\]', '', s2.replace("[[", ""))
    s2 = s2.replace("\\n", " ").replace("\\'", "'").replace('\\"', '"')
    # Strip URLs from check
    s2 = re.sub(r'https?://\S+', '', s2)
    return bool(re.search(r'[A-Za-z]', s2))


def decode_renpy_str(inner):
    # Safely decode Ren'Py escaped double-quoted string literal
    return eval('"' + inner + '"')


def load_mas_dict():
    mas_tr = {}
    for fn in sorted(glob.glob(os.path.join(MAS_TL_DIR, "**/*.rpy"), recursive=True)):
        lines = open(fn, encoding="utf-8", errors="replace").read().splitlines()
        for i in range(len(lines) - 1):
            m_old = re.match(r'^\s+old\s+"((?:\\.|[^"\\])*)"\s*$', lines[i])
            m_new = re.match(r'^\s+new\s+"((?:\\.|[^"\\])*)"\s*$', lines[i + 1])
            if m_old and m_new:
                try:
                    src = decode_renpy_str(m_old.group(1))
                    dst = decode_renpy_str(m_new.group(1))
                    if src != dst and any('\u0400' <= c <= '\u04ff' for c in dst):
                        mas_tr.setdefault(src, dst)
                except Exception:
                    pass
            m_cmt = re.match(r'^\s+#\s+(?:[A-Za-z_][A-Za-z0-9_ ]*\s+)?"((?:\\.|[^"\\])*)"', lines[i])
            m_dl = re.match(r'^\s+(?:[A-Za-z_][A-Za-z0-9_ ]*\s+)?"((?:\\.|[^"\\])*)"', lines[i + 1])
            if m_cmt and m_dl:
                try:
                    src = decode_renpy_str(m_cmt.group(1))
                    dst = decode_renpy_str(m_dl.group(1))
                    if src != dst and any('\u0400' <= c <= '\u04ff' for c in dst):
                        mas_tr.setdefault(src, dst)
                except Exception:
                    pass
    return mas_tr


def main():
    if os.path.exists(CHUNKS_DIR):
        for f in glob.glob(os.path.join(CHUNKS_DIR, "*.json")):
            os.remove(f)
    os.makedirs(CHUNKS_DIR, exist_ok=True)
    os.makedirs(TR_CHUNKS_DIR, exist_ok=True)

    mas_tr = load_mas_dict()
    all_files = sorted(glob.glob(os.path.join(TL_DIR, "**/*.rpy"), recursive=True))
    rel_map = {os.path.relpath(f, TL_DIR): f for f in all_files}
    ordered_rels = [r for r in FILE_PRIORITY if r in rel_map] + [r for r in sorted(rel_map) if r not in FILE_PRIORITY]

    manifest = {}
    seeded = {}
    todo_items = []
    skipped_punct = 0

    for rel in ordered_rels:
        fn = rel_map[rel]
        lines = open(fn, encoding="utf-8").read().splitlines()
        mode = None
        for idx, line in enumerate(lines):
            if line == "translate russian strings:":
                mode = "strings"
                continue
            elif re.match(r'^translate russian [A-Za-z0-9_]+:\s*$', line):
                mode = "dl"
                continue
            if not line.strip() or line.strip().startswith("#"):
                continue

            item_id = f"{rel}:{idx}"
            if mode == "strings":
                m = NEW_RE.match(line)
                if not m:
                    continue
                inner = m.group(1)
                prefix = "    new "
                suffix = ""
            elif mode == "dl":
                m = LINE_RE.match(line)
                if not m:
                    continue
                prefix, inner, suffix = m.group(1), m.group(2), m.group(3)
            else:
                continue

            text = decode_renpy_str(inner)
            if not has_english_letters(text):
                skipped_punct += 1
                continue

            can_seed = (rel in ("common.rpy", "splash.rpy")) or (rel == "script-ch30.rpy" and prefix.strip() == "m")
            if can_seed and text in mas_tr:
                cand = mas_tr[text]
                if extract_vars_tags(text) == extract_vars_tags(cand):
                    # Avoid seeding DDLC [m_name] references wrongly if any; replace Monika ref? For m lines in script-ch30 m IS Monika.
                    manifest[item_id] = {"file": rel, "line": idx, "prefix": prefix, "suffix": suffix, "src": text}
                    seeded[item_id] = cand
                    continue

            manifest[item_id] = {"file": rel, "line": idx, "prefix": prefix, "suffix": suffix, "src": text}
            todo_items.append((item_id, text))

    CHUNK_SIZE = 140
    chunk_idx = 0
    for i in range(0, len(todo_items), CHUNK_SIZE):
        batch = dict(todo_items[i:i + CHUNK_SIZE])
        cpath = os.path.join(CHUNKS_DIR, f"chunk_{chunk_idx:03d}.json")
        open(cpath, "w", encoding="utf-8").write(json.dumps(batch, ensure_ascii=False, indent=2) + "\n")
        chunk_idx += 1

    open(MANIFEST_PATH, "w", encoding="utf-8").write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    open(SEEDED_PATH, "w", encoding="utf-8").write(json.dumps(seeded, ensure_ascii=False, indent=2) + "\n")

    print(f"Manifest items: {len(manifest)}")
    print(f"Skipped pure punct/tags: {skipped_punct}")
    print(f"Seeded from MAS (common/splash/m): {len(seeded)}")
    print(f"Remaining to translate: {len(todo_items)} across {chunk_idx} chunks (chunk_000 .. chunk_{chunk_idx-1:03d})")


if __name__ == "__main__":
    main()
