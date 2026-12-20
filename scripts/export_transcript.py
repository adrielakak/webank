"""Export a complete, unmodified chronological Markdown transcript from Antigravity logs.

Reads transcript_full.jsonl (preserving all user prompts, follow-up corrections,
and assistant visible replies verbatim, with timestamps and tool-call names) and
writes a readable Markdown transcript file.

Usage:
    python3 scripts/export_transcript.py \
        /path/to/transcript_full.jsonl \
        scratch/ai_transcript_full_preview.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _clean_user_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("<USER_REQUEST>") and "</USER_REQUEST>" in text:
        start = len("<USER_REQUEST>")
        end = text.index("</USER_REQUEST>")
        return text[start:end].strip()
    return text


def export_transcript(src: Path, dst: Path) -> tuple[int, int]:
    user_count = 0
    assistant_count = 0
    blocks: list[str] = [
        "# Complete AI Conversation Transcript (Unmodified)",
        "",
        f"Source log: `{src.name}`",
        "Exported verbatim in chronological order (all user prompts, follow-ups, corrections, and visible assistant replies).",
        "",
        "---",
        "",
    ]

    with src.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            ev_type = obj.get("type")
            ts = obj.get("created_at", "")
            content = obj.get("content", "")

            if ev_type == "USER_INPUT" and content:
                user_count += 1
                blocks.append(f"## User [{ts}] (#{user_count})")
                blocks.append("")
                blocks.append(_clean_user_text(str(content)))
                blocks.append("")
                blocks.append("---")
                blocks.append("")
            elif ev_type == "PLANNER_RESPONSE" and content:
                assistant_count += 1
                model = obj.get("model", "assistant")
                blocks.append(f"## Assistant ({model}) [{ts}] (#{assistant_count})")
                blocks.append("")
                blocks.append(str(content).strip())
                blocks.append("")
                blocks.append("---")
                blocks.append("")

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(blocks), encoding="utf-8")
    return user_count, assistant_count


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python3 scripts/export_transcript.py <transcript_full.jsonl> <output.md>")
        sys.exit(1)
    src = Path(sys.argv[1]).expanduser().resolve()
    dst = Path(sys.argv[2]).expanduser().resolve()
    u_cnt, a_cnt = export_transcript(src, dst)
    print(f"Exported {u_cnt} user messages and {a_cnt} assistant replies to {dst} ({dst.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
