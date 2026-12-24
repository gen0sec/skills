# Errors

Every error is RFC 9457 `application/problem+json`
(https://www.rfc-editor.org/rfc/rfc9457), including those from authentication.
Branch on `code`, never on `detail`.

```json
{
  "status": 422,
  "title": "Unprocessable Entity",
  "code": "validation_failed",
  "detail": "validation failed",
  "errors": [
    {"location": "body.expression", "message": "...", "value": "..."}
  ]
}
```

`errors` lists each bad field. `location` is like `body.expression` or
`body.operations[2]`, and `message` says what is wrong, often with the
canonical form to use.

## Codes

| Code | Status | Meaning and what to do |
|---|---|---|
| `bad_request` | 400 | The request is malformed. Fix the request. |
| `unauthenticated` | 401 | The key is missing, wrong or revoked. Tell the user to check `GEN0SEC_API_KEY`. Never ask for the key. |
| `payment_required` | 402 | The plan does not cover the call. |
| `plan_feature_missing` | 402 | The plan lacks a feature the rule needs, for example the `challenge` WAF action. Use another value or ask the user to change plan. |
| `plan_limit_reached` | 402 | The plan's cap on this rule kind is reached. Delete a rule or change plan. |
| `forbidden` | 403 | The request is not allowed. |
| `missing_permission` | 403 | The key lacks the permission for this operation. The permission is in operations table. The user must use a key that has it. |
| `scope_mismatch` | 403 | The workspace in the path is not the key's workspace. Use the right workspace ID or key. |
| `not_found` | 404 | No such rule in this workspace. A deleted rule is also a 404. |
| `method_not_allowed` | 405 | The method does not exist for that path. There is no PATCH. |
| `conflict` | 409 | The request conflicts with the stored state, for example an idempotent retry after the rule was deleted. Use a new `Idempotency-Key`, or read the state again. |
| `already_exists` | 409 | A rule, tag or list with that identity exists. Read it and replace it instead. |
| `version_conflict` | 412 | `If-Match` is stale: the rule changed since you read it. GET it again, show the user the change, and ask before retrying. |
| `request_too_large` | 413 | The body is too large. |
| `unsupported_media_type` | 415 | Send `Content-Type: application/json`. |
| `validation_failed` | 422 | A field is invalid, an expression does not parse, a value is not canonical, or an unknown filter was sent. Read `errors[]`. |
| `idempotency_key_reused` | 422 | The `Idempotency-Key` was used before with a different body. Use a new key for a new request. |
| `rate_limited` | 429 | Too many requests. Wait, then retry with the same `Idempotency-Key` for a create. |
| `internal_error` | 500 | A server error. A retry is safe for a read, and for a create with the same `Idempotency-Key`. |
| `service_unavailable` | 503 | A dependency is down, for example the expression checker. Nothing was saved. Retry later. |

## Retrying safely

- A read can always be retried.
- A create is safe to retry only with the same `Idempotency-Key` and body.
- A replace or delete with `If-Match` is safe to retry: a stale tag fails with
  412 instead of overwriting.
- A batch that failed applied nothing; resend it as it is.
- Do not loop on a 4xx. Except `rate_limited`, the same request fails the same
  way. Fix the cause or ask the user.

## 412 handling, step by step

1. `GET` the rule again and keep the new `ETag`.
2. Compare it with what you read before, and tell the user what changed.
3. If the user still wants the change, build it from the new state, show it
   and wait for a yes.
4. Send it with the new `ETag` in `If-Match`.
