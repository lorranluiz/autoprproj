# Autoprproj - Content Factory

Aplicativo desktop para criar a estrutura CONTENT_FACTORY e gerar novos projetos de video (YouTube/Reels) sem usar terminal.

## Estrutura

- app/
  - content_factory_gui.pyw
- scripts/
  - setup_content_factory.py
  - create_project.py
- assets/
  - icons/
    - icone_autoprproj.png
- config/
  - .content_factory_gui.json (criado automaticamente)
- logs/
- start_content_factory.bat

## Executar (Windows)

Clique duas vezes em `start_content_factory.bat`.

O launcher:

1. tenta abrir a GUI com Python ja instalado;
2. se nao encontrar Python, tenta instalar automaticamente via `winget`;
3. abre a GUI apos a instalacao.

## Fluxo da GUI

1. Criar toda a estrutura de producao do zero
2. Criar novo projeto (YouTube/Reels)

A GUI detecta automaticamente a pasta `CONTENT_FACTORY` e salva o ultimo caminho valido em `config/.content_factory_gui.json`.
