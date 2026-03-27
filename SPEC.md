# prismctl spec

> Current implementation note: the shipped CLI covers the core workflows in this spec, with Fabric as the currently supported loader. Some ambitious items in this document remain future-facing, especially canonical modpack export and richer provider support.

## Global flags

```bash
prismctl [--root PATH] [--json] [--quiet] [--verbose] [--dry-run]
```

## Commands

### Instances

```bash
prismctl instance list
prismctl instance inspect <instance-id>
prismctl instance create --id <instance-id> --mc-version <version> [--loader fabric|forge|neoforge|quilt] [--loader-version <version>]
prismctl instance delete <instance-id> --yes
prismctl instance clone <source-id> --id <new-id>
prismctl instance rename <instance-id> --name <new-name>
prismctl instance validate <instance-id>
```

### Loaders

```bash
prismctl loader inspect <instance-id>
prismctl loader set <instance-id> fabric [--version 0.18.5]
prismctl loader clear <instance-id>
prismctl loader versions fabric --mc-version 1.21.11
```

### Mods

```bash
prismctl mod search "jsmacros"
prismctl mod add <instance-id> modrinth:jsmacrosce
prismctl mod add <instance-id> modrinth:fabric-api
prismctl mod remove <instance-id> jsmacrosce
prismctl mod list <instance-id>
prismctl mod update <instance-id> [mod-id]
```

### Modpacks

```bash
prismctl pack import <path-or-url>
prismctl pack export <instance-id> --format modrinth --out file.mrpack
```

### Accounts

```bash
prismctl account list
prismctl account inspect <profile-or-id>
prismctl account use <profile-or-id> [--instance <instance-id>]
prismctl account refresh <profile-or-id>
prismctl account login microsoft
```

### Launching

```bash
prismctl launch <instance-id>
prismctl launch <instance-id> --account craftcreator
prismctl launch status <instance-id>
```

### Logs

```bash
prismctl log launcher <instance-id>
prismctl log game <instance-id>
prismctl log game <instance-id> --tail
```

### Metadata

```bash
prismctl resolve <instance-id>
prismctl meta sync
```

## Output contract

All commands should support `--json` with stable machine-readable structures.

## MVP

Focus first on:

- `instance list`
- `instance inspect`
- `instance create`
- `loader set`
- `mod add`
- `mod list`
- `validate`
- `launch`
