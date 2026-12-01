#!/usr/bin/env python3
import argparse
import json
import os
import re
from collections import Counter

ROOT = "/home/im_komod/.gemini/antigravity/scratch/just-natsuki-android-port"
TL_CHUNKS = os.path.join(ROOT, "tl_chunks")
TR_CHUNKS = os.path.join(ROOT, "tr_chunks")

ALLOWED_AS_IS = {
    "OK", "Esc", "DDLC", "Just Natsuki", "Natsuki", "Ren'Py", "OpenWeatherMap", "API",
    "Twitter", "GitHub", "Discord", "YouTube", "Android", "Blackjack", "Snap", "Snap!",
    "SNAAAP!", "SNAP!", "RaionArt", "Doki Doki Literature Club",
}


def extract_vars_tags(s):
    s_no_esc_br = s.replace("[[", "")
    vars_list = re.findall(r'\[((?:[^\[\]]|\[[^\]]*\])+)\]', s_no_esc_br)
    s_no_esc_cu = s.replace("{{", "")
    tags_list = re.findall(r'\{([^}]*)\}', s_no_esc_cu)
    return Counter(vars_list), Counter(tags_list), s_no_esc_br, s_no_esc_cu


def validate_pair(k, src, tr):
    errs = []
    if not isinstance(tr, str) or not tr.strip():
        return ["empty or non-string"]
    sv, st, s_br, s_cu = extract_vars_tags(src)
    tv, tt, t_br, t_cu = extract_vars_tags(tr)
    if sv != tv:
        errs.append(f"vars mismatch: src={dict(sv)} tr={dict(tv)}")
    if st != tt:
        errs.append(f"tags mismatch: src={dict(st)} tr={dict(tt)}")
    # Check unbalanced brackets after removing valid [var] / {tag}
    br_stripped = re.sub(r'\[(?:[^\[\]]|\[[^\]]*\])+\]', '', t_br)
    if "[" in br_stripped or "]" in br_stripped:
        errs.append("unbalanced '[' or ']'")
    if "{" in re.sub(r'\{[^}]*\}', '', t_cu) or "}" in re.sub(r'\{[^}]*\}', '', t_cu):
        errs.append("unbalanced '{' or '}'")
    # Check untranslated English
    if tr.strip() == src.strip() and src.strip() not in ALLOWED_AS_IS:
        # allow if no latin letters after stripping tags/vars/urls (e.g. sound effects "...")
        cleaned = re.sub(r'https?://\S+', '', re.sub(r'\[[^\]]+\]|\{[^}]*\}', '', src))
        if re.search(r'[A-Za-z]{2,}', cleaned):
            errs.append("identical to English source")
    # Also forbid placeholder broken strings or gender parentheses like сделал(а)
    if re.search(r'[а-яА-ЯёЁ]\([а-яА-ЯёЁ]+\)', tr):
        errs.append("contains ugly gender slash/parens like сделал(а)")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=999)
    args = ap.parse_args()

    total_errors = 0
    for idx in range(args.start, args.end + 1):
        src_p = os.path.join(TL_CHUNKS, f"chunk_{idx:03d}.json")
        if not os.path.exists(src_p):
            continue
        tr_p = os.path.join(TR_CHUNKS, f"chunk_{idx:03d}.json")
        if not os.path.exists(tr_p):
            print(f"[MISSING] chunk_{idx:03d}.json")
            total_errors += 1
            continue
        try:
            src_d = json.load(open(src_p, encoding="utf-8"))
            tr_d = json.load(open(tr_p, encoding="utf-8"))
        except Exception as e:
            print(f"[JSON ERROR] chunk_{idx:03d}.json: {e}")
            total_errors += 1
            continue

        if set(src_d.keys()) != set(tr_d.keys()):
            missing = sorted(set(src_d.keys()) - set(tr_d.keys()))
            extra = sorted(set(tr_d.keys()) - set(src_d.keys()))
            print(f"[KEYS MISMATCH] chunk_{idx:03d}: missing={missing[:5]} extra={extra[:5]}")
            total_errors += 1
            continue

        chunk_errs = 0
        for k, src in src_d.items():
            errs = validate_pair(k, src, tr_d[k])
            if errs:
                print(f"  chunk_{idx:03d} [{k}]: {errs} | src={src!r} | tr={tr_d[k]!r}")
                chunk_errs += 1
                total_errors += 1
        if chunk_errs == 0:
            print(f"[OK] chunk_{idx:03d} ({len(src_d)} items)")

    print(f"total_errors={total_errors}")
    raise SystemExit(1 if total_errors > 0 else 0)


if __name__ == "__main__":
    main()
