# Operations

Generated from the public specification by `scripts/gen_operations.py`. Do not
edit by hand. The specification is the source of truth:
https://api.gen0sec.com/management/v1/openapi.json

Every path starts with `/management/v1`. `{workspace_id}` is the workspace UUID
and `{id}` the resource UUID.


## Access rule lists

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/access-rule-lists` | `list-access-rule-lists` | `access_rules:read` | List access rule lists |
| POST | `/management/v1/workspaces/{workspace_id}/access-rule-lists` | `create-access-rule-list` | `access_rules:write` | Create access rule list |
| GET | `/management/v1/workspaces/{workspace_id}/access-rule-lists/{id}` | `get-access-rule-list` | `access_rules:read` | Get access rule list |
| PUT | `/management/v1/workspaces/{workspace_id}/access-rule-lists/{id}` | `replace-access-rule-list` | `access_rules:write` | Replace access rule list |
| DELETE | `/management/v1/workspaces/{workspace_id}/access-rule-lists/{id}` | `delete-access-rule-list` | `access_rules:delete` | Delete access rule list |

## Access rules

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/continents/{code}` | `get-continent` | `access_rules:read` | Get a continent's countries |
| GET | `/management/v1/workspaces/{workspace_id}/access-rules` | `list-access-rules` | `access_rules:read` | List access rules |
| POST | `/management/v1/workspaces/{workspace_id}/access-rules` | `create-access-rule` | `access_rules:write` | Create access rule |
| GET | `/management/v1/workspaces/{workspace_id}/access-rules/{id}` | `get-access-rule` | `access_rules:read` | Get access rule |
| PUT | `/management/v1/workspaces/{workspace_id}/access-rules/{id}` | `replace-access-rule` | `access_rules:write` | Replace access rule |
| DELETE | `/management/v1/workspaces/{workspace_id}/access-rules/{id}` | `delete-access-rule` | `access_rules:delete` | Delete access rule |

## Agents

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/agents` | `list-agents` | `agents:read` | List agents |
| GET | `/management/v1/workspaces/{workspace_id}/rule-agent-counts` | `list-rule-agent-counts` | `agents:read` | Count the agents each rule applies to |

## Batch

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| POST | `/management/v1/workspaces/{workspace_id}/batch` | `apply-batch` | see description | Apply a batch of changes |

## Firewall rules

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/firewall-rules` | `list-firewall-rules` | `firewall_rules:read` | List firewall rules |
| POST | `/management/v1/workspaces/{workspace_id}/firewall-rules` | `create-firewall-rule` | `firewall_rules:write` | Create firewall rule |
| GET | `/management/v1/workspaces/{workspace_id}/firewall-rules/{id}` | `get-firewall-rule` | `firewall_rules:read` | Get firewall rule |
| PUT | `/management/v1/workspaces/{workspace_id}/firewall-rules/{id}` | `replace-firewall-rule` | `firewall_rules:write` | Replace firewall rule |
| DELETE | `/management/v1/workspaces/{workspace_id}/firewall-rules/{id}` | `delete-firewall-rule` | `firewall_rules:delete` | Delete firewall rule |

