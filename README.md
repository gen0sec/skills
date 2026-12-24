# Gen0Sec skills

The `gen0sec` plugin for [Claude Code](https://claude.com/product/claude-code):
Claude skills for the [Gen0Sec](https://gen0sec.com) platform, plus the Gen0Sec
MCP server. A skill is a folder with a `SKILL.md` that Claude loads when a
task matches its description. Installing the plugin gives you all of them.

## Skills

| Skill | Use it to |
|---|---|
| [`gen0sec-management-api`](skills/gen0sec-management-api/SKILL.md) | Read and change workspace rules through the Gen0Sec Management API: access rules and lists, firewall, smart firewall, WAF and WAF rate-limit rules, and managed rule settings. |
| [`gen0sec-rules`](skills/gen0sec-rules/SKILL.md) | Write and check Gen0Sec rule expressions (Wirefilter) for the WAF and the smart firewall, validated with the Gen0Sec MCP server before you use them. |

## Install

Claude Code is the supported client. Run the installer:

```sh
curl -fsSL https://raw.githubusercontent.com/gen0sec/skills/main/install.sh | sh
```

It adds this repository as a plugin marketplace, installs the
`gen0sec` plugin, and connects the Gen0Sec MCP server at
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
Code and, unless you pass `--no-skill`, copies every skill into
`~/.claude/skills/` (`.claude/skills/` with `--scope project`). It refuses to
overwrite a different copy without `--force`. The copy has no MCP server.

### The manual commands

The installer runs these:

```sh
claude plugin marketplace add gen0sec/skills --scope user
claude plugin marketplace update gen0sec-skills
claude plugin install gen0sec@gen0sec-skills --scope user
```

With `--no-skill` it runs this instead, unless a server named `gen0sec`
exists:

```sh
claude mcp add --transport http --scope user gen0sec https://mcp.gen0sec.com/mcp
```

Inside Claude Code, the plugin commands are
`/plugin marketplace add gen0sec/skills`,
`/plugin marketplace update gen0sec-skills` and
`/plugin install gen0sec@gen0sec-skills`.

### By copying skills

```sh
git clone https://github.com/gen0sec/skills.git
cp -r skills/skills/* ~/.claude/skills/
```

Use `.claude/skills/` inside a project to share the skills with that project
only. A copied skill has no MCP server, so `gen0sec-rules` needs the server
from the `--no-skill` command above.

### Renamed plugin

The plugin was called `gen0sec-management-api` and is now `gen0sec`, with
every skill in this repository. If you installed the old name, refresh the
marketplace and restart Claude Code:

```sh
claude plugin marketplace update gen0sec-skills
```

The marketplace lists `gen0sec-management-api` as renamed to `gen0sec`, so the
refresh moves your install to the new name.

### Uninstall

```sh
claude plugin uninstall gen0sec --scope user
claude plugin marketplace remove gen0sec-skills
claude mcp remove gen0sec            # only if you added the server with --no-skill
rm -rf ~/.claude/skills/gen0sec-*    # only if you copied the skills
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

### Releases

The plugin version lives in `.claude-plugin/plugin.json` only; the
marketplace entry does not repeat it. Bump `version` by hand in the commit
that releases a change, because Claude Code updates an installed plugin only
when its version changes. `make lint` runs `claude plugin validate . --strict`
when the `claude` CLI is on `PATH`.

Some tests compare the skill with the public Management API specification
and need network access. They fail in CI when the specification cannot be
fetched.

## License

Apache-2.0. See [LICENSE](LICENSE).
