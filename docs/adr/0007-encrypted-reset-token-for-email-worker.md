# 0007 — Token de reset cifrado para o worker de e-mail

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

O endpoint de reset de senha persiste apenas o **hash SHA-256** do token
(fix-10) — o token em texto plano nunca é gravado. O e-mail de redefinição,
porém, é enviado por um **worker assíncrono externo** que consome o canal Redis
`payroll.events`. Como o worker precisa do token bruto para montar o link, e o
banco só tem o hash, o worker ficava sem como obtê-lo: o evento carregava apenas
o `token_id` (id opaco da linha), insuficiente para reconstruir o link.

Decidiu-se **manter o worker assíncrono** (em vez de enviar o e-mail de forma
síncrona no request) e resolver a entrega do token por um canal protegido.

## Decisão

O token bruto é **cifrado** (Fernet, AES simétrico autenticado) e somente o
**ciphertext** trafega no evento Redis. O banco continua guardando apenas o
hash; o texto plano nunca é persistido nem transmitido em claro.

- `utils/token_crypto.py` expõe `encrypt_reset_token` / `decrypt_reset_token`.
- A chave vem de `EMAIL_TOKEN_ENCRYPTION_KEY` (chave Fernet, base64 url-safe de
  32 bytes). Se não definida, é **derivada de `SECRET_KEY`**
  (`urlsafe_b64encode(sha256(SECRET_KEY))`), para funcionar em dev e permitir
  que o worker reproduza a mesma chave a partir do segredo compartilhado.
- O evento `user.password_reset_requested` passa a incluir `token_ciphertext`
  (além de `token_id`, `email`, `user_name`, `tenant_id`).

### Contrato do evento (para o worker)

```json
{
  "event_type": "user.password_reset_requested",
  "data": {
    "email": "user@example.com",
    "token_id": 123,
    "token_ciphertext": "<Fernet token>",
    "user_name": "Fulano",
    "tenant_id": "42"
  }
}
```

O worker obtém o token bruto com `Fernet(key).decrypt(token_ciphertext)`, usando
a mesma chave (`EMAIL_TOKEN_ENCRYPTION_KEY` ou derivada de `SECRET_KEY`).

## Consequências

- O token bruto nunca é persistido nem trafega em texto plano; quem tiver apenas
  acesso ao Redis (sem a chave) não consegue montar o link de reset.
- Backend e worker passam a **compartilhar um segredo** (a chave Fernet, ou o
  `SECRET_KEY` que a deriva) — é preciso provisioná-lo em ambos.
- Adiciona a dependência `cryptography` ao backend (e ao worker).
- A cifra Fernet embute timestamp; o worker pode validar TTL, mas a expiração de
  verdade continua no `PasswordResetToken` (1h), checada no confirm.

## Alternativas consideradas

- **Enviar o e-mail de forma síncrona no request** (com o token em mãos, sem
  Redis): rejeitado — acoplaria o request ao SMTP e mudaria a arquitetura de
  envio assíncrono já adotada.
- **Colocar o token bruto em claro no evento:** rejeitado — reintroduz o segredo
  no canal Redis, anulando o objetivo do fix-10.
