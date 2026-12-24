# WAF rule pitfalls

Each of these passes validation. Check every WAF expression against them, and
write a test that would catch the mistake.

## `lower()` and the pattern

`lower()` lowercases the field, so every literal compared with it MUST be
lowercase. `lower(http.request.body) matches "O:[0-9]+:"` never matches,
because the body is lowered to `o:4:` and the pattern still has a capital.

## The body and the URI are raw

`http.request.body` and `http.request.uri` are not decoded. A form post
encodes `:` as `%3A`, so the body holds `O%3A4%3A`, not `O:4:`. Wrap the field
in `url_decode()` when the content is form-encoded or the attack is encoded in
the URI.

`url_decode()` takes an optional flags string:

| Call | Effect |
|---|---|
| `url_decode(x)` | One pass. `+` becomes a space. |
| `url_decode(x, "r")` | Recursive: `%253A` becomes `%3A` and then `:`. |
| `url_decode(x, "u")` | Also decodes `%uXXXX` sequences. |
| `url_decode(x, "ur")` | Both. |

Use `"r"` when a double-encoded payload is a real risk. Validate the call
with the tool.

Like `lower()` and `starts_with()`, `url_decode()` needs a field as its
argument, not a literal string.

`http.request.path` is already normalised: `/%61dmin` arrives as `/admin`, so
a path `eq` check needs no `url_decode()`. The URI and the body are not.

## `and` and `or`

`http.request.method eq "POST" and http.request.path contains "/a" or http.request.path contains "/b"`
applies the `POST` guard to the first path only. The `/b` branch matches every
method. Write `method eq "POST" and (path contains "/a" or path contains "/b")`.

## The attack can arrive somewhere else

- A rule on `http.request.body` alone misses the same payload in a cookie.
  Read a header with `http.request.headers["cookie"][0]`. Header names are
  lowercase, and each value is an array.
- Shellshock-style payloads can arrive in `referer`, `cookie` or any other
  header. A rule that checks only the user agent misses them.
- To test every value of a header, index it with `[*]` and wrap the test in
  `any()` or `all()`. Validate the exact form with the tool.

## The query string is not in the path

`/innocent.php?f=../../../wp-config.php` has the path `/innocent.php`. A rule
that compares the path with `/wp-config.php` misses it. For traversal and file
names in parameters, check `http.request.uri` (path and query) or
`http.request.query`, with `url_decode()` if the payload may be encoded.

## Tests to write

For each WAF rule: the plain attack blocks, an encoded variant of it blocks,
the same payload in another place (a cookie, a header) is handled as the user
intends, and a harmless request does not match.
