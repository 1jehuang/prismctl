from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_ROOT = Path.home() / ".local/share/PrismLauncher"


def add_common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--dry-run", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prismctl", description="Agent-friendly CLI for Prism Launcher")
    add_common_flags(parser)

    subparsers = parser.add_subparsers(dest="command", required=True)

    instance = subparsers.add_parser("instance", help="Manage instances")
    instance_sub = instance.add_subparsers(dest="instance_command", required=True)

    list_parser = instance_sub.add_parser("list", help="List instances")
    add_common_flags(list_parser)

    inspect_parser = instance_sub.add_parser("inspect", help="Inspect an instance")
    add_common_flags(inspect_parser)
    inspect_parser.add_argument("instance_id")

    create_parser = instance_sub.add_parser("create", help="Create an instance")
    add_common_flags(create_parser)
    create_parser.add_argument("--id", required=True, dest="instance_id")
    create_parser.add_argument("--name")
    create_parser.add_argument("--mc-version", required=True)
    create_parser.add_argument("--loader", choices=["fabric", "forge", "neoforge", "quilt"])
    create_parser.add_argument("--loader-version")

    return parser


def json_out(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def human_out(message: str) -> None:
    print(message)


def handle_instance_list(root: Path, as_json: bool) -> int:
    instances_dir = root / "instances"
    rows = []
    if instances_dir.exists():
        for child in sorted(instances_dir.iterdir()):
            if child.is_dir() and child.name != ".tmp":
                rows.append({"id": child.name, "path": str(child)})
    if as_json:
        json_out({"ok": True, "instances": rows})
    else:
        for row in rows:
            human_out(row["id"])
    return 0


def handle_instance_inspect(root: Path, instance_id: str, as_json: bool) -> int:
    path = root / "instances" / instance_id
    if not path.exists():
        payload = {"ok": False, "error": {"code": "instance_not_found", "message": f"Instance '{instance_id}' not found"}}
        if as_json:
            json_out(payload)
        else:
            human_out(payload["error"]["message"])
        return 1
    payload = {"ok": True, "instance": {"id": instance_id, "path": str(path)}}
    if as_json:
        json_out(payload)
    else:
        human_out(f"{instance_id}: {path}")
    return 0


def handle_instance_create(args: argparse.Namespace) -> int:
    payload = {
        "ok": True,
        "planned": True,
        "instance": {
            "id": args.instance_id,
            "name": args.name or args.instance_id,
            "minecraft_version": args.mc_version,
            "loader": args.loader,
            "loader_version": args.loader_version,
            "root": str(args.root),
        },
        "note": "Creation logic not implemented yet; this scaffold defines the interface.",
    }
    if args.as_json:
        json_out(payload)
    else:
        human_out(f"planned create: {args.instance_id} ({args.mc_version})")
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "instance":
        if args.instance_command == "list":
            return handle_instance_list(args.root, args.as_json)
        if args.instance_command == "inspect":
            return handle_instance_inspect(args.root, args.instance_id, args.as_json)
        if args.instance_command == "create":
            return handle_instance_create(args)

    parser.error("unsupported command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
