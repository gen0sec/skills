---
name: gen0sec-rules
description: Writes and checks Gen0Sec rule expressions (Wirefilter) for the WAF and the smart firewall, using the Gen0Sec MCP server to read the live field list and to validate and test every expression before it is proposed. Use when the user wants to write, review, fix or explain a WAF or smart firewall rule expression, block or allow traffic by path, header, body, IP, ASN, country or JA4 fingerprint, or asks why an expression is rejected or does not match.
---

# Gen0Sec rule expressions

A Gen0Sec rule has an expression, written in Wirefilter, and an action. This
skill writes and checks the expression with the Gen0Sec MCP server. The
server is bundled with the `gen0sec` plugin as `plugin:gen0sec:gen0sec`. If
its tools are not available, tell the user to run `/mcp` and sign in to it,
and stop: do not guess at the syntax.

Two rule types use different field sets. Pick one first.

| `rule_type` | Matches | Actions |
|---|---|---|
| `waf` (the default) | HTTP requests, layer 7: `http.request.*`, headers, body, `ip.*`, `threat.*`, `signal.*` | `block`, `challenge`, `ratelimit`, `allow` |
| `smart_firewall` | Connections, layers 3 and 4, and fingerprints. No `http.request.*` | `block`, `allow` |

## Rules you MUST follow

1. **Validate before you propose.** Call `validate_waf_expression` on every
   expression. Pass `rule_type` as `waf` or `smart_firewall`. If it returns
   `valid: false`, read the error, fix the expression and validate again. Show
   the user only an expression that validated.
2. **Test before you call it done.** Call `validate_waf_expression_with_tests`
   with the expression in `rule`. Cover at least one request or connection that
   must match and one that must not, and say which results you expected. With
   no `test` object the server uses mock data, which proves little. Describe
   the result as what was tested, not as proof that the rule is right.
3. **Get the field list from the server, not from memory.** Call
   `get_rule_fields` with the `rule_type`. It is the field and function list
   that validation accepts. The static `wafcontext://fields` resource and
   `smartfirewallcontext://fields` can lag behind it. Use only fields it
   returns.
4. **Check against the Synapse version in use.** The WAF scheme differs by
   Synapse release. If the user names a version, pass `synapse_version`
   to the validation tools and to `get_rule_fields`.
   Without it they use the latest scheme. It has no effect on `smart_firewall`.
5. **Do not apply a rule yourself.** To create or change a rule in a workspace,
   use the `gen0sec-management-api` skill. It asks for confirmation before
   every write. Never ask the user for an API key.

## Workflow

1. Decide the `rule_type` from what the user wants to match. A path, header,
   cookie or body means `waf`. An address, port, ASN, country or fingerprint
   with no HTTP content means `smart_firewall`.
2. Call `get_rule_fields` for that type.
3. For syntax you are unsure of, read `wafcontext://operators`,
   `wafcontext://functions` and `wafcontext://values`. `get_waf_context`
   returns all six `wafcontext://` documents in one call. They cover the WAF
   language; the smart firewall uses the same operators and values.
4. Write the simplest expression that does the job. The limit is 4,096
   characters.
5. Validate, test, then show the expression, the action and the tests.
6. Offer to apply it with the `gen0sec-management-api` skill. Do not apply it
   unasked.

## Syntax in short

- A simple expression is `<field> <operator> <value>`: `http.request.method eq "POST"`.
- Combine with `and`, `or` and `not`. **`and` binds tighter than `or`.**
  `a or b and c` means `a or (b and c)`. Parenthesise whenever you mix them.
- Comparison operators include `eq` (`==`), `ne`, `lt`, `le`, `gt`, `ge`,
  `contains`, `matches` (regex), `wildcard`, `strict wildcard` and `in`.
  Write the English operators in lowercase.
- `starts_with()` and `ends_with()` are function calls, not operators.
- Strings are case-sensitive. Wrap the field in `lower()` to ignore case.
- Sets: `ip.src in {203.0.113.0/24 198.51.100.7}`, `http.request.port in {80 443}`.

Read [`references/waf-pitfalls.md`](references/waf-pitfalls.md) before you
write or review a WAF rule. It lists the mistakes that make a rule pass
validation and still never match, or match too much. Read
[`references/smart-firewall.md`](references/smart-firewall.md) for smart
firewall rules.

## What validation does not tell you

- A valid expression can still miss the attack. Validation checks syntax and
  field names. The tests check only the inputs you gave them.
- `valid: true` does not say the rule is safe to enable. A broad `block` rule
  can cut off real users. Say so when the expression is wide, and suggest
  testing it on a narrow scope first.
