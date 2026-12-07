# 0003 — Organização de testes por pacote `tests/`

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

O app `site_manage` possuía simultaneamente um módulo `tests.py` na raiz **e**
um pacote `tests/`. Em Python/Django, o arquivo `tests.py` e o pacote `tests/`
ocupam o mesmo nome `site_manage.tests`; o módulo sombreava o pacote, de modo
que a descoberta de testes nunca executava o conteúdo do pacote `tests/`. Pior,
o `tests.py` sombreador mirava um contrato de API já removido.

## Decisão

- Os testes de cada app vivem **somente no pacote `tests/`** (ex.:
  `site_manage/tests/` e `users/tests/`).
- O `site_manage/tests.py` sombreador foi removido.
- Nenhum app deve ter ao mesmo tempo `tests.py` e `tests/`.

## Consequências

- A descoberta de testes volta a funcionar; os testes do pacote `tests/` passam
  a ser coletados e executados.
- Remover o shadowing expôs uma falha pré-existente que estava mascarada
  (ver seção "Known issues" em `ARCHITECTURE.md` —
  `test_config_integration.py::test_get_configuration`). O comportamento não foi
  alterado; a falha apenas deixou de ficar invisível.

## Alternativas consideradas

- **Manter `tests.py` e renomear o pacote:** rejeitado; o padrão da comunidade é
  um pacote `tests/` por app quando há múltiplos arquivos de teste.
- **Manter ambos e ajustar a descoberta:** rejeitado; a colisão de nomes é
  inerente e confusa.
