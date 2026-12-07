# 0001 — Estrutura em camadas do backend (DDD/CQRS por app)

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

O backend Django (`payroll-backend`) evoluiu do padrão tradicional "Fat Models /
Fat Views" para uma organização por camadas inspirada em Clean Architecture e
DDD. Com o crescimento das regras de negócio da folha de pagamento PJ, era
preciso codificar uma convenção clara de onde cada tipo de código reside,
evitando que apps diferentes adotassem layouts divergentes.

## Decisão

Apps que contêm regra de negócio relevante (`users`, `site_manage`) seguem o
layout em camadas, da borda para o núcleo:

- **`api/`** — entrega HTTP: `views.py`, `serializers.py`, `urls.py`. Única
  responsabilidade é expor endpoints e fazer a ponte HTTP.
- **`application/`** — orquestração em estilo CQRS: `commands/` (escritas:
  services que mutam estado) e `queries/` (leituras: `selectors.py`).
- **`domain/`** — lógica de negócio pura, sem dependência de ORM/framework.
  **Existe apenas quando há lógica de domínio real** (ex.:
  `site_manage/domain/payroll_calculator.py`). O app `users` não possui `domain/`.
- **`infrastructure/`** — detalhes técnicos: modelos ORM (`models.py`),
  concerns transversais (auth, paginação, permissões, signals), Redis e
  gateways de e-mail.

Apps triviais, sem regra de negócio significativa, **permanecem flat** de
propósito. O `app_emails` usa o layout Django padrão (`models.py`,
`services.py`, `views.py`, `admin.py`) — adicionar camadas a um app quase vazio
seria over-engineering. `utils/` é um pacote de helpers compartilhados, não um
app em camadas.

## Consequências

- Localização previsível do código; separação clara entre entrega, aplicação,
  domínio e infraestrutura.
- Inconsistência deliberada e documentada: nem todo app é em camadas. A regra é
  "camadas proporcionais à complexidade", não "camadas em todo lugar".
- A ausência de `domain/` em um app é sinal intencional de que ele não tem
  lógica de domínio própria, não um esquecimento.

## Alternativas consideradas

- **Layout Django padrão em todos os apps:** rejeitado para apps com regra de
  negócio; mistura HTTP, persistência e lógica no mesmo arquivo.
- **Camadas uniformes em todos os apps (inclusive triviais):** rejeitado por
  over-engineering em apps como `app_emails`.
