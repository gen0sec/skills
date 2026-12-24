# Rule kinds

Field notes for each rule kind. The specification is the source of truth for
exact types, limits and enums: fetch
`/management/v1/openapi.yaml` (no key needed) before you write a body. Paths
below are under `workspaces/{workspace_id}` after `/management/v1/`.

Common to the rule kinds that carry them:

- `tags`: names of tags (workspace or managed). A name no tag has creates a
  workspace tag. Left out on replace, it removes every tag.
- `expires_at`: UTC with whole seconds, like `2026-12-31T23:59:59Z`. It must be
  in the future when creating.
- `enabled`: whether the rule applies. It defaults to true on expression rules.
- `order` or `priority`: lower runs first. Left out, a new rule goes last and
  an existing one keeps its place.
- Read-only fields in responses: `id`, `version`, `created_at`, `updated_at`,
  `workspace_id`. Do not send them.

## Access rules: `/access-rules`

Allow or block an IP address or network, an ASN or a country. Permission
`access_rules:*`.

Required: `type` (`ipv4`, `ipv6`, `asn`, `country`), `value`, `action`
(`block`, `allow`). Values are canonical: a network is written by its first
address (`203.0.113.0/24`), an ASN as `AS13335`, a country as `US`. Anything
else is a 422 that names the canonical form. ASN rules need a plan that
includes them.

```json
{"type": "ipv4", "value": "203.0.113.0/24", "action": "block",
 "description": "scanner range", "tags": ["scanners"]}
```

`GET /management/v1/continents/{code}` lists a continent's countries. A
continent rule is one country rule per country.

## Access rule lists: `/access-rule-lists`

A named group of access rules, published as a threat feed. Required: `name`.
`rule_ids` holds the member access rule IDs; left out on replace it empties the
list. `feed_format`: `plain`, `cisco`, `checkpoint`, `nftables`.
`feed_family`: `both`, `v4`, `v6`. `feed_action`: `block`, `allow`. `slug` is
derived from the name on create and kept on replace. Changing it changes the
feed URL. Lists do not change what is enforced.

## Firewall rules: `/firewall-rules`

L3/L4 packet rules. Permission `firewall_rules:*`.

Required: `name`, `direction` (`ingress`, `egress`), `ip_version` (4 or 6),
`action` (`allow`, `block`, `drop`, `reject`). Optional: `protocol` (`any`,
`tcp`, `udp`, `icmp`), `source`, `destination` (address or CIDR in canonical
form), `source_ports`, `destination_ports` (`22` or `1024-65535`), `tcp_flags`,
`conn_state`, `priority`, `enabled`, `expires_at`, `description`, `tags`.

- Rules with the same `name` form one ruleset.
- A rule needs a `source`, a `destination` or a `conn_state` to match on.
- A `/0` network is refused.
- `conn_state` is a comma list in the order `established`, `related`, `new`,
  `invalid`, `untracked`.
- `tcp_flags` takes forms like `syn`, `syn & ack`, `syn | fin` or `syn,ack/ack`.

A firewall rule can cut off the host that you are using to reach the API. Put
the allow rule for your own access first, or send both in one batch.

```json
{"name": "edge", "direction": "ingress", "ip_version": 4, "action": "allow",
 "protocol": "tcp", "source": "203.0.113.0/24", "destination_ports": "22",
 "priority": 20}
```

## Smart firewall rules: `/smart-firewall-rules`

A Wirefilter expression on connections. Permission `smart_firewall_rules:*`.

Required: `name`, `expression`, `action` (`block`, `allow`, `log`). Optional:
`order`, `enabled`, `expires_at`, `description`, `tags`.

```json
{"name": "ssh from one range", "action": "allow",
 "expression": "ip.src in {203.0.113.0/24} and tcp.dst_port == 22"}
```

The expression is checked against the smart firewall field set, which has no
`http.*` fields. Check it with the MCP `validate_waf_expression` tool with
`rule_type` `smart_firewall`, if connected.

Lateral-movement detections are read at `/lateral-detections`. Approving one
(`POST .../lateral-detections/{id}/approve`) blocks the detected connection, so
it is a write that needs the user's confirmation. Dismissing one is
`.../dismiss`.

## WAF rules: `/waf-rules`

A Wirefilter expression on HTTP requests. Permission `waf:*`.

Required: `name`, `expression`, `action` (`block`, `allow`, `challenge`,
`content_scan`, `none`). `challenge` and `content_scan` need a plan that
includes them. The `ratelimit` action is set by Gen0Sec integrations only: a
rule that has it keeps it on replace, but you cannot switch a rule to it.

```json
{"name": "block wp-admin probes", "action": "block",
 "expression": "http.request.path contains \"/wp-admin\""}
```

Expression notes:

- The request path is normalised before matching, so `/%61dmin` matches
  `/admin`. The URI and the body are not normalised.
- Use `lower()` on a field only with lowercase patterns.
- `and` binds tighter than `or`. Add parentheses when you mix them.
- A body is raw bytes. Wrap it in `url_decode()` to inspect form data.

## WAF rate-limit rules: `/waf-rate-limit-rules`

Required: `name`, `expression` (the requests that are counted), `requests`
(per client per period), `period` (seconds), `duration` (seconds the action
applies), `action` (`block`, `challenge`, `none`).

```json
{"name": "login limit", "expression": "http.request.path eq \"/login\"",
 "requests": 10, "period": 60, "duration": 300, "action": "block"}
```

## Managed rule settings

Gen0Sec ships managed rules. These resources switch them for the workspace and
do not define logic.

- `/managed-waf-rules`, `/managed-smart-firewall-rules`: `managed_rule_id`
  (required), `enabled`. Off until switched on. Deleting the setting switches
  the rule off.
- `/managed-ids-rules`: `managed_rule_id`, `enabled`, `tier_override`
  (`alert` or `block`). A replace that leaves `tier_override` out clears it.
- `/managed-fleet-ban-sources`: `managed_source_id`, `enabled`,
  `min_agents_override`.
- `/fleet-ban-policies`: `source` (one policy per source), `eligible`,
  `min_agents`.

The setting's ID is the managed rule's ID. List the resource to find the IDs
and each rule's state. Getting a rule that was never switched is a 404.

## Tags: `/tags`

Required: `name`. Optional: `color` (`#rrggbb`), `description`, `segment`.
Renaming a tag renames it on every rule that has it. A segment tag sends the
rules that carry it to the agents that carry the same tag, so its name is 1 to
64 characters of `a-z`, `0-9`, `_` and `-`.
