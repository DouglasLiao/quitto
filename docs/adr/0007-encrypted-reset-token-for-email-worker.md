# 0007 — Encrypted reset token for the e-mail worker

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

The password-reset endpoint persists only the **SHA-256 hash** of the token
(fix-10) — the plaintext token is never stored. The reset e-mail, however, is
sent by an **external asynchronous worker** that consumes the Redis channel
`payroll.events`. Because the worker needs the raw token to build the link, and
the database holds only the hash, the worker had no way to obtain it: the event
carried only `token_id` (the row's opaque id), which is not enough to
reconstruct the link.

The decision was to **keep the asynchronous worker** (rather than send the
e-mail synchronously in the request) and solve token delivery over a protected
channel.

## Decision

The raw token is **encrypted** (Fernet, authenticated symmetric AES) and only
the **ciphertext** travels in the Redis event. The database still stores only
the hash; the plaintext is never persisted and never transmitted in the clear.

- `utils/token_crypto.py` exposes `encrypt_reset_token` /
  `decrypt_reset_token`.
- The key comes from `EMAIL_TOKEN_ENCRYPTION_KEY` (a Fernet key: 32 bytes,
  url-safe base64). When it is not set, it is **derived from `SECRET_KEY`**
  (`urlsafe_b64encode(sha256(SECRET_KEY))`), so it works in development and lets
  the worker reproduce the same key from the shared secret.
- The `user.password_reset_requested` event now includes `token_ciphertext`
  (alongside `token_id`, `email`, `user_name`, `tenant_id`).

### Event contract (for the worker)

```json
{
  "event_type": "user.password_reset_requested",
  "data": {
    "email": "user@example.com",
    "token_id": 123,
    "token_ciphertext": "<Fernet token>",
    "user_name": "Jane Doe",
    "tenant_id": "42"
  }
}
```

The worker obtains the raw token with
`Fernet(key).decrypt(token_ciphertext)`, using the same key
(`EMAIL_TOKEN_ENCRYPTION_KEY`, or the one derived from `SECRET_KEY`).

## Consequences

- The raw token is never persisted and never travels in plaintext; anyone with
  Redis access alone (without the key) cannot build the reset link.
- The backend and the worker now **share a secret** (the Fernet key, or the
  `SECRET_KEY` that derives it) — it has to be provisioned in both.
- It adds the `cryptography` dependency to the backend (and to the worker).
- The Fernet ciphertext embeds a timestamp; the worker may validate a TTL, but
  real expiry still lives on `PasswordResetToken` (1h), checked at confirm time.

## Alternatives considered

- **Sending the e-mail synchronously in the request** (with the token in hand, no
  Redis): rejected — it would couple the request to SMTP and change the
  asynchronous delivery architecture already in place.
- **Putting the raw token in the clear in the event:** rejected — it
  reintroduces the secret into the Redis channel, defeating the purpose of
  fix-10.
