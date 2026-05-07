# Autoprproj - Handoff de Contexto (Maio/2026)

## Visao geral
Autoprproj e um app desktop em Python/Tkinter para criar estrutura de producao e projetos Adobe Premiere (YouTube/Reels) sem terminal.

Principais entregas ja implementadas:
- Setup completo da estrutura CONTENT_FACTORY.
- Criacao de projeto YouTube/Reels com numeracao automatica por ano/mes.
- Templates .prproj externos e editaveis sem recompilar.
- Importacao/movimentacao de arquivos na criacao do projeto (video principal, inserts, imagens, audio).
- Definicao de projeto modelo (YouTube/Reels) com backup do modelo anterior.
- Splash Screen profissional com progresso e componentes carregados.
- Dialogs de progresso com parse de linhas PROGRESS:<percent>:<mensagem>.
- Executavel Windows (.exe via PyInstaller) com icone e branding.

## Localizacao atual
Projeto foi movido para:
- C:/Program Files/autoprproj

Arquivo desta passagem foi criado no diretorio atual para voce mover manualmente:
- HANDOFF_CONTEXT.md

## Estrutura principal do projeto
- app/
  - content_factory_gui.pyw
  - app_metadata.py
- scripts/
  - setup_content_factory.py
  - create_project.py
  - set_project_model.py
- config/
  - app_metadata.json
  - .content_factory_gui.json (runtime)
- templates/
  - premiere/
  - project_models/
- assets/icons/
- Autoprproj.spec
- Autoprproj.exe

## GUI (arquivo principal)
Arquivo:
- app/content_factory_gui.pyw

Classes principais:
- SplashScreen
- ContentFactoryApp

Comportamento atual:
- Abre maximizada (zoomed).
- Tema interno escuro.
- Menu superior tradicional do Windows (Ajuda > Sobre) restaurado.
- Tentativa de aplicar dark mode nativo via uxtheme + DWM no frame da janela.
- Splash mostra logo, nome, versao, descricao, dev info e logs de startup.

Observacao:
- Em Tkinter, o menu nativo do Windows pode nao respeitar dark mode em todos os ambientes (dependencia de versao do Windows/Tk).

## Metadados centralizados
Arquivos:
- app/app_metadata.py
- config/app_metadata.json

Campos:
- name
- version
- last_update
- description
- developer_name
- developer_email
- developer_pix

Uso:
- Splash e Sobre consomem a mesma fonte de metadados (evita duplicacao).

## Backend e fluxos
### 1) setup_content_factory.py
- Cria estrutura CONTENT_FACTORY.
- Semeia templates:
  - 00_TEMPLATE_YOUTUBE.prproj
  - 00_TEMPLATE_REELS.prproj
- Emite progresso incremental.

### 2) create_project.py
Suporta:
- --model-root
- --main-files
- --insert-files
- --image-files
- --audio-files

Fluxo:
- Cria estrutura do projeto (FOOTAGE, AUDIO, PROJECT, THUMB etc.).
- Copia template .prproj (prioridade: modelo completo > seed externo > fallback local).
- Copia assets do modelo (FOOTAGE/AUDIO/THUMB) quando existirem.
- Move arquivos selecionados para pastas corretas.
- Opcionalmente abre o .prproj.

### 3) set_project_model.py
- Recebe pasta de projeto existente e tipo (youtube/reels).
- Faz backup do modelo atual em templates/project_models/Backup/<TYPE>.
- Atualiza:
  - templates/premiere/00_TEMPLATE_<TYPE>.prproj
  - templates/project_models/<TYPE>/PROJECT/... e assets FOOTAGE/AUDIO/THUMB.

## Build / empacotamento
Arquivo:
- Autoprproj.spec

Datas incluidos:
- assets/icons/icone_autoprproj.png
- assets/icons/autoprproj_icon.ico
- scripts/setup_content_factory.py
- scripts/create_project.py
- scripts/set_project_model.py

Comando de build:
- py -m PyInstaller Autoprproj.spec --noconfirm

## Estado atual validado
- Setup, criacao de projeto com selecao de arquivos e definicao de modelo integrados.
- Splash ativa e funcional.
- Menu superior Ajuda restaurado no formato tradicional.
- Executavel atualizado.

## Risco tecnico atual (importante)
Como o projeto esta em C:/Program Files/autoprproj, ha risco de permissao para escrita em:
- config/.content_factory_gui.json
- templates/premiere/*.prproj
- templates/project_models/**

Recomendacao de proximo passo (prioridade alta):
- Manter binarios em Program Files, mas migrar dados mutaveis para %LOCALAPPDATA%/Autoprproj.

## Proximos passos recomendados
1. Mover configuracoes e templates editaveis para AppData do usuario.
2. Implementar sincronizacao de versao com GitHub (quando repositorio existir), com cache e fallback offline.
3. Revisar README com troubleshooting de permissao no Windows.
4. Opcional: se menu nativo continuar claro em alguns ambientes, substituir por barra custom interna para controle total visual.
