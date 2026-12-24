# Gen0Sec skills

Claude skills for the [Gen0Sec](https://gen0sec.com) platform. A skill is a
folder with a `SKILL.md` that Claude loads when a task matches its
description.

## Skills

| Skill | Use it to |
|---|---|
| [`gen0sec-management-api`](skills/gen0sec-management-api/SKILL.md) | Read and change workspace rules through the Gen0Sec Management API: access rules and lists, firewall, smart firewall, WAF and WAF rate-limit rules, and managed rule settings. |

## Install

### As a Claude Code plugin

```text
/plugin marketplace add gen0sec/skills
/plugin install gen0sec-management-api@gen0sec-skills
```

### By copying a skill

Copy a skill folder into your skills directory:

```sh
git clone https://github.com/gen0sec/skills.git
cp -r skills/skills/gen0sec-management-api ~/.claude/skills/
```

Use `.claude/skills/` inside a project to share the skill with that project
only.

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
