from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from prismctl.core import (
    DEFAULT_ROOT,
    PrismCtlError,
    PrismRoot,
    account_inspect,
    account_list,
    account_login,
    account_refresh,
    account_use,
    clone_instance,
    create_instance,
    delete_instance,
    inspect_instance,
    launch_instance,
    launch_status,
    loader_clear,
    loader_inspect,
    loader_set,
    loader_versions,
    meta_sync,
    mod_add,
    mod_remove,
    mod_update,
    modrinth_search,
    pack_export,
    pack_import,
    read_log,
    rename_instance,
    resolve_instance,
    validate_instance,
)


def json_out(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, sort_keys=False))


def human_out(payload: Any) -> None:
    if isinstance(payload, str):
        print(payload)
        return
    print(json.dumps(payload, indent=2, sort_keys=False))


def emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        json_out(payload)
    else:
        human_out(payload)



COMMON_PARENT = argparse.ArgumentParser(add_help=False)
COMMON_PARENT.add_argument("--root", type=Path, default=argparse.SUPPRESS)
COMMON_PARENT.add_argument("--json", action="store_true", dest="as_json", default=argparse.SUPPRESS)
COMMON_PARENT.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prismctl", description="Agent-friendly CLI for Prism Launcher")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--dry-run", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # instance
    instance = subparsers.add_parser("instance", parents=[COMMON_PARENT], help="Manage instances")
    instance_sub = instance.add_subparsers(dest="instance_command", required=True)

    instance_sub.add_parser("list", parents=[COMMON_PARENT], help="List instances")

    p = instance_sub.add_parser("inspect", help="Inspect an instance", parents=[COMMON_PARENT])
    p.add_argument("instance_id")

    p = instance_sub.add_parser("create", help="Create an instance", parents=[COMMON_PARENT])
    p.add_argument("--id", required=True, dest="instance_id")
    p.add_argument("--name")
    p.add_argument("--mc-version", required=True)
    p.add_argument("--loader", choices=["fabric", "forge", "neoforge", "quilt"])
    p.add_argument("--loader-version")

    p = instance_sub.add_parser("delete", help="Delete an instance", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--force", action="store_true")

    p = instance_sub.add_parser("clone", help="Clone an instance", parents=[COMMON_PARENT])
    p.add_argument("source_id")
    p.add_argument("--id", required=True, dest="instance_id")
    p.add_argument("--name")

    p = instance_sub.add_parser("rename", help="Rename an instance", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("--name", required=True)

    p = instance_sub.add_parser("validate", help="Validate an instance", parents=[COMMON_PARENT])
    p.add_argument("instance_id")

    # loader
    loader = subparsers.add_parser("loader", help="Manage loaders", parents=[COMMON_PARENT])
    loader_sub = loader.add_subparsers(dest="loader_command", required=True)

    p = loader_sub.add_parser("inspect", parents=[COMMON_PARENT])
    p.add_argument("instance_id")

    p = loader_sub.add_parser("set", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("loader", choices=["fabric", "forge", "neoforge", "quilt"])
    p.add_argument("--version")

    p = loader_sub.add_parser("clear", parents=[COMMON_PARENT])
    p.add_argument("instance_id")

    p = loader_sub.add_parser("versions", parents=[COMMON_PARENT])
    p.add_argument("loader", choices=["fabric", "forge", "neoforge", "quilt"])
    p.add_argument("--mc-version")

    # mod
    mod = subparsers.add_parser("mod", help="Manage mods", parents=[COMMON_PARENT])
    mod_sub = mod.add_subparsers(dest="mod_command", required=True)

    p = mod_sub.add_parser("search", parents=[COMMON_PARENT])
    p.add_argument("query")
    p.add_argument("--provider", default="modrinth", choices=["modrinth"])
    p.add_argument("--limit", type=int, default=10)

    p = mod_sub.add_parser("add", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("source")
    p.add_argument("--version")
    p.add_argument("--no-deps", action="store_true")

    p = mod_sub.add_parser("remove", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("mod_ref")

    p = mod_sub.add_parser("list", parents=[COMMON_PARENT])
    p.add_argument("instance_id")

    p = mod_sub.add_parser("update", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("mod_ref", nargs="?")

    # pack
    pack = subparsers.add_parser("pack", help="Manage modpacks", parents=[COMMON_PARENT])
    pack_sub = pack.add_subparsers(dest="pack_command", required=True)

    p = pack_sub.add_parser("import", parents=[COMMON_PARENT])
    p.add_argument("source")
    p.add_argument("--id", dest="instance_id")

    p = pack_sub.add_parser("export", parents=[COMMON_PARENT])
    p.add_argument("instance_id")
    p.add_argument("--format", required=True)
    p.add_argument("--out", required=True)

    # account
    account = subparsers.add_parser("account", help="Manage accounts", parents=[COMMON_PARENT])
    account_sub = account.add_subparsers(dest="account_command", required=True)

    account_sub.add_parser("list", parents=[COMMON_PARENT])

    p = account_sub.add_parser("inspect", parents=[COMMON_PARENT])
    p.add_argument("account_ref")

    p = account_sub.add_parser("use", parents=[COMMON_PARENT])
    p.add_argument("account_ref")
    p.add_argument("--instance")

    p = account_sub.add_parser("refresh", parents=[COMMON_PARENT])
    p.add_argument("account_ref")

    p = account_sub.add_parser("login", parents=[COMMON_PARENT])
    p.add_argument("provider", choices=["microsoft"])

    # launch
    launch = subparsers.add_parser("launch", help="Launch instances", parents=[COMMON_PARENT])
    launch.add_argument("launch_args", nargs="*")
    launch.add_argument("--account")
    launch.add_argument("--server")
    launch.add_argument("--wait", action="store_true")

    # log
    log = subparsers.add_parser("log", help="Read logs", parents=[COMMON_PARENT])
    log.add_argument("kind", choices=["launcher", "game"])
    log.add_argument("instance_id", nargs="?")
    log.add_argument("--tail", action="store_true")
    log.add_argument("--grep")

    # resolve
    resolve = subparsers.add_parser("resolve", help="Show resolved components", parents=[COMMON_PARENT])
    resolve.add_argument("instance_id")

    # meta
    meta = subparsers.add_parser("meta", help="Manage metadata cache", parents=[COMMON_PARENT])
    meta_sub = meta.add_subparsers(dest="meta_command", required=True)
    p = meta_sub.add_parser("sync", parents=[COMMON_PARENT])
    p.add_argument("--minecraft")
    p.add_argument("--loader", choices=["fabric", "forge", "neoforge", "quilt"])
    p.add_argument("--loader-version")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    root = PrismRoot(args.root)

    try:
        if args.command == "instance":
            if args.instance_command == "list":
                emit({"ok": True, "instances": root.list_instances()}, args.as_json)
                return 0
            if args.instance_command == "inspect":
                emit({"ok": True, "instance": inspect_instance(root.instance(args.instance_id))}, args.as_json)
                return 0
            if args.instance_command == "create":
                emit({"ok": True, "instance": create_instance(root, args.instance_id, args.name, args.mc_version, args.loader, args.loader_version, dry_run=args.dry_run)}, args.as_json)
                return 0
            if args.instance_command == "delete":
                emit(delete_instance(root, args.instance_id, force=(args.yes or args.force), dry_run=args.dry_run), args.as_json)
                return 0
            if args.instance_command == "clone":
                emit({"ok": True, "instance": clone_instance(root, args.source_id, args.instance_id, args.name, dry_run=args.dry_run)}, args.as_json)
                return 0
            if args.instance_command == "rename":
                emit({"ok": True, "instance": rename_instance(root, args.instance_id, args.name, dry_run=args.dry_run)}, args.as_json)
                return 0
            if args.instance_command == "validate":
                payload = validate_instance(root, args.instance_id)
                emit(payload, args.as_json)
                return 0 if payload.get("ok") else 1

        if args.command == "loader":
            if args.loader_command == "inspect":
                emit(loader_inspect(root, args.instance_id), args.as_json)
                return 0
            if args.loader_command == "set":
                emit(loader_set(root, args.instance_id, args.loader, args.version, dry_run=args.dry_run), args.as_json)
                return 0
            if args.loader_command == "clear":
                emit(loader_clear(root, args.instance_id, dry_run=args.dry_run), args.as_json)
                return 0
            if args.loader_command == "versions":
                emit(loader_versions(root, args.loader, mc_version=args.mc_version), args.as_json)
                return 0

        if args.command == "mod":
            if args.mod_command == "search":
                emit(modrinth_search(args.query, limit=args.limit), args.as_json)
                return 0
            if args.mod_command == "add":
                emit(mod_add(root, args.instance_id, args.source, version=args.version, no_deps=args.no_deps, dry_run=args.dry_run), args.as_json)
                return 0
            if args.mod_command == "remove":
                emit(mod_remove(root, args.instance_id, args.mod_ref, dry_run=args.dry_run), args.as_json)
                return 0
            if args.mod_command == "list":
                emit({"ok": True, "instance_id": args.instance_id, "mods": inspect_instance(root.instance(args.instance_id))["mods"]}, args.as_json)
                return 0
            if args.mod_command == "update":
                emit(mod_update(root, args.instance_id, args.mod_ref, dry_run=args.dry_run), args.as_json)
                return 0

        if args.command == "pack":
            if args.pack_command == "import":
                emit(pack_import(root, args.source, instance_id=args.instance_id, dry_run=args.dry_run), args.as_json)
                return 0
            if args.pack_command == "export":
                emit(pack_export(root, args.instance_id, args.format, args.out, dry_run=args.dry_run), args.as_json)
                return 0

        if args.command == "account":
            if args.account_command == "list":
                emit(account_list(root), args.as_json)
                return 0
            if args.account_command == "inspect":
                emit(account_inspect(root, args.account_ref), args.as_json)
                return 0
            if args.account_command == "use":
                emit(account_use(root, args.account_ref, instance_id=args.instance, dry_run=args.dry_run), args.as_json)
                return 0
            if args.account_command == "refresh":
                emit(account_refresh(root, args.account_ref), args.as_json)
                return 0
            if args.account_command == "login":
                emit(account_login(root, args.provider, dry_run=args.dry_run), args.as_json)
                return 0

        if args.command == "launch":
            if args.launch_args and args.launch_args[0] == "status":
                if len(args.launch_args) < 2:
                    raise PrismCtlError("instance_required", "launch status requires an instance id")
                emit(launch_status(root, args.launch_args[1]), args.as_json)
                return 0
            if not args.launch_args:
                raise PrismCtlError("instance_required", "launch requires an instance id")
            emit(launch_instance(root, args.launch_args[0], account=args.account, server=args.server, wait=args.wait, dry_run=args.dry_run), args.as_json)
            return 0

        if args.command == "log":
            emit(read_log(root, args.kind, instance_id=args.instance_id, tail=args.tail, grep=args.grep), args.as_json)
            return 0

        if args.command == "resolve":
            emit(resolve_instance(root, args.instance_id), args.as_json)
            return 0

        if args.command == "meta" and args.meta_command == "sync":
            emit(meta_sync(root, minecraft=args.minecraft, loader=args.loader, loader_version=args.loader_version), args.as_json)
            return 0

        parser.error("unsupported command")
        return 2
    except PrismCtlError as exc:
        payload = {"ok": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}}
        emit(payload, getattr(args, "as_json", False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
