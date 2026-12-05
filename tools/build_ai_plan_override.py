"""Controlled patch generator for common/ai_strategy_plans/GER.txt.

Reads DH's original GER.txt read-only, validates its SHA-256, applies
ID-addressed declarative patches (never line numbers), validates brace balance,
and writes the generated override plus a JSON build receipt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_DH_DIR = Path(r"D:\SteamLibrary\steamapps\workshop\content\394360\3607150697")

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pdx_parser import Node, check_brace_balance, children_of, get_nodes, parse_text


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def line_indent_at(text: str, pos: int) -> str:
    line_start = text.rfind("\n", 0, pos) + 1
    i = line_start
    while i < len(text) and text[i] in (" ", "\t"):
        i += 1
    return text[line_start:i]


def find_plan(nodes: list[Node], plan_id: str) -> Node:
    matches = [n for n in nodes if n.key == plan_id and isinstance(n.value, list)]
    if not matches:
        raise ValueError(f"AI strategy plan '{plan_id}' not found")
    if len(matches) > 1:
        raise ValueError(f"AI strategy plan '{plan_id}' appears {len(matches)} times")
    return matches[0]


def apply_single_patch(text: str, patch: dict) -> tuple[str, dict]:
    op = patch.get("op")
    plan_id = patch["plan_id"]
    nl = detect_newline(text)
    nodes = parse_text(text)
    plan_node = find_plan(nodes, plan_id)
    plan_children = children_of(plan_node)

    if op == "set_abort":
        body = patch["body"]
        abort_nodes = get_nodes(plan_children, "abort")
        if not abort_nodes:
            raise ValueError(f"block 'abort' not found inside plan '{plan_id}'")
        target = abort_nodes[0]
        indent = line_indent_at(text, target.start)
        inner_indent = indent + "\t"
        raw_lines = [ln.lstrip() for ln in body.replace("\r\n", "\n").split("\n") if ln.strip()]
        if raw_lines:
            replacement = f"abort = {{{nl}" + nl.join(f"{inner_indent}{ln}" for ln in raw_lines) + f"{nl}{indent}}}"
        else:
            replacement = "abort = {}"
        new_text = text[: target.start] + replacement + text[target.end :]
        return new_text, {"op": op, "plan_id": plan_id, "status": "applied"}

    if op == "insert_focus_after":
        anchor = patch["anchor"]
        focus = patch["focus"]
        nf_nodes = get_nodes(plan_children, "ai_national_focuses")
        if not nf_nodes:
            raise ValueError(f"'ai_national_focuses' not found inside plan '{plan_id}'")
        nf_children = children_of(nf_nodes[0])
        existing = [c.key for c in nf_children if c.key and c.op is None]
        if focus in existing:
            raise ValueError(f"focus '{focus}' already present in '{plan_id}.ai_national_focuses'")
        anchor_nodes = [c for c in nf_children if c.key == anchor and c.op is None]
        if not anchor_nodes:
            raise ValueError(f"anchor focus '{anchor}' not found in '{plan_id}.ai_national_focuses'")
        if len(anchor_nodes) > 1:
            raise ValueError(f"anchor focus '{anchor}' appears {len(anchor_nodes)} times in '{plan_id}'")
        target = anchor_nodes[0]
        indent = line_indent_at(text, target.start)
        line_end = text.find("\n", target.end)
        if line_end == -1:
            insert_pos = len(text)
            insertion = f"{nl}{indent}{focus}"
        else:
            insert_pos = line_end + 1
            insertion = f"{indent}{focus}{nl}"
        new_text = text[:insert_pos] + insertion + text[insert_pos:]
        return new_text, {"op": op, "plan_id": plan_id, "anchor": anchor, "focus": focus, "status": "applied"}

    if op == "move_focus_after":
        anchor = patch["anchor"]
        focus = patch["focus"]
        nf_nodes = get_nodes(plan_children, "ai_national_focuses")
        if not nf_nodes:
            raise ValueError(f"'ai_national_focuses' not found inside plan '{plan_id}'")
        nf_children = children_of(nf_nodes[0])
        focus_nodes = [c for c in nf_children if c.key == focus and c.op is None]
        if len(focus_nodes) != 1:
            raise ValueError(f"focus '{focus}' expected once in '{plan_id}.ai_national_focuses', found {len(focus_nodes)}")
        if focus == anchor:
            raise ValueError(f"move_focus_after cannot move '{focus}' after itself")
        # Remove the existing focus line first
        ft = focus_nodes[0]
        f_line_start = text.rfind("\n", 0, ft.start) + 1
        f_line_end = text.find("\n", ft.end)
        if f_line_end == -1:
            text = text[:f_line_start].rstrip("\r\n")
        else:
            text = text[:f_line_start] + text[f_line_end + 1 :]
        # Re-parse and insert immediately after anchor
        nodes2 = parse_text(text)
        plan_node2 = find_plan(nodes2, plan_id)
        nf_children2 = children_of(get_nodes(children_of(plan_node2), "ai_national_focuses")[0])
        anchor_nodes = [c for c in nf_children2 if c.key == anchor and c.op is None]
        if len(anchor_nodes) != 1:
            raise ValueError(f"anchor focus '{anchor}' expected once in '{plan_id}', found {len(anchor_nodes)}")
        target = anchor_nodes[0]
        indent = line_indent_at(text, target.start)
        line_end = text.find("\n", target.end)
        if line_end == -1:
            insert_pos = len(text)
            insertion = f"{nl}{indent}{focus}"
        else:
            insert_pos = line_end + 1
            insertion = f"{indent}{focus}{nl}"
        new_text = text[:insert_pos] + insertion + text[insert_pos:]
        return new_text, {"op": op, "plan_id": plan_id, "anchor": anchor, "focus": focus, "status": "applied"}

    raise ValueError(f"Unsupported AI plan patch op: {op!r}")


def build_ai_override(
    dh_dir: Path,
    patches_path: Path,
    output_path: Path,
    receipt_path: Path,
) -> dict:
    spec = json.loads(patches_path.read_text(encoding="utf-8"))
    source_relpath = spec["source_relpath"]
    expected_sha256 = spec["expected_sha256"].lower()
    patches = spec.get("patches", [])

    source_path = dh_dir / Path(source_relpath)
    if not source_path.is_file():
        raise FileNotFoundError(f"DH source file not found: {source_path}")

    source_bytes = source_path.read_bytes()
    actual_sha256 = sha256_bytes(source_bytes)
    if actual_sha256 != expected_sha256:
        raise RuntimeError(
            f"SHA-256 mismatch for {source_path}:\n"
            f"  expected: {expected_sha256}\n"
            f"  actual:   {actual_sha256}"
        )

    applied: list[dict] = []
    if not patches:
        out_bytes = source_bytes
    else:
        if source_bytes.startswith(b"\xef\xbb\xbf"):
            raise RuntimeError("Unexpected UTF-8 BOM in DH ai_strategy_plans/GER.txt")
        text = source_bytes.decode("utf-8")
        for idx, patch in enumerate(patches):
            try:
                text, rec = apply_single_patch(text, patch)
                rec["index"] = idx
                applied.append(rec)
            except Exception as exc:
                raise RuntimeError(f"Patch #{idx} failed ({patch.get('op')}): {exc}") from exc

        ok, brace_errors = check_brace_balance(text)
        if not ok:
            raise RuntimeError("Patched AI plan failed brace balance: " + "; ".join(brace_errors))
        parse_text(text)
        out_bytes = text.encode("utf-8")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(out_bytes)
    output_sha256 = sha256_bytes(out_bytes)

    receipt = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_path": str(source_path),
        "source_relpath": source_relpath,
        "expected_sha256": expected_sha256,
        "source_sha256": actual_sha256,
        "output_path": str(output_path),
        "output_sha256": output_sha256,
        "source_bytes": len(source_bytes),
        "output_bytes": len(out_bytes),
        "byte_identical_to_source": out_bytes == source_bytes,
        "patch_count": len(patches),
        "patches_applied": applied,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description="Build controlled ai_strategy_plans/GER.txt override from DH source.")
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--patches", type=Path, default=SCRIPT_DIR / "ai_plan_patches.json")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "mod" / "common" / "ai_strategy_plans" / "GER.txt")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "baseline" / "ai_plan_build_receipt.json")
    args = parser.parse_args()

    try:
        receipt = build_ai_override(args.dh_dir, args.patches, args.output, args.receipt)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    print(
        f"[OK] Built {receipt['output_path']} "
        f"(patches={receipt['patch_count']}, byte_identical={receipt['byte_identical_to_source']}, "
        f"sha256={receipt['output_sha256']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
