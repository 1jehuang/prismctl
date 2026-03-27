# prismctl

Agent-friendly CLI for managing Prism Launcher instances.

## Goals

- Create and inspect Prism instances without the GUI
- Install loaders like Fabric and NeoForge
- Add and remove mods from providers like Modrinth
- Launch Prism instances in a machine-friendly way
- Provide stable JSON output for agents and scripts

## Why

Prism Launcher has useful command-line flags for launching and importing, but many important workflows are still GUI-oriented. `prismctl` is intended to be a thin automation layer on top of Prism rather than a replacement for Prism.

## Planned commands

```bash
prismctl instance list
prismctl instance inspect <id> --json
prismctl instance create --id <id> --mc-version <version> --loader fabric
prismctl mod add <id> modrinth:jsmacrosce
prismctl mod list <id>
prismctl validate <id>
prismctl launch <id> --account <profile>
```

## Status

Initial scaffold and CLI spec.

See [SPEC.md](./SPEC.md).
