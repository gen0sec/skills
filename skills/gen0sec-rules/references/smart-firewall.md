# Smart firewall rules

Smart firewall rules are evaluated on layer 3 and 4 data and on fingerprints,
before an HTTP request is parsed. Use `rule_type` `smart_firewall` with every
tool call.

## Fields

- The WAF names `http.request.*` (for example `http.request.path`) are NOT in
  this scheme. Validation rejects them.
- The only `http.` fields are `http.host`, `http.method`, `http.path` and
  `http.user_agent`.
- The rest are connection and fingerprint fields, in the families `ip.*`,
  `tcp.*`, `udp.*`, `tls.*`, `dns.*`, `ja4*`, `threat.*`, `ids.*`, `ml.*`,
  `flow.*`, `edge.*` and `identity.*`.
- Call `get_rule_fields` with `rule_type` `smart_firewall` for the full,
  current list and the type of each field. The static
  `smartfirewallcontext://fields` resource is a copy of it and can lag.

## Functions

The only functions are `any` and `all`. The WAF functions (`lower`,
`url_decode` and the others) are not available. Use
operators instead: `ip.src in {192.0.2.0/24}`, `contains`, `matches`,
`wildcard`.

## Actions

`block` (the default) and `allow`.

## Example

```txt
ip.src in {192.0.2.0/24} and ja4t == "64240_2-4-8-1-3_1460_10"
```

Validate it with `rule_type` `smart_firewall`. Test one input that matches and
one that does not. The `smart_firewall_rule_generation_prompt` prompt of the
MCP server walks through the same steps.
