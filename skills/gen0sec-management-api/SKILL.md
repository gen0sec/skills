---
name: gen0sec-management-api
description: Reads and changes Gen0Sec workspace security rules through the Management API at api.gen0sec.com. Covers access rules and lists, L3/L4 firewall rules, smart firewall rules, WAF rules, WAF rate-limit rules and managed rule settings, with safe writes (Idempotency-Key, ETag and If-Match, batch). Use when the user wants to list, inspect, create, update or delete Gen0Sec rules from the command line or a script, or asks about the Management API, its error codes or its permissions.
---

# Gen0Sec Management API

The Management API manages the security content of a Gen0Sec workspace over
HTTPS and JSON. Every resource has the same shape, so what works for one rule
kind works for the others.

## Rules you MUST follow

1. **The API key comes only from the environment variable `GEN0SEC_API_KEY`.**
   Never ask the user for the key in the conversation. Never print it, echo
   it, write it to a file or put it in a command line. If the variable is not
   set, tell the user to set it in their shell and restart the session.
2. **Confirm before every write.** Before running `create`, `replace` or
   `delete`, run it with `--dry-run`, show the user the method, the full URL
   and the JSON body, and wait for a clear yes. Reads (GET) need no confirmation. A delete or a replace of a rule that
   is in use can change what the firewall allows, so say what it will do.
3. **Do not guess schemas.** Fetch the specification (no key needed) and read
   the exact fields, enums and limits for the kind you are about to write:

   ```sh
   curl -sS "${GEN0SEC_API_URL:-https://api.gen0sec.com}/management/v1/openapi.yaml"
   ```

   The JSON form is at `/management/v1/openapi.json`.
4. **Check expressions before sending them.** See "Expression rules" below.

## Connect

- Base URL: `https://api.gen0sec.com`. The environment variable
  `GEN0SEC_API_URL` overrides it, for another deployment. Use `https` only
  (the helper also allows `http` on localhost).
- Authentication: `Authorization: Bearer $GEN0SEC_API_KEY`. The key belongs to
  one workspace and carries permissions such as `waf:read`. A call outside the
  key's workspace is `403 scope_mismatch`; a missing permission is
  `403 missing_permission`. See [errors](references/errors.md).
- Workspace: a rule path looks like
  `/management/v1/workspaces/{workspace_id}/access-rules`. Ask the user for the
  workspace ID (a UUID, not a secret). Keep it in a shell variable such as
  `$WORKSPACE_ID`.
- Send `Content-Type: application/json` on writes. Errors come back as
  `application/problem+json`.

## The five operations

Each resource, for example `waf-rules`, has:

| Operation | Request | Success |
|---|---|---|
| list | `GET .../waf-rules` | 200 `{items, next_page_token}` |
| create | `POST .../waf-rules` | 201, the rule, `ETag`, `Location` |
| get | `GET .../waf-rules/{id}` | 200, the rule, `ETag` |
| replace | `PUT .../waf-rules/{id}` | 200, the rule, `ETag` |
| delete | `DELETE .../waf-rules/{id}` | 204 |

There is no PATCH. Every operation of every resource is listed in
[operations](references/operations.md), with its permission.

## The helper script

Use `scripts/g0s_mgmt.py` (Python 3, standard library only) instead of raw
curl. It reads the key from `GEN0SEC_API_KEY` and nowhere else, never prints
it, refuses redirects and plain `http` except on localhost, and accepts only
the paths listed in [operations](references/operations.md). Call it by the
skill's absolute base directory (the one Claude is given when the skill
loads), never by a relative path: the working directory is not the skill's.

```sh
S="<skill base dir>/scripts/g0s_mgmt.py"
P=/management/v1/workspaces/$WORKSPACE_ID/waf-rules

python3 "$S" get     $P/$RULE_ID                   # one rule, with its ETag
python3 "$S" list    $P --query enabled=true       # every page
python3 "$S" create  $P --data @/abs/path/rule.json [--idempotency-key KEY]
python3 "$S" create  $P/$ID/approve               # an action: no body
python3 "$S" replace $P/$RULE_ID --data @/abs/path/rule.json --if-match '"ETAG"'
python3 "$S" delete  $P/$RULE_ID --if-match '"ETAG"'
```

- `--data` takes `@file` or `-` (standard input), and must be JSON. Give the
  file as an absolute path, or use `-`, because the working directory is not
  the skill's.
- `create` sends a new `Idempotency-Key` (a UUID) unless you pass one, and only
  for operations that declare it. Actions such as approve and dismiss take no
  body and no key: leave `--data` out. An operation that needs a body refuses
  to run without `--data`. The columns `Body` and `Headers` of
  [operations](references/operations.md) say which is which.
- `create` on the batch path refuses (exit 2, nothing sent) a batch with a
  PUT or DELETE operation that has no non-empty `if_match`. `--force` sends it
  anyway; use it only when the user says to overwrite.
- `replace` and `delete` need `--if-match ETAG` or `--force`. Prefer
  `--if-match`; use `--force` only when the user says to overwrite.
- `--dry-run` prints the method, URL, headers (the key is redacted) and body,
  and sends nothing. Use it to show the user what a write will do.
- Output is JSON on stdout: `{"status", "etag", "location", "body"}`. An
  error goes to stderr as `HTTP <status> <code>: <detail>`, followed by the
  field errors. Exit codes: 0 success, 1 API or network error, 2 wrong usage
  or environment (no key, bad path).

Never write the key into a command. The helper reads it from the environment,
and the key stays out of the transcript.

## Pagination