## Lateral movement

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/lateral-detections` | `list-lateral-detections` | `smart_firewall_rules:read` | List lateral detections |
| GET | `/management/v1/workspaces/{workspace_id}/lateral-detections/{id}` | `get-lateral-detection` | `smart_firewall_rules:read` | Get lateral detection |
| POST | `/management/v1/workspaces/{workspace_id}/lateral-detections/{id}/approve` | `approve-lateral-detection` | `smart_firewall_rules:write` | Approve a lateral detection |
| POST | `/management/v1/workspaces/{workspace_id}/lateral-detections/{id}/dismiss` | `dismiss-lateral-detection` | `smart_firewall_rules:write` | Dismiss a lateral detection |

## Managed rules

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/fleet-ban-policies` | `list-fleet-ban-policies` | `fleet_ban_policies:read` | List fleet-ban policies |
| POST | `/management/v1/workspaces/{workspace_id}/fleet-ban-policies` | `create-fleet-ban-policy` | `fleet_ban_policies:write` | Create fleet-ban policy |
| GET | `/management/v1/workspaces/{workspace_id}/fleet-ban-policies/{id}` | `get-fleet-ban-policy` | `fleet_ban_policies:read` | Get fleet-ban policy |
| PUT | `/management/v1/workspaces/{workspace_id}/fleet-ban-policies/{id}` | `replace-fleet-ban-policy` | `fleet_ban_policies:write` | Replace fleet-ban policy |
| DELETE | `/management/v1/workspaces/{workspace_id}/fleet-ban-policies/{id}` | `delete-fleet-ban-policy` | `fleet_ban_policies:delete` | Delete fleet-ban policy |
| GET | `/management/v1/workspaces/{workspace_id}/managed-fleet-ban-sources` | `list-managed-fleet-ban-sources` | `fleet_ban_policies:read` | List fleet-ban sources |
| POST | `/management/v1/workspaces/{workspace_id}/managed-fleet-ban-sources` | `create-managed-fleet-ban-source` | `fleet_ban_policies:write` | Create fleet-ban source setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-fleet-ban-sources/{id}` | `get-managed-fleet-ban-source` | `fleet_ban_policies:read` | Get fleet-ban source setting |
| PUT | `/management/v1/workspaces/{workspace_id}/managed-fleet-ban-sources/{id}` | `replace-managed-fleet-ban-source` | `fleet_ban_policies:write` | Replace fleet-ban source setting |
| DELETE | `/management/v1/workspaces/{workspace_id}/managed-fleet-ban-sources/{id}` | `delete-managed-fleet-ban-source` | `fleet_ban_policies:delete` | Delete fleet-ban source setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-ids-rules` | `list-managed-ids-rules` | `ids_rules:read` | List IDS threat classes |
| POST | `/management/v1/workspaces/{workspace_id}/managed-ids-rules` | `create-managed-ids-rule` | `ids_rules:write` | Create IDS threat class setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-ids-rules/{id}` | `get-managed-ids-rule` | `ids_rules:read` | Get IDS threat class setting |
| PUT | `/management/v1/workspaces/{workspace_id}/managed-ids-rules/{id}` | `replace-managed-ids-rule` | `ids_rules:write` | Replace IDS threat class setting |
| DELETE | `/management/v1/workspaces/{workspace_id}/managed-ids-rules/{id}` | `delete-managed-ids-rule` | `ids_rules:delete` | Delete IDS threat class setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-smart-firewall-rules` | `list-managed-smart-firewall-rules` | `smart_firewall_rules:read` | List managed smart firewall rules |
| POST | `/management/v1/workspaces/{workspace_id}/managed-smart-firewall-rules` | `create-managed-smart-firewall-rule` | `smart_firewall_rules:write` | Create managed smart firewall rule setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-smart-firewall-rules/{id}` | `get-managed-smart-firewall-rule` | `smart_firewall_rules:read` | Get managed smart firewall rule setting |
| PUT | `/management/v1/workspaces/{workspace_id}/managed-smart-firewall-rules/{id}` | `replace-managed-smart-firewall-rule` | `smart_firewall_rules:write` | Replace managed smart firewall rule setting |
| DELETE | `/management/v1/workspaces/{workspace_id}/managed-smart-firewall-rules/{id}` | `delete-managed-smart-firewall-rule` | `smart_firewall_rules:delete` | Delete managed smart firewall rule setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-waf-rules` | `list-managed-waf-rules` | `waf:read` | List managed WAF rules |
| POST | `/management/v1/workspaces/{workspace_id}/managed-waf-rules` | `create-managed-waf-rule` | `waf:write` | Create managed WAF rule setting |
| GET | `/management/v1/workspaces/{workspace_id}/managed-waf-rules/{id}` | `get-managed-waf-rule` | `waf:read` | Get managed WAF rule setting |
| PUT | `/management/v1/workspaces/{workspace_id}/managed-waf-rules/{id}` | `replace-managed-waf-rule` | `waf:write` | Replace managed WAF rule setting |
| DELETE | `/management/v1/workspaces/{workspace_id}/managed-waf-rules/{id}` | `delete-managed-waf-rule` | `waf:delete` | Delete managed WAF rule setting |

