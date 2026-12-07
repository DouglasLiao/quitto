# 0002 — `models.py` como shim de re-export explícito

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

Na estrutura em camadas (ver ADR 0001), os modelos ORM passaram a residir em
`<app>/infrastructure/models.py`. Porém o Django espera, por convenção, que os
modelos de um app sejam descobertos a partir de `<app>/models.py` para derivar
o `app_label` e para que migrations e o admin funcionem sem configuração extra.

## Decisão

Cada app em camadas mantém um `models.py` na raiz como **shim de re-export**: um
arquivo fino que importa explicitamente os modelos de `infrastructure/models.py`
e os relista em `__all__`.

- `site_manage/models.py` re-exporta os modelos de
  `site_manage/infrastructure/models.py`.
- `users/models.py` re-exporta os modelos de `users/infrastructure/models.py`.

As importações são **explícitas** (nada de `import *`) e `__all__` declara a
superfície pública. Além disso, cada `AppConfig.ready()` importa
`infrastructure.models` para garantir que o registro de modelos do Django os
encontre.

## Consequências

- Mantém-se o `app_label` padrão do Django e a compatibilidade com migrations/
  admin sem apontar `label`/`app_label` manualmente.
- A camada de infraestrutura fica separada da convenção do framework: o código
  de domínio/aplicação importa de `<app>.models` sem conhecer a localização
  física.
- Custo: existe um arquivo extra por app que precisa ser mantido em sincronia
  quando um modelo é adicionado/removido.

## Alternativas consideradas

- **Definir os modelos direto em `<app>/models.py`:** rejeitado; viola a
  separação de camadas do ADR 0001.
- **`from ... import *`:** rejeitado; esconde a superfície pública e dificulta
  o lint. Optou-se por imports explícitos + `__all__`.
- **Configurar `app_label` manualmente nos modelos:** rejeitado por ser mais
  verboso e frágil que o shim.
