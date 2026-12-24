"""
The render queue: renders waiting for the current one to end. This module holds the list, its
file and how the page describes each render; render.py starts them.
"""
import contextlib
import json
import os
import re
from pathlib import Path

import yaml

import paths
from presets import CONF_FIELDS, CONF_KEYS, RANDOM_SEED, _shorten, _valid_name, load_defaults

# The renders in the order they were added, as dicts of text (and the id, a number):
#   preset  the preset's name
#   text    the preset's file as it was when it was added, since the preset may change after that
#   state   waiting, rendering or failed. A completed render leaves the list. A failed one stays,
#           and only Start Queue tries it again.
#   run     its run folder once it has started, so that it continues from its newest backup
#   label   what it changes, once it has started (label() works it out until then)
#   reason  why it failed
entries: list[dict] = []
version = 0                       # goes up with every change, so that a page knows when to show the list again
labels: dict = {}                 # the labels of the settings' fields, set by ui.py
finished: list[str] = []          # the renders the queue has finished, for the page
news: tuple[int, str] = (0, "")   # (version, message) of the render the queue started last by itself
_last_id = 0

_FINISHED_SHOWN = 20
# Settings that are files: a label shows only the file's name
_FILE_KEYS = {"init_image", "video_path", "target_palette", "input_audio"}
# Left out of labels: renders raise backups themselves, and the others aren't settings
_UNLISTED_KEYS = {"backups", "defaults", "restore"}


def _file() -> Path:
    return paths.CONFIG_DIR / "queue.json"


def load():
    """Read the queue PyTTI had when it was closed; one that was rendering then waits again."""
    global _last_id
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):  # ValueError: not UTF-8, or not JSON
        return
    entries.clear()
    for entry in data if isinstance(data, list) else []:
        if not isinstance(entry, dict) or settings(entry) is None or not _valid_name(str(entry.get("preset"))):
            continue
        _last_id += 1
        entries.append({"id": _last_id, "state": "failed" if entry.get("state") == "failed" else "waiting",
                        **{key: str(entry.get(key) or "") for key in ("preset", "text", "run", "label", "reason")}})
    changed()


def changed() -> str:
    """Save the list and have the pages show it again; returns why it couldn't be saved, or ''."""
    global version
    version += 1
    tmp = _file().with_suffix(".tmp")
    try:
        # Under a temp name first, so a crash never leaves half a file
        tmp.write_text(json.dumps(entries, indent=1), encoding="utf-8")
        os.replace(tmp, _file())
    except OSError as e:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        return f"The queue couldn't be saved to config/queue.json ({e.strerror or e}), so it is lost when PyTTI closes."
    return ""


def add(preset: str, text: str) -> tuple[dict, str]:
    """Put a preset at the end of the queue: (its entry, why the queue couldn't be saved or '')."""
    global _last_id
    _last_id += 1
    entry = {"id": _last_id, "preset": preset, "text": text, "state": "waiting", "run": "", "label": "", "reason": ""}
    entries.append(entry)
    return entry, changed()


def update(entry: dict, **changes):
    entry.update(changes)
    changed()


def remove(entry: dict):
    entries.remove(entry)
    changed()


def in_state(state: str) -> list[dict]:
    return [entry for entry in entries if entry["state"] == state]


def find(run: str) -> dict | None:
    """The entry whose run folder this is, e.g. outputs/2026-10-04/11-22-47; None if there is none."""
    return next((entry for entry in entries if entry["run"] == run), None)


def settings(entry: dict) -> dict | None:
    """The settings an entry renders with, default.yaml's included; None if its text isn't a preset."""
    try:
        data = yaml.safe_load(str(entry.get("text") or ""))
    except (yaml.YAMLError, ValueError):  # ValueError: e.g. a date with a month 13
        return None
    if not isinstance(data, dict):
        return None
    base = load_defaults()
    base.pop("defaults", None)  # Hydra's list of the files it puts together, not a setting
    return {**base, **data}


def announce(message: str):
    """Have the pages say which render the queue started by itself."""
    global version, news
    version += 1
    news = (version, message)


def add_finished(line: str):
    finished.append(line)
    del finished[:-_FINISHED_SHOWN]


# ---------------------------------------------------------------------------
# What a render changes from the one before it, such as "sunset (Cutouts 40 → 60)"
# ---------------------------------------------------------------------------

def _shown(key: str, value) -> str:
    """A setting's value as a label shows it."""
    if isinstance(value, bool):
        return "on" if value else "off"
    text = " ".join(str("" if value is None else value).split())
    if key == "seed" and text == RANDOM_SEED:
        return "random"
    if key in _FILE_KEYS and text:
        return re.split(r"[\\/]", text)[-1]
    return text or "blank"


def _new_words(old: str, new: str) -> str:
    """The words of new from the first to the last that old doesn't have there, for a long text."""
    before, after = old.split(), new.split()
    start = end = 0
    while start < min(len(before), len(after)) and before[start] == after[start]:
        start += 1
    while end < min(len(before), len(after)) - start and before[-1 - end] == after[-1 - end]:
        end += 1
    words, left_out = (" ".join(text[start:len(text) - end]).strip("| ") for text in (after, before))
    if not words:
        return f"without {_shorten(left_out)}"
    return ("…" if start else "") + _shorten(words) + ("…" if end else "")


def label(entry: dict, before: dict | None) -> str:
    """The preset's name and what the entry changes from the render before it, whose settings
    are before; without one, its prompts."""
    if entry["label"]:
        return entry["label"]
    conf = settings(entry)
    if before is None:
        return f"{entry['preset']} ({_shorten(_shown('scenes', conf.get('scenes')))})"
    changes = []
    # The settings the page has fields for, then those only a preset's file has
    for key in (*CONF_FIELDS, *(key for key in conf if key not in CONF_KEYS)):
        old, new = _shown(key, before.get(key)), _shown(key, conf.get(key))
        if old == new or key in _UNLISTED_KEYS or (key == "seed" and new == "random"):
            continue
        name = re.sub(r"\s*\(.*\)$", "", labels.get(key, key))  # "Seed (blank = random)"
        changes.append(f"{name} {old} → {new}" if len(old) + len(new) <= 30 else f"{name}: {_new_words(old, new)}")
    if not changes:
        random_seed = _shown("seed", conf.get("seed")) == "random"
        changes = ["same settings, new random seed" if random_seed else "same settings and seed"]
    more = f" and {len(changes) - 3} more" if len(changes) > 3 else ""
    return f"{entry['preset']} ({', '.join(changes[:3])}{more})"


def choices(before: dict | None) -> list[tuple[str, int]]:
    """(label, id) of each render that waits or failed, for the page's list. before holds the
    settings of the current or last render, None if there is none."""
    listed = []
    for entry in list(entries):
        if entry["state"] == "rendering":
            continue
        text = f"{len(listed) + 1}. {label(entry, before)}"
        if entry["state"] == "failed":
            text += f", failed: {entry['reason']}"
        else:
            before = settings(entry)  # the next one starts after this one
        listed.append((text, entry["id"]))
    return listed
