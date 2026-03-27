from __future__ import annotations

import configparser
import json
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_ROOT = Path.home() / ".local/share/PrismLauncher"
PRISM_META_BASE = "https://meta.prismlauncher.org/v1"
MODRINTH_API_BASE = "https://api.modrinth.com/v2"
USER_AGENT = "prismctl/0.1 (+https://github.com/1jehuang/prismctl)"


class PrismCtlError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def _http_get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def _http_download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as fh:
        shutil.copyfileobj(resp, fh)


def _sanitize_instance_id(value: str) -> str:
    value = value.strip()
    if not value:
        raise PrismCtlError("invalid_instance_id", "Instance id must not be empty")
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value)
    cleaned = cleaned.strip("-")
    if not cleaned:
        raise PrismCtlError("invalid_instance_id", f"Invalid instance id: {value!r}")
    return cleaned


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text())


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=False) + "\n")


def _load_ini(path: Path) -> configparser.RawConfigParser:
    parser = configparser.RawConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read(path)
    return parser


def _save_ini(path: Path, parser: configparser.RawConfigParser) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:
        parser.write(fh, space_around_delimiters=False)


DEFAULT_INSTANCE_GENERAL: list[tuple[str, str]] = [
    ("AutoCloseConsole", "false"),
    ("AutomaticJava", "true"),
    ("CloseAfterLaunch", "false"),
    ("ConfigVersion", "1.3"),
    ("CustomGLFWPath", ""),
    ("CustomOpenALPath", ""),
    ("EnableFeralGamemode", "false"),
    ("EnableMangoHud", "false"),
    ("Env", "{}"),
    ("ExportAuthor", ""),
    ("ExportName", ""),
    ("ExportOptionalFiles", "true"),
    ("ExportSummary", ""),
    ("ExportVersion", "1.0.0"),
    ("GlobalDataPacksEnabled", "false"),
    ("GlobalDataPacksPath", ""),
    ("IgnoreJavaCompatibility", "false"),
    ("InstanceAccountId", ""),
    ("InstanceType", "OneSix"),
    ("JoinServerOnLaunch", "false"),
    ("JoinServerOnLaunchAddress", ""),
    ("JoinWorldOnLaunch", ""),
    ("JvmArgs", ""),
    ("LaunchMaximized", "false"),
    ("LogPrePostOutput", "true"),
    ("ManagedPack", "false"),
    ("ManagedPackID", ""),
    ("ManagedPackName", ""),
    ("ManagedPackType", ""),
    ("ManagedPackVersionID", ""),
    ("ManagedPackVersionName", ""),
    ("MaxMemAlloc", "4096"),
    ("MinMemAlloc", "512"),
    ("MinecraftWinHeight", "480"),
    ("MinecraftWinWidth", "854"),
    ("ModDownloadLoaders", "[]"),
    ("OnlineFixes", "false"),
    ("OverrideCommands", "false"),
    ("OverrideConsole", "false"),
    ("OverrideEnv", "false"),
    ("OverrideGameTime", "false"),
    ("OverrideJavaArgs", "false"),
    ("OverrideJavaLocation", "false"),
    ("OverrideLegacySettings", "false"),
    ("OverrideMemory", "false"),
    ("OverrideMiscellaneous", "false"),
    ("OverrideModDownloadLoaders", "false"),
    ("OverrideNativeWorkarounds", "false"),
    ("OverridePerformance", "false"),
    ("OverrideWindow", "false"),
    ("PermGen", "128"),
    ("PostExitCommand", ""),
    ("PreLaunchCommand", ""),
    ("Profiler", ""),
    ("QuitAfterGameStop", "false"),
    ("RecordGameTime", "true"),
    ("ShowConsole", "false"),
    ("ShowConsoleOnError", "true"),
    ("ShowGameTime", "true"),
    ("UseAccountForInstance", "false"),
    ("UseDiscreteGpu", "false"),
    ("UseNativeGLFW", "false"),
    ("UseNativeOpenAL", "false"),
    ("UseZink", "false"),
    ("WrapperCommand", ""),
    ("iconKey", "default"),
    ("linkedInstances", "[]"),
    ("name", ""),
    ("notes", ""),
    ("shortcuts", ""),
    ("totalTimePlayed", "0"),
]


@dataclass
class PrismInstance:
    root: Path
    instance_id: str
    path: Path
    config_path: Path
    pack_path: Path
    minecraft_dir: Path
    mods_dir: Path
    manifest_path: Path

    @property
    def exists(self) -> bool:
        return self.path.exists()