Lists return `{"items": [...], "next_page_token": "..."}`. Pass the token back
as `page_token`, with the same filters. The helper's `list` does this for you
and stops after 100 pages (`"truncated": true`, with the next token) or when
the API repeats a token (exit 1). `page_size` is 1 to 100 and defaults
to 50. The token is absent or empty on the last page. Stop when you have the
rule you need; do not page through a large list without a reason. Filters are
resource specific (for example `name`, `action`, `enabled`, `tags`); an
unknown filter is a 422, never ignored.

## Safe writes

- **Create: send `Idempotency-Key`.** The helper does. Use a fresh random string (a UUID) per
  intended create, at most 255 characters. A retry with the same key and body
  within 24 hours returns the first result and creates nothing more. The same
  key with a different body is rejected. If the created rule was deleted in
  the meantime, the retry is `409 conflict`: use a new key.
- **Replace and delete: send `If-Match`.** The helper requires it (or
  `--force`; an empty `--if-match` is refused). Read the rule first (GET), keep
  its `ETag`, and send it back as `If-Match`. If the rule changed since, the
  write fails with `412 version_conflict`. On a 412, GET the rule again, show
  the user what changed, and ask again before retrying. Never retry a 412
  blindly, and never drop `If-Match` to force a write without the user's
  say-so.
- **Replace overwrites.** PUT sets every writable field. A field you leave out
  returns to its default, and `tags` left out removes every tag. Start from the
  GET response, change what the user asked for, and send the whole body. Do
  not send read-only fields (`id`, `version`, `created_at`, `updated_at`,
  `workspace_id`).
- **Canonical values.** Input that is valid but not canonical (a CIDR with
  host bits set, a country code in lower case, a non-UTC timestamp) is rejected
  with a 422 that names the canonical form. Use that form; the API never
  rewrites input.
- **Several changes that belong together.** `POST .../batch` applies creates,
  replaces and deletes across resource types in one transaction, all or
  nothing, up to 100 operations. Use it when an intermediate state is unsafe,
  such as adding allow rules and the drop rule they protect. It does not accept
  `Idempotency-Key`. Give every PUT and DELETE operation an `if_match` (the
  ETag you read). The helper refuses a batch without one unless `--force`, and
  it refuses a blank or `*` ETag the same way, because the server treats
  both as no check. A failed batch applied nothing and can be resent. Each
  operation's error names `operations[i]`.
- Writes are synchronous. The response is the rule as stored. A deleted rule
  is a 404 afterwards.

## Rule kinds

Details and field notes are in [rules](references/rules.md).

| Kind | Path under `workspaces/{workspace_id}` | Permission |
|---|---|---|
| Access rule (IP, network, ASN, country) | `/access-rules` | `access_rules:*` |
| Access rule list (a named feed of access rules) | `/access-rule-lists` | `access_rules:*` |
| Firewall rule (L3/L4 packet rule) | `/firewall-rules` | `firewall_rules:*` |
| Smart firewall rule (expression on connections) | `/smart-firewall-rules` | `smart_firewall_rules:*` |
| WAF rule (expression on HTTP requests) | `/waf-rules` | `waf:*` |
| WAF rate-limit rule | `/waf-rate-limit-rules` | `waf:*` |
| Managed WAF rule setting | `/managed-waf-rules` | `waf:*` |
| Managed smart firewall rule setting | `/managed-smart-firewall-rules` | `smart_firewall_rules:*` |
| IDS threat class setting | `/managed-ids-rules` | `ids_rules:*` |
| Fleet-ban source setting and policies | `/managed-fleet-ban-sources`, `/fleet-ban-policies` | `fleet_ban_policies:*` |
| Tags | `/tags` | `tags:*` |

`:*` stands for `:read` (list, get), `:write` (create, replace) and `:delete`.
Also available: `GET .../agents` (`agents:read`), `.../lateral-detections`,
`.../rule-agent-counts` and `GET /management/v1/continents/{code}`.

Managed settings switch rules that Gen0Sec ships on or off for the workspace.
They do not define rule logic. The setting's ID is the managed rule's ID.

## Expression rules

WAF rules, WAF rate-limit rules and smart firewall rules carry a Wirefilter
`expression`. The API validates it when it is set or changed. An invalid one is
`422 validation_failed` with the parser's message under `body.expression`. If
the validator cannot give a verdict the write is a `503`, and nothing is saved.

The two kinds use different field sets. Mixing them is the common mistake:

- **WAF** (`waf-rules`, `waf-rate-limit-rules`): HTTP request fields such as
  `http.request.path`.
- **Smart firewall** (`smart-firewall-rules`): connection fields such as
  `ip.src` and `tcp.dst_port`. `http.*` fields are rejected.

If the Gen0Sec MCP server is connected, check an expression before the write.
`validate_waf_expression` takes a `rule_type` of `waf` or `smart_firewall`, and
`get_rule_fields` returns the fields allowed for that `rule_type`. These tools
only check; they do not call this API or save anything. Without the MCP server,
rely on the API's own 422.

## Order of work for a change

1. Read the current state (list or get) and show the user the relevant rule.
2. Fetch the spec if the schema is not already in front of you.
3. Draft the change. Check any expression.
4. Run the write with `--dry-run`, show it, and wait for the user's yes.
5. Run it without `--dry-run`: `create` (it sends `Idempotency-Key`) or
   `replace` and `delete` with `--if-match`.
6. Read the response. Report the status, the rule `id` and its new `ETag`. On
   an error, report the `code` and `detail`, and see
   [errors](references/errors.md) before retrying.

## References

- [rules](references/rules.md): the fields and constraints of each rule kind,
  and example bodies.
- [errors](references/errors.md): problem responses, every code, and what to
  do for each.
- [operations](references/operations.md): every path, method and permission,
  generated from the public specification.
