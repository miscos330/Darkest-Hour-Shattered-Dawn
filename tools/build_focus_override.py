"""Controlled patch generator for common/national_focus/GER_focus.txt.

Reads DH's original GER_focus.txt read-only, validates its SHA-256, applies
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

from pdx_parser import Node, check_brace_balance, children_of, first_scalar, get_nodes, parse_text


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


def format_block(block_name: str, body: str, indent: str, nl: str) -> str:
    inner_indent = indent + "\t"
    raw_lines = body.replace("\r\n", "\n").split("\n")
    formatted_body = [
        f"{inner_indent}{ln.lstrip()}" if ln.strip() else ""
        for ln in raw_lines
        if ln.strip() != ""
    ]
    if not formatted_body:
        return f"{block_name} = {{{nl}{indent}}}"
    return f"{block_name} = {{{nl}" + nl.join(formatted_body) + f"{nl}{indent}}}"


def find_focus_tree(nodes: list[Node], tree_id: str) -> Node:
    for node in get_nodes(nodes, "focus_tree"):
        if first_scalar(children_of(node), "id") == tree_id:
            return node
    raise ValueError(f"focus_tree id='{tree_id}' not found")


def find_focus(tree_node: Node, focus_id: str) -> Node:
    matches = [
        f for f in get_nodes(children_of(tree_node), "focus")
        if first_scalar(children_of(f), "id") == focus_id
    ]
    if not matches:
        raise ValueError(f"focus id='{focus_id}' not found in tree")
    if len(matches) > 1:
        raise ValueError(f"focus id='{focus_id}' appears {len(matches)} times in tree")
    return matches[0]


def apply_single_patch(text: str, tree_id: str, patch: dict) -> tuple[str, dict]:
    op = patch.get("op")
    nl = detect_newline(text)
    nodes = parse_text(text)
    tree = find_focus_tree(nodes, tree_id)
    tree_children = children_of(tree)

    if op == "add_shared_focus":
        sf_id = patch["shared_focus"]
        existing = [first_scalar([n], "shared_focus") for n in get_nodes(tree_children, "shared_focus")]
        if sf_id in existing:
            raise ValueError(f"shared_focus '{sf_id}' already present in '{tree_id}'")
        focus_nodes = get_nodes(tree_children, "focus")
        if not focus_nodes:
            raise ValueError(f"focus_tree '{tree_id}' has no focus nodes")
        anchor = focus_nodes[0]
        indent = line_indent_at(text, anchor.start)
        insert_pos = text.rfind("\n", 0, anchor.start) + 1
        insertion = f"{indent}shared_focus = {sf_id}{nl}"
        new_text = text[:insert_pos] + insertion + text[insert_pos:]
        return new_text, {"op": op, "shared_focus": sf_id, "status": "applied"}

    if op == "replace_focus_block":
        focus_id = patch["focus_id"]
        block_name = patch["block"]
        body = patch["body"]
        occurrence = patch.get("occurrence")
        focus_node = find_focus(tree, focus_id)
        block_nodes = get_nodes(children_of(focus_node), block_name)
        if not block_nodes:
            raise ValueError(f"block '{block_name}' not found inside focus '{focus_id}'")
        if len(block_nodes) > 1 and occurrence is None:
            raise ValueError(
                f"block '{block_name}' appears {len(block_nodes)} times in focus '{focus_id}'; "
                f"specify 'occurrence' index explicitly"
            )
        idx = 0 if occurrence is None else int(occurrence)
        target = block_nodes[idx]
        indent = line_indent_at(text, target.start)
        replacement = format_block(block_name, body, indent, nl)
        new_text = text[:target.start] + replacement + text[target.end:]
        return new_text, {
            "op": op,
            "focus_id": focus_id,
            "block": block_name,
            "occurrence": idx,
            "status": "applied",
        }

    if op == "append_focus_block":
        focus_id = patch["focus_id"]
        block_name = patch["block"]
        body = patch["body"]
        allow_duplicate = bool(patch.get("allow_duplicate", False))
        focus_node = find_focus(tree, focus_id)
        if not allow_duplicate and get_nodes(children_of(focus_node), block_name):
            raise ValueError(
                f"block '{block_name}' already exists inside focus '{focus_id}' "
                f"(use replace_focus_block or set allow_duplicate=true)"
            )
        focus_indent = line_indent_at(text, focus_node.start)
        child_indent = focus_indent + "\t"
        close_brace_pos = focus_node.end - 1
        line_start = text.rfind("\n", 0, close_brace_pos) + 1
        block_str = format_block(block_name, body, child_indent, nl)
        insertion = f"{child_indent}{block_str}{nl}"
        new_text = text[:line_start] + insertion + text[line_start:]
        return new_text, {
            "op": op,
            "focus_id": focus_id,
            "block": block_name,
            "status": "applied",
        }

    if op == "append_in_focus_block":
        focus_id = patch["focus_id"]
        block_name = patch["block"]
        lines = patch["lines"]
        occurrence = patch.get("occurrence")
        focus_node = find_focus(tree, focus_id)
        block_nodes = get_nodes(children_of(focus_node), block_name)
        if not block_nodes:
            raise ValueError(f"block '{block_name}' not found inside focus '{focus_id}'")
        if len(block_nodes) > 1 and occurrence is None:
            raise ValueError(
                f"block '{block_name}' appears {len(block_nodes)} times in focus '{focus_id}'; "
                f"specify 'occurrence' index explicitly"
            )
        idx = 0 if occurrence is None else int(occurrence)
        target = block_nodes[idx]
        block_indent = line_indent_at(text, target.start)
        inner_indent = block_indent + "\t"
        close_brace_pos = target.end - 1
        line_start = text.rfind("\n", 0, close_brace_pos) + 1
        raw_lines = [ln.lstrip() for ln in lines.replace("\r\n", "\n").split("\n") if ln.strip()]
        insertion = nl.join(f"{inner_indent}{ln}" for ln in raw_lines) + nl
        new_text = text[:line_start] + insertion + text[line_start:]
        return new_text, {
            "op": op,
            "focus_id": focus_id,
            "block": block_name,
            "occurrence": idx,
            "status": "applied",
        }

    raise ValueError(f"Unsupported patch op: {op!r}")


def build_override(
    dh_dir: Path,
    patches_path: Path,
    output_path: Path,
    receipt_path: Path,
) -> dict:
    spec = json.loads(patches_path.read_text(encoding="utf-8"))
    source_relpath = spec["source_relpath"]
    expected_sha256 = spec["expected_sha256"].lower()
    tree_id = spec["focus_tree_id"]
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
            raise RuntimeError("Unexpected UTF-8 BOM in DH GER_focus.txt")
        text = source_bytes.decode("utf-8")
        for idx, patch in enumerate(patches):
            try:
                text, rec = apply_single_patch(text, tree_id, patch)
                rec["index"] = idx
                applied.append(rec)
            except Exception as exc:
                raise RuntimeError(f"Patch #{idx} failed ({patch.get('op')}): {exc}") from exc

        ok, brace_errors = check_brace_balance(text)
        if not ok:
            raise RuntimeError("Patched output failed brace balance: " + "; ".join(brace_errors))
        # Verify patched tree still parses cleanly
        parsed = parse_text(text)
        find_focus_tree(parsed, tree_id)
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
    parser = argparse.ArgumentParser(description="Build controlled GER_focus.txt override from DH source.")
    parser.add_argument("--dh-dir", type=Path, default=DEFAULT_DH_DIR)
    parser.add_argument("--patches", type=Path, default=SCRIPT_DIR / "focus_patches.json")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "mod" / "common" / "national_focus" / "GER_focus.txt")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "baseline" / "focus_build_receipt.json")
    args = parser.parse_args()

    try:
        receipt = build_override(args.dh_dir, args.patches, args.output, args.receipt)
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