class PrismRoot:
    def __init__(self, root: Path):
        self.root = root.expanduser()

    @property
    def instances_dir(self) -> Path:
        return self.root / "instances"

    @property
    def meta_dir(self) -> Path:
        return self.root / "meta"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    @property
    def accounts_path(self) -> Path:
        return self.root / "accounts.json"

    def instance(self, instance_id: str) -> PrismInstance:
        safe_id = _sanitize_instance_id(instance_id)
        path = self.instances_dir / safe_id
        minecraft_dir = path / "minecraft"
        return PrismInstance(
            root=self.root,
            instance_id=safe_id,
            path=path,
            config_path=path / "instance.cfg",
            pack_path=path / "mmc-pack.json",
            minecraft_dir=minecraft_dir,
            mods_dir=minecraft_dir / "mods",
            manifest_path=path / ".prismctl-mods.json",
        )

    def list_instances(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if not self.instances_dir.exists():
            return rows
        for child in sorted(self.instances_dir.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or child.name == ".tmp":
                continue
            instance = self.instance(child.name)
            info = inspect_instance(instance)
            rows.append(info)
        return rows

    def read_accounts(self) -> dict[str, Any]:
        return _read_json(self.accounts_path, {"accounts": []})

    def write_accounts(self, obj: dict[str, Any]) -> None:
        _write_json(self.accounts_path, obj)


# ---------- metadata ----------

def _meta_path(root: PrismRoot, uid: str, version: str | None = None) -> Path:
    if version is None:
        return root.meta_dir / uid / "index.json" if uid != "index" else root.meta_dir / "index.json"
    return root.meta_dir / uid / f"{version}.json"


def ensure_meta_index(root: PrismRoot, uid: str) -> dict[str, Any]:
    if uid == "index":
        path = root.meta_dir / "index.json"
        url = f"{PRISM_META_BASE}/index.json"
    else:
        path = root.meta_dir / uid / "index.json"
        url = f"{PRISM_META_BASE}/{uid}/index.json"
    if not path.exists():
        data = _http_get_json(url)
        _write_json(path, data)
    return _read_json(path)


def ensure_meta_version(root: PrismRoot, uid: str, version: str) -> dict[str, Any]:
    path = root.meta_dir / uid / f"{version}.json"
    if not path.exists():
        data = _http_get_json(f"{PRISM_META_BASE}/{uid}/{urllib.parse.quote(version)}.json")
        _write_json(path, data)
    return _read_json(path)


def pick_recommended_version(index_data: dict[str, Any]) -> str:
    versions = index_data.get("versions", [])
    if not versions:
        raise PrismCtlError("metadata_missing", f"No versions available for {index_data.get('uid')}")
    for item in versions:
        if item.get("recommended"):
            return item["version"]
    return versions[0]["version"]


def find_version_in_index(index_data: dict[str, Any], version: str) -> dict[str, Any]:
    for item in index_data.get("versions", []):
        if item.get("version") == version:
            return item
    raise PrismCtlError(
        "version_not_found",
        f"Version {version!r} not found for {index_data.get('uid')}",
        {"uid": index_data.get("uid"), "version": version},
    )


# ---------- instance/config helpers ----------

def build_default_instance_cfg(name: str) -> configparser.RawConfigParser:
    parser = configparser.RawConfigParser(interpolation=None)
    parser.optionxform = str
    parser["General"] = {}
    for key, value in DEFAULT_INSTANCE_GENERAL:
        parser["General"][key] = value
    parser["General"]["name"] = name
    parser["UI"] = {
        r"mods_Page\ColumnsOverride": "false",
        r"resourcepacks_Page\ColumnsOverride": "false",
        r"shaderpacks_Page\ColumnsOverride": "false",
        r"texturepacks_Page\ColumnsOverride": "false",
    }
    return parser


def build_component(uid: str, version: str, *, name: str | None = None, requires: list[dict[str, Any]] | None = None,
                    important: bool = False, dependency_only: bool = False, volatile: bool = False) -> dict[str, Any]:
    comp: dict[str, Any] = {"uid": uid, "version": version}
    if name:
        comp["cachedName"] = name
    comp["cachedVersion"] = version
    if requires:
        comp["cachedRequires"] = requires
    if important:
        comp["important"] = True
    if dependency_only:
        comp["dependencyOnly"] = True
    if volatile:
        comp["cachedVolatile"] = True
    return comp


def build_mmc_pack(root: PrismRoot, mc_version: str, loader: str | None = None, loader_version: str | None = None) -> dict[str, Any]:
    mc_index = ensure_meta_index(root, "net.minecraft")
    mc_entry = find_version_in_index(mc_index, mc_version)
    lwjgl_version = None
    mc_requires = mc_entry.get("requires", [])
    for req in mc_requires:
        if req.get("uid") == "org.lwjgl3":
            lwjgl_version = req.get("suggests")
            break
    if not lwjgl_version:
        lwjgl_version = pick_recommended_version(ensure_meta_index(root, "org.lwjgl3"))

    components: list[dict[str, Any]] = [
        build_component("org.lwjgl3", lwjgl_version, name="LWJGL 3", dependency_only=True, volatile=True),
        build_component("net.minecraft", mc_version, name="Minecraft", requires=mc_requires, important=True),
    ]

    if loader:
        if loader != "fabric":
            raise PrismCtlError("loader_not_supported", f"Loader {loader!r} is not supported yet", {"loader": loader})
        fabric_index = ensure_meta_index(root, "net.fabricmc.fabric-loader")
        fabric_version = loader_version or pick_recommended_version(fabric_index)
        fabric_entry = find_version_in_index(fabric_index, fabric_version)
        components.append(
            build_component(
                "net.fabricmc.intermediary",
                mc_version,
                name="Intermediary Mappings",
                requires=[{"uid": "net.minecraft", "equals": mc_version}],
                dependency_only=True,
                volatile=True,
            )
        )
        components.append(
            build_component(
                "net.fabricmc.fabric-loader",
                fabric_version,
                name="Fabric Loader",
                requires=fabric_entry.get("requires") or [{"uid": "net.fabricmc.intermediary"}],
            )
        )
        ensure_meta_version(root, "net.fabricmc.intermediary", mc_version)
        ensure_meta_version(root, "net.fabricmc.fabric-loader", fabric_version)
    ensure_meta_version(root, "net.minecraft", mc_version)
    ensure_meta_version(root, "org.lwjgl3", lwjgl_version)
    return {"formatVersion": 1, "components": components}


def read_mmc_pack(instance: PrismInstance) -> dict[str, Any]:
    if not instance.pack_path.exists():
        raise PrismCtlError("invalid_instance", f"Missing mmc-pack.json for {instance.instance_id}")
    return _read_json(instance.pack_path)


def write_mmc_pack(instance: PrismInstance, pack: dict[str, Any]) -> None:
    _write_json(instance.pack_path, pack)


def read_instance_cfg(instance: PrismInstance) -> configparser.RawConfigParser:
    if not instance.config_path.exists():
        raise PrismCtlError("invalid_instance", f"Missing instance.cfg for {instance.instance_id}")
    return _load_ini(instance.config_path)


def write_instance_cfg(instance: PrismInstance, parser: configparser.RawConfigParser) -> None:
    _save_ini(instance.config_path, parser)


def get_component(pack: dict[str, Any], uid: str) -> dict[str, Any] | None:
    for comp in pack.get("components", []):
        if comp.get("uid") == uid:
            return comp
    return None


def set_component(pack: dict[str, Any], comp: dict[str, Any]) -> None:
    components = pack.setdefault("components", [])
    for idx, existing in enumerate(components):
        if existing.get("uid") == comp.get("uid"):
            components[idx] = comp
            return
    components.append(comp)


def remove_component(pack: dict[str, Any], uid: str) -> None:
    pack["components"] = [c for c in pack.get("components", []) if c.get("uid") != uid]


def get_instance_loader(pack: dict[str, Any]) -> dict[str, Any] | None:
    for uid in ["net.fabricmc.fabric-loader", "net.neoforged", "net.minecraftforge", "org.quiltmc.quilt-loader"]:
        comp = get_component(pack, uid)
        if comp:
            return {
                "uid": uid,
                "type": (
                    "fabric" if uid == "net.fabricmc.fabric-loader" else
                    "neoforge" if uid == "net.neoforged" else
                    "forge" if uid == "net.minecraftforge" else
                    "quilt"
                ),
                "version": comp.get("version"),
            }
    return None


def read_manifest(instance: PrismInstance) -> dict[str, Any]:
    return _read_json(instance.manifest_path, {"mods": []})


def write_manifest(instance: PrismInstance, manifest: dict[str, Any]) -> None:
    _write_json(instance.manifest_path, manifest)


def inspect_instance(instance: PrismInstance) -> dict[str, Any]:
    if not instance.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{instance.instance_id}' not found")
    pack = read_mmc_pack(instance)
    cfg = read_instance_cfg(instance)
    general = cfg["General"] if cfg.has_section("General") else {}
    loader = get_instance_loader(pack)
    mods = list_mods(instance)
    return {
        "id": instance.instance_id,
        "name": general.get("name", instance.instance_id),
        "path": str(instance.path),
        "minecraft_version": (get_component(pack, "net.minecraft") or {}).get("version"),
        "loader": loader,
        "mods": mods,
        "instance_account_id": general.get("InstanceAccountId", ""),
    }


def create_instance(root: PrismRoot, instance_id: str, name: str | None, mc_version: str, loader: str | None,
                    loader_version: str | None, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    if instance.exists:
        raise PrismCtlError("instance_exists", f"Instance '{instance.instance_id}' already exists")
    display_name = name or instance.instance_id
    pack = build_mmc_pack(root, mc_version, loader=loader, loader_version=loader_version)
    if not dry_run:
        instance.mods_dir.mkdir(parents=True, exist_ok=True)
        (instance.minecraft_dir / "config").mkdir(parents=True, exist_ok=True)
        cfg = build_default_instance_cfg(display_name)
        write_instance_cfg(instance, cfg)
        write_mmc_pack(instance, pack)
        write_manifest(instance, {"mods": []})
    return inspect_instance(instance) if not dry_run else {
        "id": instance.instance_id,
        "name": display_name,
        "path": str(instance.path),
        "minecraft_version": mc_version,
        "loader": {"type": loader, "version": loader_version} if loader else None,
        "mods": [],
        "planned": True,
    }


def clone_instance(root: PrismRoot, source_id: str, new_id: str, new_name: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    source = root.instance(source_id)
    target = root.instance(new_id)
    if not source.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{source_id}' not found")
    if target.exists:
        raise PrismCtlError("instance_exists", f"Instance '{new_id}' already exists")
    if not dry_run:
        shutil.copytree(source.path, target.path)
        cfg = read_instance_cfg(target)
        cfg["General"]["name"] = new_name or new_id
        write_instance_cfg(target, cfg)
    return inspect_instance(target) if not dry_run else {
        "id": new_id,
        "name": new_name or new_id,
        "path": str(target.path),
        "planned": True,
    }


def rename_instance(root: PrismRoot, instance_id: str, new_name: str, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    if not instance.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{instance_id}' not found")
    if not dry_run:
        cfg = read_instance_cfg(instance)
        cfg["General"]["name"] = new_name
        write_instance_cfg(instance, cfg)
    info = inspect_instance(instance)
    info["name"] = new_name
    if dry_run:
        info["planned"] = True
    return info


def delete_instance(root: PrismRoot, instance_id: str, force: bool = False, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    if not instance.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{instance_id}' not found")
    if not force:
        raise PrismCtlError("confirmation_required", "Refusing to delete without --yes/--force")
    info = inspect_instance(instance)
    if not dry_run:
        shutil.rmtree(instance.path)
    info["deleted"] = not dry_run
    if dry_run:
        info["planned"] = True
    return info


def validate_instance(root: PrismRoot, instance_id: str) -> dict[str, Any]:
    instance = root.instance(instance_id)
    problems: list[dict[str, Any]] = []
    if not instance.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{instance_id}' not found")
    if not instance.config_path.exists():
        problems.append({"code": "missing_instance_cfg", "message": "Missing instance.cfg"})
    if not instance.pack_path.exists():
        problems.append({"code": "missing_mmc_pack", "message": "Missing mmc-pack.json"})
    if problems:
        return {"ok": False, "instance_id": instance.instance_id, "problems": problems}

    pack = read_mmc_pack(instance)
    cfg = read_instance_cfg(instance)
    if not cfg.has_section("General"):
        problems.append({"code": "missing_general_section", "message": "instance.cfg is missing [General]"})
    mc = get_component(pack, "net.minecraft")
    if not mc:
        problems.append({"code": "missing_minecraft_component", "message": "mmc-pack.json missing net.minecraft"})
    else:
        try:
            ensure_meta_version(root, "net.minecraft", mc["version"])
        except Exception as exc:
            problems.append({"code": "minecraft_metadata_missing", "message": str(exc)})
    loader = get_instance_loader(pack)
    if loader and loader["type"] == "fabric":
        if not get_component(pack, "net.fabricmc.intermediary"):
            problems.append({"code": "missing_intermediary", "message": "Fabric instance missing intermediary mappings"})
    if not instance.mods_dir.exists():
        problems.append({"code": "missing_mods_dir", "message": "minecraft/mods directory missing"})
    return {"ok": not problems, "instance_id": instance.instance_id, "problems": problems}


# ---------- loader ----------

def loader_inspect(root: PrismRoot, instance_id: str) -> dict[str, Any]:
    instance = root.instance(instance_id)
    info = inspect_instance(instance)
    return {"ok": True, "instance_id": instance_id, "loader": info.get("loader")}


def loader_versions(root: PrismRoot, loader: str, mc_version: str | None = None) -> dict[str, Any]:
    if loader != "fabric":
        raise PrismCtlError("loader_not_supported", f"Loader {loader!r} is not supported yet")
    index = ensure_meta_index(root, "net.fabricmc.fabric-loader")
    versions = index.get("versions", [])
    if mc_version:
        ensure_meta_version(root, "net.fabricmc.intermediary", mc_version)
    return {"ok": True, "loader": loader, "minecraft_version": mc_version, "versions": versions}


def loader_set(root: PrismRoot, instance_id: str, loader: str, version: str | None, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    info = inspect_instance(instance)
    mc_version = info.get("minecraft_version")
    if not mc_version:
        raise PrismCtlError("invalid_instance", f"Instance '{instance_id}' has no Minecraft version")
    pack = read_mmc_pack(instance)
    new_pack = build_mmc_pack(root, mc_version, loader=loader, loader_version=version)
    if not dry_run:
        write_mmc_pack(instance, new_pack)
    return {"ok": True, "instance_id": instance_id, "loader": get_instance_loader(new_pack), "planned": dry_run}


def loader_clear(root: PrismRoot, instance_id: str, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    pack = read_mmc_pack(instance)
    remove_component(pack, "net.fabricmc.fabric-loader")
    remove_component(pack, "net.fabricmc.intermediary")
    remove_component(pack, "net.minecraftforge")
    remove_component(pack, "net.neoforged")
    remove_component(pack, "org.quiltmc.quilt-loader")
    if not dry_run:
        write_mmc_pack(instance, pack)
    return {"ok": True, "instance_id": instance_id, "loader": None, "planned": dry_run}


# ---------- mods ----------

def _modrinth_get(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{MODRINTH_API_BASE}{path}"
    if params:
        encoded = urllib.parse.urlencode(params, doseq=True)
        url = f"{url}?{encoded}"
    return _http_get_json(url)


def modrinth_search(query: str, limit: int = 10) -> dict[str, Any]:
    data = _modrinth_get("/search", {"query": query, "limit": str(limit)})
    hits = []
    for hit in data.get("hits", []):
        hits.append({
            "id": hit.get("project_id"),
            "slug": hit.get("slug"),
            "title": hit.get("title"),
            "description": hit.get("description"),
            "downloads": hit.get("downloads"),
            "project_type": hit.get("project_type"),
            "latest_version": hit.get("latest_version"),
        })
    return {"ok": True, "query": query, "results": hits}


def _find_modrinth_version(project: str, mc_version: str, loader: str | None) -> dict[str, Any]:
    params = {
        "game_versions": json.dumps([mc_version]),
    }
    if loader:
        params["loaders"] = json.dumps([loader])
    versions = _modrinth_get(f"/project/{urllib.parse.quote(project)}/version", params)
    if not versions:
        raise PrismCtlError(
            "mod_not_compatible",
            f"No compatible version found for project '{project}' on Minecraft {mc_version}" + (f" with loader {loader}" if loader else ""),
            {"project": project, "minecraft_version": mc_version, "loader": loader},
        )
    return versions[0]


def _mod_provider_from_source(source: str) -> tuple[str, str]:
    if ":" in source and not source.startswith(("http://", "https://")):
        provider, ref = source.split(":", 1)
        return provider, ref
    if source.startswith(("http://", "https://")):
        return "url", source
    return "file", source


def list_mods(instance: PrismInstance) -> list[dict[str, Any]]:
    mods = []
    manifest = read_manifest(instance)
    manifest_by_file = {item.get("file"): item for item in manifest.get("mods", [])}
    if instance.mods_dir.exists():
        for path in sorted(instance.mods_dir.iterdir(), key=lambda p: p.name.lower()):
            if not path.is_file():
                continue
            entry = {
                "file": path.name,
                "path": str(path),
                "managed": path.name in manifest_by_file,
            }
            item = manifest_by_file.get(path.name)
            if item:
                entry.update({k: v for k, v in item.items() if k != "file"})
            mods.append(entry)
    return mods


def _record_manifest_mod(instance: PrismInstance, item: dict[str, Any]) -> None:
    manifest = read_manifest(instance)
    mods = [m for m in manifest.get("mods", []) if m.get("id") != item.get("id") and m.get("file") != item.get("file")]
    mods.append(item)
    manifest["mods"] = sorted(mods, key=lambda x: (x.get("id") or x.get("file") or "").lower())
    write_manifest(instance, manifest)


def mod_add(root: PrismRoot, instance_id: str, source: str, version: str | None = None, no_deps: bool = False,
            dry_run: bool = False, _seen: set[str] | None = None) -> dict[str, Any]:
    instance = root.instance(instance_id)
    info = inspect_instance(instance)
    mc_version = info.get("minecraft_version")
    loader_info = info.get("loader")
    loader = loader_info.get("type") if loader_info else None
    provider, ref = _mod_provider_from_source(source)
    _seen = _seen or set()

    if provider == "modrinth":
        version_obj = None
        if version:
            # Allow explicit version id, or fallback to best compatible version matching version_number
            candidates = _modrinth_get(
                f"/project/{urllib.parse.quote(ref)}/version",
                {"game_versions": json.dumps([mc_version]), "loaders": json.dumps([loader]) if loader else None},
            )
            candidates = [c for c in candidates if c.get("id") == version or c.get("version_number") == version]
            if not candidates:
                raise PrismCtlError("mod_version_not_found", f"Version {version!r} not found for mod {ref!r}")
            version_obj = candidates[0]
        else:
            version_obj = _find_modrinth_version(ref, mc_version, loader)
        files = version_obj.get("files") or []
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary:
            raise PrismCtlError("mod_download_missing", f"No downloadable file found for mod {ref!r}")
        filename = primary.get("filename") or Path(urllib.parse.urlparse(primary["url"]).path).name
        dest = instance.mods_dir / filename
        manifest_item = {
            "id": version_obj.get("project_id") or ref,
            "slug": ref,
            "name": version_obj.get("name") or ref,
            "version": version_obj.get("version_number"),
            "provider": "modrinth",
            "file": filename,
            "project_type": "mod",
        }
        if dry_run:
            result = {"ok": True, "instance_id": instance_id, "mod": manifest_item, "planned": True, "dependencies": []}
        else:
            instance.mods_dir.mkdir(parents=True, exist_ok=True)
            _http_download(primary["url"], dest)
            _record_manifest_mod(instance, manifest_item)
            result = {"ok": True, "instance_id": instance_id, "mod": manifest_item, "dependencies": []}
        if not no_deps:
            for dep in version_obj.get("dependencies", []):
                if dep.get("dependency_type") != "required":
                    continue
                dep_project = dep.get("project_id")
                if not dep_project or dep_project in _seen:
                    continue
                _seen.add(dep_project)
                dep_result = mod_add(root, instance_id, f"modrinth:{dep_project}", no_deps=False, dry_run=dry_run, _seen=_seen)
                result["dependencies"].append(dep_result.get("mod"))
        return result

    if provider == "url":
        filename = Path(urllib.parse.urlparse(ref).path).name or "downloaded-mod.jar"
        dest = instance.mods_dir / filename
        if not dry_run:
            instance.mods_dir.mkdir(parents=True, exist_ok=True)
            _http_download(ref, dest)
        item = {"id": filename, "provider": "url", "file": filename, "version": None, "slug": None}
        if not dry_run:
            _record_manifest_mod(instance, item)
        return {"ok": True, "instance_id": instance_id, "mod": item, "planned": dry_run, "dependencies": []}

    if provider == "file":
        src = Path(ref).expanduser()
        if not src.exists():
            raise PrismCtlError("file_not_found", f"Mod file '{ref}' not found")
        dest = instance.mods_dir / src.name
        if not dry_run:
            instance.mods_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        item = {"id": src.stem, "provider": "file", "file": src.name, "version": None, "slug": None}
        if not dry_run:
            _record_manifest_mod(instance, item)
        return {"ok": True, "instance_id": instance_id, "mod": item, "planned": dry_run, "dependencies": []}

    raise PrismCtlError("provider_not_supported", f"Unsupported mod provider '{provider}'")


def mod_remove(root: PrismRoot, instance_id: str, mod_ref: str, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    manifest = read_manifest(instance)
    removed_files: list[str] = []
    kept = []
    for item in manifest.get("mods", []):
        identifiers = {item.get("id"), item.get("slug"), item.get("file")}
        if mod_ref in identifiers:
            removed_files.append(item.get("file"))
        else:
            kept.append(item)
    if not removed_files:
        for path in instance.mods_dir.glob("*.jar"):
            if mod_ref in path.name:
                removed_files.append(path.name)
    if not removed_files:
        raise PrismCtlError("mod_not_found", f"Mod '{mod_ref}' not found in instance '{instance_id}'")
    if not dry_run:
        for filename in removed_files:
            path = instance.mods_dir / filename
            if path.exists():
                path.unlink()
        manifest["mods"] = kept
        write_manifest(instance, manifest)
    return {"ok": True, "instance_id": instance_id, "removed": removed_files, "planned": dry_run}


def mod_update(root: PrismRoot, instance_id: str, mod_ref: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    manifest = read_manifest(instance)
    managed = manifest.get("mods", [])
    targets = [m for m in managed if not mod_ref or mod_ref in {m.get("id"), m.get("slug"), m.get("file")}]
    if not targets:
        raise PrismCtlError("mod_not_found", f"No managed mods matched {mod_ref!r}" if mod_ref else "No managed mods found")
    results = []
    for item in targets:
        if item.get("provider") != "modrinth" or not item.get("slug"):
            results.append({"id": item.get("id"), "skipped": True, "reason": "unsupported_provider"})
            continue
        mod_remove(root, instance_id, item.get("file") or item.get("id"), dry_run=dry_run)
        results.append(mod_add(root, instance_id, f"modrinth:{item['slug']}", no_deps=False, dry_run=dry_run).get("mod"))
    return {"ok": True, "instance_id": instance_id, "updated": results, "planned": dry_run}


# ---------- accounts ----------

def _public_account_view(account: dict[str, Any]) -> dict[str, Any]:
    profile = account.get("profile") or {}
    return {
        "id": profile.get("id"),
        "name": profile.get("name"),
        "active": bool(account.get("active")),
        "can_play_minecraft": ((account.get("entitlement") or {}).get("canPlayMinecraft")),
        "owns_minecraft": ((account.get("entitlement") or {}).get("ownsMinecraft")),
    }


def _find_account(accounts_data: dict[str, Any], account_ref: str) -> dict[str, Any]:
    for account in accounts_data.get("accounts", []):
        profile = account.get("profile") or {}
        if account_ref in {profile.get("id"), profile.get("name")}:
            return account
    raise PrismCtlError("account_not_found", f"Account '{account_ref}' not found")


def account_list(root: PrismRoot) -> dict[str, Any]:
    data = root.read_accounts()
    return {"ok": True, "accounts": [_public_account_view(a) for a in data.get("accounts", [])]}


def account_inspect(root: PrismRoot, account_ref: str) -> dict[str, Any]:
    data = root.read_accounts()
    account = _find_account(data, account_ref)
    return {"ok": True, "account": _public_account_view(account)}


def account_use(root: PrismRoot, account_ref: str, instance_id: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    data = root.read_accounts()
    account = _find_account(data, account_ref)
    profile = account.get("profile") or {}
    if instance_id:
        instance = root.instance(instance_id)
        cfg = read_instance_cfg(instance)
        cfg["General"]["InstanceAccountId"] = profile.get("id", "")
        cfg["General"]["UseAccountForInstance"] = "true"
        if not dry_run:
            write_instance_cfg(instance, cfg)
        return {"ok": True, "account": _public_account_view(account), "instance_id": instance_id, "planned": dry_run}
    for item in data.get("accounts", []):
        item["active"] = item is account
    if not dry_run:
        root.write_accounts(data)
    return {"ok": True, "account": _public_account_view(account), "planned": dry_run}


def account_refresh(root: PrismRoot, account_ref: str) -> dict[str, Any]:
    # Not reimplementing auth refresh; this reports current state for now.
    return account_inspect(root, account_ref)


def account_login(root: PrismRoot, provider: str, dry_run: bool = False) -> dict[str, Any]:
    if provider != "microsoft":
        raise PrismCtlError("provider_not_supported", f"Unsupported login provider '{provider}'")
    cmd = ["prismlauncher", "--dir", str(root.root)]
    if dry_run:
        return {"ok": True, "planned": True, "command": cmd, "provider": provider}
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return {
        "ok": True,
        "provider": provider,
        "command": cmd,
        "pid": proc.pid,
        "note": "Prism Launcher opened; complete Microsoft login in the GUI.",
    }


# ---------- logs / launch / resolve ----------

def resolve_instance(root: PrismRoot, instance_id: str) -> dict[str, Any]:
    instance = root.instance(instance_id)
    pack = read_mmc_pack(instance)
    return {"ok": True, "instance_id": instance_id, "components": pack.get("components", [])}


def latest_launcher_log(root: PrismRoot) -> Path | None:
    if not root.logs_dir.exists():
        return None
    files = list(root.logs_dir.glob("PrismLauncher-*.log"))
    return max(files, key=lambda p: p.stat().st_mtime, default=None)


def read_log(root: PrismRoot, kind: str, instance_id: str | None = None, tail: bool = False, grep: str | None = None) -> dict[str, Any]:
    if kind == "launcher":
        path = latest_launcher_log(root)
        if not path:
            raise PrismCtlError("log_not_found", "No Prism launcher logs found")
    elif kind == "game":
        if not instance_id:
            raise PrismCtlError("instance_required", "Game logs require an instance id")
        instance = root.instance(instance_id)
        path = instance.minecraft_dir / "logs" / "latest.log"
        if not path.exists():
            raise PrismCtlError("log_not_found", f"No game log found for instance '{instance_id}'")
    else:
        raise PrismCtlError("log_kind_invalid", f"Unsupported log kind '{kind}'")

    lines = path.read_text(errors="replace").splitlines()
    if grep:
        lines = [line for line in lines if grep in line]
    if tail:
        lines = lines[-50:]
    return {"ok": True, "kind": kind, "instance_id": instance_id, "path": str(path), "lines": lines}


def build_launch_command(root: PrismRoot, instance_id: str, account: str | None = None, server: str | None = None,
                         wait: bool = False) -> list[str]:
    cmd = ["prismlauncher", "--dir", str(root.root)]
    if account:
        cmd += ["-a", account]
    if server:
        cmd += ["-s", server]
    cmd += ["-l", instance_id]
    return cmd


def launch_instance(root: PrismRoot, instance_id: str, account: str | None = None, server: str | None = None,
                    wait: bool = False, dry_run: bool = False) -> dict[str, Any]:
    _ = inspect_instance(root.instance(instance_id))
    cmd = build_launch_command(root, instance_id, account=account, server=server, wait=wait)
    if dry_run:
        return {"ok": True, "planned": True, "command": cmd, "instance_id": instance_id}
    if wait:
        completed = subprocess.run(cmd, check=False)
        return {"ok": completed.returncode == 0, "instance_id": instance_id, "command": cmd, "returncode": completed.returncode}
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return {"ok": True, "instance_id": instance_id, "command": cmd, "pid": proc.pid}


def launch_status(root: PrismRoot, instance_id: str) -> dict[str, Any]:
    # Heuristic only: search process list for likely Prism/Minecraft processes for this instance.
    try:
        output = subprocess.check_output(["ps", "-eo", "pid=,args="], text=True)
    except Exception as exc:
        raise PrismCtlError("process_scan_failed", f"Failed to inspect processes: {exc}")
    matches = []
    for line in output.splitlines():
        if instance_id not in line:
            continue
        stripped = line.strip()
        pid, _, args = stripped.partition(" ")
        if "prismctl" in args:
            continue
        if not any(token in args for token in ["prismlauncher", "java", "org.prismlauncher.EntryPoint"]):
            continue
        matches.append({"pid": int(pid), "args": args})
    return {"ok": True, "instance_id": instance_id, "running": bool(matches), "processes": matches}


# ---------- pack / meta ----------

def pack_import(root: PrismRoot, source: str, instance_id: str | None = None, dry_run: bool = False) -> dict[str, Any]:
    cmd = ["prismlauncher", "--dir", str(root.root), "-I", source]
    if dry_run:
        return {"ok": True, "planned": True, "command": cmd, "instance_id": instance_id}
    completed = subprocess.run(cmd, check=False)
    return {"ok": completed.returncode == 0, "command": cmd, "returncode": completed.returncode}


def pack_export(root: PrismRoot, instance_id: str, fmt: str, out_path: str, dry_run: bool = False) -> dict[str, Any]:
    instance = root.instance(instance_id)
    if not instance.exists:
        raise PrismCtlError("instance_not_found", f"Instance '{instance_id}' not found")
    if fmt not in {"zip", "modrinth"}:
        raise PrismCtlError("format_not_supported", f"Unsupported export format '{fmt}'")
    out = Path(out_path).expanduser()
    if out.suffix.lower() != ".zip":
        out = out.with_suffix(".zip")
    if dry_run:
        return {"ok": True, "planned": True, "instance_id": instance_id, "format": fmt, "out": str(out)}
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(instance.path.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=path.relative_to(instance.path))
    return {
        "ok": True,
        "instance_id": instance_id,
        "format": fmt,
        "out": str(out),
        "note": "This is a Prism instance archive export. For format=modrinth it is not a canonical .mrpack manifest export yet.",
    }


def meta_sync(root: PrismRoot, minecraft: str | None = None, loader: str | None = None, loader_version: str | None = None) -> dict[str, Any]:
    fetched: list[str] = []
    ensure_meta_index(root, "index")
    ensure_meta_index(root, "net.minecraft")
    ensure_meta_index(root, "org.lwjgl3")
    fetched += ["index", "net.minecraft", "org.lwjgl3"]
    if minecraft:
        ensure_meta_version(root, "net.minecraft", minecraft)
        fetched.append(f"net.minecraft:{minecraft}")
    if loader:
        if loader != "fabric":
            raise PrismCtlError("loader_not_supported", f"Loader {loader!r} is not supported yet")
        ensure_meta_index(root, "net.fabricmc.fabric-loader")
        fetched.append("net.fabricmc.fabric-loader")
        if minecraft:
            ensure_meta_version(root, "net.fabricmc.intermediary", minecraft)
            fetched.append(f"net.fabricmc.intermediary:{minecraft}")
        if loader_version:
            ensure_meta_version(root, "net.fabricmc.fabric-loader", loader_version)
            fetched.append(f"net.fabricmc.fabric-loader:{loader_version}")
    return {"ok": True, "fetched": fetched}
