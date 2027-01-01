from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_CJK_BREAK_CHARS = ("。", "、", "！", "？", "，", "；", " ", "　")


@dataclass
class Cue:
    index: int
    start: float
    end: float
    text: str
    words: list[dict[str, Any]] = field(default_factory=list)
    translation: str = ""
    romanization: str = ""


def _is_cjk_heavy(text: str) -> bool:
    if not text:
        return False
    cjk_count = len(_CJK_RE.findall(text))
    return cjk_count >= max(3, int(len(text) * 0.25))


def _wrap_cjk(text: str, max_cpl: int, max_lines: int) -> str:
    # CJK characters are roughly twice as wide visually as Latin characters
    limit = max(12, min(max_cpl, int(max_cpl * 0.55)))
    clean = text.strip()
    if len(clean) <= limit or max_lines <= 1:
        return clean

    lines: list[str] = []
    rest = clean
    while len(rest) > limit and len(lines) + 1 < max_lines:
        cut = -1
        # Keep short final lines balanced and avoid moving punctuation onto its own line.
        ideal = min(limit, (len(rest) + 1) // 2)
        for i in range(ideal - 1, max(3, ideal // 2), -1):
            if rest[i] in _CJK_BREAK_CHARS:
                cut = i + 1
                break
        if cut <= 0:
            cut = ideal
        while cut < len(rest) and rest[cut] in "。、！？；，」』）】":
            cut += 1
        lines.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        lines.append(rest)
    return "\n".join(lines)


def _wrap_lines(text: str, max_cpl: int, max_lines: int) -> str:
    if _is_cjk_heavy(text):
        return _wrap_cjk(text, max_cpl, max_lines)
    words = text.split()
    if not words:
        return ""
    lines: list[str] = []
    current = words[0]
    for w in words[1:]:
        candidate = f"{current} {w}"
        if len(candidate) <= max_cpl or len(lines) + 1 >= max_lines:
            current = candidate
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return "\n".join(lines)


def build_cues(words):
    """Combine timed TinyASR words, preserving no-space scripts and punctuation."""
    cues = []
    group = []
    text = ""

    def flush():
        if group:
            start = group[0]["start"]
            end = max(start + 0.02, group[-1]["end"])
            cues.append(Cue(len(cues) + 1, start, end, _wrap_lines(text, 42, 2), group.copy()))

    for item in words:
        if "\n" in item["text"]:
            flush()
            group.clear()
            text = ""
            continue
        word = item["text"].strip()
        if not word:
            continue
        start = max(0.0, float(item["start"]))
        end = max(start, float(item["end"]))
        join = item.get("join", False) or word[0] in ",.!?:;，。！？、"
        token = word if join or not group else " " + word
        if group and (start - group[-1]["end"] >= 0.75 or end - group[0]["start"] > 6
                      or len(text + token) > (44 if _is_cjk_heavy(text) else 80)
                      or text.endswith((".", "!", "?", "。", "！", "？")) and not join):
            flush()
            group.clear()
            text, token = "", word
        if not group and cues:
            start = max(start, cues[-1].start + 0.02)
            cues[-1].end = min(cues[-1].end, start)
        text += token
        group.append({"word": token, "start": start, "end": max(start, end)})
    flush()
    return cues


def transcript(words):
    parts = []
    for word in words:
        token = word["text"]
        if not token:
            continue
        if (parts and not word.get("join") and not parts[-1].endswith("\n")
                and token[0] not in "\n,.!?:;，。！？、"):
            parts.append(" ")
        parts.append(token)
    return "".join(parts).strip()
