# Gen0Sec skills

Claude skills for the [Gen0Sec](https://gen0sec.com) platform. A skill is a
folder with a `SKILL.md` that Claude loads when a task matches its
description.

## Skills

| Skill | Use it to |
|---|---|
| [`gen0sec-management-api`](skills/gen0sec-management-api/SKILL.md) | Read and change workspace rules through the Gen0Sec Management API: access rules and lists, firewall, smart firewall, WAF and WAF rate-limit rules, and managed rule settings. |

## Install

Claude Code is the supported client. Run the installer:

```sh
curl -fsSL https://raw.githubusercontent.com/gen0sec/skills/main/install.sh | sh
```

It adds this repository as a plugin marketplace, installs the
`gen0sec-management-api` plugin, and connects the Gen0Sec MCP server at
`https://mcp.gen0sec.com/mcp`. The plugin declares that server in its
`.mcp.json`, so installing the plugin is what connects it. Running the
installer twice changes nothing.

Then:

1. Set `GEN0SEC_API_KEY` in your shell profile and restart your shell. Never
   paste the key into a chat. The installer never asks for it.
2. In Claude Code, run `/mcp` and sign in to the `gen0sec` server. The MCP
   server signs you in with OAuth and needs no key.

Pass flags after `sh -s --`:

```sh
curl -fsSL https://raw.githubusercontent.com/gen0sec/skills/main/install.sh | sh -s -- --no-mcp
```

| Flag | Effect |
|---|---|
| `--no-skill` | Do not install the plugin. Only connect the MCP server with `claude mcp add`. |
| `--no-mcp` | Do not run `claude mcp add`. The plugin still bundles the MCP server; toggle it off in `/mcp` if you do not want it. |
| `--scope user\|project` | Where to install. The default is `user`. |
| `--dry-run` | Print the commands and change nothing. |
| `--force` | Let the copy fallback overwrite a different installed skill. |
| `-h`, `--help` | Show the usage. |

Without the `claude` CLI on `PATH`, the installer prints where to get Claude
Code and, unless you pass `--no-skill`, copies the skill into
`~/.claude/skills/` (`.claude/skills/` with `--scope project`). It refuses to
overwrite a different copy without `--force`. The copy has no MCP server.

### The manual commands

The installer runs these:

```sh
claude plugin marketplace add gen0sec/skills --scope user
claude plugin install gen0sec-management-api@gen0sec-skills --scope user
```

With `--no-skill` it runs this instead, unless a server named `gen0sec`
exists:

```sh
claude mcp add --transport http --scope user gen0sec https://mcp.gen0sec.com/mcp
```

Inside Claude Code, the plugin commands are
`/plugin marketplace add gen0sec/skills` and
`/plugin install gen0sec-management-api@gen0sec-skills`.

### By copying a skill

```sh
git clone https://github.com/gen0sec/skills.git
cp -r skills/skills/gen0sec-management-api ~/.claude/skills/
```

Use `.claude/skills/` inside a project to share the skill with that project
only.

### Uninstall

```sh
claude plugin uninstall gen0sec-management-api --scope user
claude plugin marketplace remove gen0sec-skills
claude mcp remove gen0sec            # only if you added the server with --no-skill
rm -rf ~/.claude/skills/gen0sec-management-api   # only if you copied the skill
```

## Credentials

Skills never ask for a secret in the conversation. The Management API skill
reads its API key from the `GEN0SEC_API_KEY` environment variable. Set it in
your shell before you start Claude.

## Development

```sh
make help      # list the targets
make test      # run the tests
make lint      # static checks
```

Some tests compare the skill with the public Management API specification
and need network access. They fail in CI when the specification cannot be
fetched.

## License

Apache-2.0. See [LICENSE](LICENSE).
