# agent-eval

This repository outlines a lightweight evaluation harness for agent outputs, tool calls and multi-turn traces. The harness is still in planning.

## Planned scope

- Rubric-based scoring of agent outputs
- Golden-trace regression checks
- Structured result reporting
- Designed to stay small and local-first

## Status

Public under [hummbl-io](https://github.com/hummbl-io).

Tests run locally. This repository intentionally omits GitHub Actions workflows to conserve Actions minutes.

## Handling evaluation data

Keep raw runs, transcripts and private prompts outside the checkout.
Use invented data for public examples, including tool arguments and results.
Review the complete staged diff locally before publishing, including file names
and metadata. [Report security issues privately](SECURITY.md).

## Check a proposed commit locally

Use Python 3.11 or later and Git with support for `--no-lazy-fetch`.
From the repository root, stage the intended files and run both commands.

```sh
python3 -I -S scripts/check_public_tree.py
python3 -I -S -m unittest discover -s tests -v
```

The first command inspects the full Git index, including unchanged tracked
files, files outside a sparse checkout and files added with `git add -f`.
It leaves unstaged edits and untracked files alone. The tests use temporary
repositories and synthetic examples.

| Exit | Meaning |
| --- | --- |
| `0` | The check completed without a match. |
| `1` | Review local-only paths or possible credentials in the index. |
| `2` | Inspection was incomplete. Check Git support, an empty index, unavailable objects, conflicts, symlinks or submodules. |

The check flags local run directories, trace files and credential paths
listed in [`.gitignore`](.gitignore). Path checks include parent directories,
so a file inside `.env.local/` also triggers a finding. The check looks for
common private key headers and selected token formats. Output omits file names and matching
text. A clean result cannot establish that prompts, identifiers or free
text are safe to publish. The check runs only when invoked.

## Federation

Part of the **Agent Tooling** federation. See the [federations index](https://github.com/hummbl-io/federations) for the full list.

### Related repositories

- [agent-provenance](https://github.com/hummbl-io/agent-provenance)
- [agent-lock](https://github.com/hummbl-io/agent-lock)
- [prompt-contract](https://github.com/hummbl-io/prompt-contract)
- [sparse-context](https://github.com/hummbl-io/sparse-context)
- [codemode-eval](https://github.com/hummbl-io/codemode-eval)
- [acve](https://github.com/hummbl-io/acve)

## License

Apache-2.0
