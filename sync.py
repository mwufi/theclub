#!/usr/bin/env python3
"""Snapshot the project's shared folder into this repo.

Usage: python3 sync.py [SRC] [DST]   (defaults: /mnt/project-files  <this repo>)
Copies new/changed files, removes files that disappeared from SRC, and skips
raw photos, caches, binaries and the big zip (see EXCLUDE_*).
"""
import fnmatch, os, shutil, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files"
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))

KEEP_IN_DST = {".git", ".github", "README.md", ".gitignore", "sync.py", ".gitattributes",
               "CONTRIBUTING.md", "UPTAKE.md"}  # repo-only files/dirs at top level
EXCLUDE_DIRS = {"uploads", "ref", "node_modules", "__pycache__", "oidn", ".git"}  # anywhere; ref/ + uploads/ = private photos
EXCLUDE_FILES = ["*.pyc", "*.blend1", ".DS_Store", "sfo_club_blender.zip"]
EXCLUDE_DIR_GLOBS = ["*venv*"]

def skip_dir(name, parent=""):
    # photos downloaded from the web (third-party copyright) stay out too
    if name == "photos" and os.path.basename(parent).startswith("ref"):
        return True
    return name in EXCLUDE_DIRS or any(fnmatch.fnmatch(name, g) for g in EXCLUDE_DIR_GLOBS)

def skip_file(name):
    return any(fnmatch.fnmatch(name, g) for g in EXCLUDE_FILES)

wanted = set()
copied = 0
for root, dirs, files in os.walk(SRC):
    dirs[:] = sorted(d for d in dirs if not skip_dir(d, root))
    rel = os.path.relpath(root, SRC)
    for f in files:
        if skip_file(f):
            continue
        r = os.path.normpath(os.path.join(rel, f))
        if rel == "." and f in KEEP_IN_DST:
            continue
        wanted.add(r)
        s, d = os.path.join(SRC, r), os.path.join(DST, r)
        try:
            st = os.stat(s)
        except OSError:
            continue
        if os.path.exists(d):
            dt = os.stat(d)
            if dt.st_size == st.st_size and int(dt.st_mtime) == int(st.st_mtime):
                continue
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
        copied += 1

removed = 0
for root, dirs, files in os.walk(DST):
    rel = os.path.relpath(root, DST)
    if rel == ".":
        dirs[:] = [x for x in dirs if x not in KEEP_IN_DST]
    for f in files:
        r = os.path.normpath(os.path.join(rel, f))
        if rel == "." and f in KEEP_IN_DST:
            continue
        if r not in wanted:
            os.remove(os.path.join(DST, r)); removed += 1
print(f"copied {copied}, removed {removed}, tracked {len(wanted)}")