## Smart firewall rules

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/smart-firewall-rules` | `list-smart-firewall-rules` | `smart_firewall_rules:read` | List smart firewall rules |
| POST | `/management/v1/workspaces/{workspace_id}/smart-firewall-rules` | `create-smart-firewall-rule` | `smart_firewall_rules:write` | Create smart firewall rule |
| GET | `/management/v1/workspaces/{workspace_id}/smart-firewall-rules/{id}` | `get-smart-firewall-rule` | `smart_firewall_rules:read` | Get smart firewall rule |
| PUT | `/management/v1/workspaces/{workspace_id}/smart-firewall-rules/{id}` | `replace-smart-firewall-rule` | `smart_firewall_rules:write` | Replace smart firewall rule |
| DELETE | `/management/v1/workspaces/{workspace_id}/smart-firewall-rules/{id}` | `delete-smart-firewall-rule` | `smart_firewall_rules:delete` | Delete smart firewall rule |

## Tags

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/tags` | `list-tags` | `tags:read` | List tags |
| POST | `/management/v1/workspaces/{workspace_id}/tags` | `create-tag` | `tags:write` | Create tag |
| GET | `/management/v1/workspaces/{workspace_id}/tags/{id}` | `get-tag` | `tags:read` | Get tag |
| PUT | `/management/v1/workspaces/{workspace_id}/tags/{id}` | `replace-tag` | `tags:write` | Replace tag |
| DELETE | `/management/v1/workspaces/{workspace_id}/tags/{id}` | `delete-tag` | `tags:delete` | Delete tag |

## WAF rules

| Method | Path | Operation | Permission | Summary |
|---|---|---|---|---|
| GET | `/management/v1/workspaces/{workspace_id}/waf-rate-limit-rules` | `list-waf-rate-limit-rules` | `waf:read` | List WAF rate-limit rules |
| POST | `/management/v1/workspaces/{workspace_id}/waf-rate-limit-rules` | `create-waf-rate-limit-rule` | `waf:write` | Create WAF rate-limit rule |
| GET | `/management/v1/workspaces/{workspace_id}/waf-rate-limit-rules/{id}` | `get-waf-rate-limit-rule` | `waf:read` | Get WAF rate-limit rule |
| PUT | `/management/v1/workspaces/{workspace_id}/waf-rate-limit-rules/{id}` | `replace-waf-rate-limit-rule` | `waf:write` | Replace WAF rate-limit rule |
| DELETE | `/management/v1/workspaces/{workspace_id}/waf-rate-limit-rules/{id}` | `delete-waf-rate-limit-rule` | `waf:delete` | Delete WAF rate-limit rule |
| GET | `/management/v1/workspaces/{workspace_id}/waf-rules` | `list-waf-rules` | `waf:read` | List WAF rules |
| POST | `/management/v1/workspaces/{workspace_id}/waf-rules` | `create-waf-rule` | `waf:write` | Create WAF rule |
| GET | `/management/v1/workspaces/{workspace_id}/waf-rules/{id}` | `get-waf-rule` | `waf:read` | Get WAF rule |
| PUT | `/management/v1/workspaces/{workspace_id}/waf-rules/{id}` | `replace-waf-rule` | `waf:write` | Replace WAF rule |
| DELETE | `/management/v1/workspaces/{workspace_id}/waf-rules/{id}` | `delete-waf-rule` | `waf:delete` | Delete WAF rule |
