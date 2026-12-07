# 0004 — Seeder único via management command

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

Existiam duas formas de popular o banco com dados de teste: um script
standalone (`seed_db_script.py`) e um management command do Django
(`populate_db`). Manter dois seeders em paralelo gera divergência de dados,
confusão sobre qual é o canônico e risco de um ficar desatualizado.

## Decisão

A semeadura do banco é feita **exclusivamente** pelo management command
`manage.py populate_db`, localizado em
`site_manage/management/commands/populate_db.py`.

- O script standalone duplicado `seed_db_script.py` foi removido.
- O `recreate_db.sh` invoca o command (`manage.py populate_db`).

## Consequências

- Uma única fonte de verdade para dados de seed.
- Integração natural com o Django (acesso ao ORM, settings e app registry sem
  bootstrap manual).
- Qualquer automação de recriação de banco deve chamar o command, não um script
  avulso.

## Alternativas consideradas

- **Manter o script standalone:** rejeitado; duplica lógica e sai do ciclo de
  vida do Django.
- **Fixtures (`loaddata`):** não adotado neste momento; o command permite lógica
  procedural (relacionamentos, cálculos) que fixtures estáticas não expressam
  bem.
