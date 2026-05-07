# Autoprproj UXP Plugin

Painel UXP para Premiere Pro que automatiza importacao de midias e criacao de bins com base na estrutura de pastas do projeto.

## O que o plugin faz

- Detecta o projeto ativo no Premiere.
- Busca pastas FOOTAGE, AUDIO e THUMB na pasta do projeto (ou na pasta pai).
- Busca CONTENT_FACTORY/GLOBAL subindo na arvore de diretorios.
- Cria bins de topo (FOOTAGE, AUDIO, THUMB, GLOBAL) se ainda nao existirem.
- Recria hierarquia de subpastas para AUDIO, THUMB e GLOBAL.
- Evita reimportar arquivos ja presentes no mesmo bin.

## Como usar

1. Carregue o plugin no UXP Developer Tools.
2. No Premiere, abra o painel em Window > UXP Plugins > Autoprproj - Bins Import.
3. Clique em Detectar projeto para validar o projeto ativo.
4. Clique em Importar bins e midias para executar o processo.
5. Acompanhe os logs e contadores de importacao no painel.
