from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


# Script CLI para criar projetos YouTube/Reels dentro da estrutura CONTENT_FACTORY.
DEFAULT_SEED_TEMPLATE_NAME = "00_TEMPLATE_BASE.prproj"
DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME = "00_TEMPLATE_YOUTUBE.prproj"
DEFAULT_SEED_TEMPLATE_REELS_NAME = "00_TEMPLATE_REELS.prproj"
MODEL_DIR_NAME = "project_models"
MEDIA_AUDIO_FOLDER = "SOUNDS_AND_MUSIC"


def emit_progress(percent: int, message: str) -> None:
    print(f"PROGRESS:{max(0, min(100, percent))}:{message}", flush=True)

def parse_args() -> argparse.Namespace:
    # Define os argumentos aceitos no terminal.
    parser = argparse.ArgumentParser(
        description="Cria automaticamente um novo projeto de video (YouTube ou Reels)."
    )
    parser.add_argument(
        "project_type",
        nargs="?",
        choices=["youtube", "reels"],
        help="Tipo do projeto no formato simplificado: youtube ou reels.",
    )
    parser.add_argument(
        "project_name",
        nargs="?",
        help="Nome do projeto no formato simplificado.",
    )
    parser.add_argument(
        "--type",
        dest="type_opt",
        choices=["youtube", "reels"],
        help="Tipo do projeto: youtube ou reels.",
    )
    parser.add_argument(
        "--name",
        dest="name_opt",
        help="Nome do projeto.",
    )
    parser.add_argument(
        "--base-path",
        default=".",
        help="Caminho da pasta CONTENT_FACTORY.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Tenta abrir automaticamente o arquivo .prproj ao final.",
    )
    parser.add_argument(
        "--seed-youtube-template",
        default=None,
        help="Template .prproj fixo para projetos YouTube.",
    )
    parser.add_argument(
        "--seed-reels-template",
        default=None,
        help="Template .prproj fixo para projetos Reels.",
    )
    parser.add_argument(
        "--model-root",
        default=None,
        help="Diretorio raiz dos modelos completos do projeto.",
    )
    parser.add_argument(
        "--main-files",
        nargs="*",
        default=[],
        help="Arquivos do video principal.",
    )
    parser.add_argument(
        "--insert-files",
        nargs="*",
        default=[],
        help="Arquivos de videos para insercoes.",
    )
    parser.add_argument(
        "--image-files",
        nargs="*",
        default=[],
        help="Arquivos de imagens.",
    )
    parser.add_argument(
        "--audio-files",
        nargs="*",
        default=[],
        help="Arquivos de sons e trilhas sonoras.",
    )
    args = parser.parse_args()

    # Permite os dois formatos de execucao:
    # 1) python create_project.py youtube "nome"
    # 2) python create_project.py --type youtube --name "nome"
    selected_type = args.type_opt if args.type_opt is not None else args.project_type
    selected_name = args.name_opt if args.name_opt is not None else args.project_name

    if args.type_opt and args.project_type and args.type_opt != args.project_type:
        parser.error("Conflito entre tipo posicional e --type.")

    if args.name_opt and args.project_name and args.name_opt != args.project_name:
        parser.error("Conflito entre nome posicional e --name.")

    if selected_type is None:
        parser.error("Informe o tipo com formato simplificado ou --type.")

    if selected_name is None:
        parser.error("Informe o nome com formato simplificado ou --name.")

    # Validacoes de entrada para evitar execucao com parametros invalidos.
    if not selected_name or not selected_name.strip():
        parser.error("--name nao pode ser vazio.")

    if not args.base_path or not args.base_path.strip():
        parser.error("--base-path nao pode ser vazio.")

    # Evita nomes compostos apenas por separadores/espacos apos normalizacao.
    if not normalize_name(selected_name):
        parser.error("--name invalido apos normalizacao.")

    # Mantem interface interna unica para o restante do script.
    args.type = selected_type
    args.name = selected_name

    return args


def normalize_name(name: str) -> str:
    # Normaliza o nome para padrao de pasta/arquivo.
    return "_".join(name.strip().upper().split())


def get_prefix(project_type: str) -> str:
    return "YT" if project_type == "youtube" else "REEL"


def resolve_type_root(base_path: Path, project_type: str) -> Path:
    return base_path / "PROJECTS" / ("YOUTUBE" if project_type == "youtube" else "REELS")


def get_next_number(month_dir: Path, prefix: str) -> int:
    # Busca o maior numero ja existente no mes e retorna o proximo.
    max_number = 0
    if month_dir.exists():
        for item in sorted(month_dir.iterdir(), key=lambda p: p.name):
            if not item.is_dir():
                continue
            name = item.name
            expected_start = f"{prefix}_"
            if not name.startswith(expected_start):
                continue

            parts = name.split("_", 2)
            if len(parts) < 2:
                continue
            number_str = parts[1]
            if number_str.isdigit():
                max_number = max(max_number, int(number_str))

    return max_number + 1


def copy_template(source_dir: Path, destination_path: Path, required_suffix: str | None = None) -> None:
    # Copia o primeiro template encontrado; se nao houver, cria placeholder vazio.
    if source_dir.exists() and source_dir.is_dir():
        for file_path in sorted(source_dir.iterdir(), key=lambda p: p.name):
            if not file_path.is_file():
                continue
            if required_suffix and file_path.suffix.lower() != required_suffix.lower():
                continue
            shutil.copy2(file_path, destination_path)
            return

    # Fallback: cria arquivo vazio no destino para nao bloquear o fluxo.
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    destination_path.touch(exist_ok=False)


def copy_directory_contents(source_dir: Path, destination_dir: Path) -> None:
    if not source_dir.exists() or not source_dir.is_dir():
        return

    destination_dir.mkdir(parents=True, exist_ok=True)
    for item in sorted(source_dir.iterdir(), key=lambda p: p.name):
        target = destination_dir / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        elif item.is_file():
            shutil.copy2(item, target)


def replace_path_with_move(source_path: Path, destination_path: Path) -> None:
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    if destination_path.exists():
        if destination_path.is_dir():
            shutil.rmtree(destination_path)
        else:
            destination_path.unlink()
    shutil.move(str(source_path), str(destination_path))


def get_model_type_root(model_root: Path | None, project_type: str) -> Path | None:
    if model_root is None:
        return None
    return model_root / project_type.upper()


def copy_model_assets(model_root: Path | None, project_type: str, project_root: Path) -> None:
    type_root = get_model_type_root(model_root, project_type)
    if type_root is None or not type_root.exists() or not type_root.is_dir():
        return

    emit_progress(74, "Aplicando assets do modelo")
    copy_directory_contents(type_root / "FOOTAGE", project_root / "FOOTAGE")
    copy_directory_contents(type_root / "AUDIO", project_root / "AUDIO")
    copy_directory_contents(type_root / "THUMB", project_root / "THUMB")


def move_selected_files_to_project(project_root: Path, args: argparse.Namespace) -> None:
    mappings = [
        (args.main_files, project_root / "FOOTAGE" / "MAIN_VIDEO", 80, "Movendo video principal"),
        (args.insert_files, project_root / "FOOTAGE" / "INSERTS", 84, "Movendo videos de insercao"),
        (args.image_files, project_root / "FOOTAGE" / "IMAGES", 88, "Movendo imagens"),
        (args.audio_files, project_root / "AUDIO" / MEDIA_AUDIO_FOLDER, 92, "Movendo sons e trilhas"),
    ]

    for files, destination_dir, percent, status in mappings:
        if not files:
            continue
        emit_progress(percent, status)
        for file_value in files:
            source_path = Path(file_value).expanduser().resolve()
            if source_path.exists() and source_path.is_file():
                replace_path_with_move(source_path, destination_dir / source_path.name)


def copy_premiere_template(
    templates_premiere: Path,
    destination_path: Path,
    project_type: str,
    seed_youtube_template: Path | None,
    seed_reels_template: Path | None,
    model_root: Path | None,
) -> None:
    # Prioriza template fixo externo do tipo correspondente.
    emit_progress(58, "Selecionando template de Premiere")
    type_root = get_model_type_root(model_root, project_type)
    expected_name = (
        DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME if project_type == "youtube" else DEFAULT_SEED_TEMPLATE_REELS_NAME
    )
    if type_root is not None:
        model_project_file = type_root / "PROJECT" / expected_name
        if model_project_file.exists() and model_project_file.is_file():
            shutil.copy2(model_project_file, destination_path)
            emit_progress(68, "Template de Premiere copiado")
            return

    selected_seed = seed_youtube_template if project_type == "youtube" else seed_reels_template
    if selected_seed is not None:
        if not selected_seed.exists() or not selected_seed.is_file():
            raise FileNotFoundError(f"Template seed nao encontrado: {selected_seed}")
        shutil.copy2(selected_seed, destination_path)
        emit_progress(68, "Template de Premiere copiado")
        return

    # Fallback por nome esperado em CONTENT_FACTORY/TEMPLATES/PREMIERE.
    named_candidate = templates_premiere / expected_name
    if named_candidate.exists() and named_candidate.is_file():
        shutil.copy2(named_candidate, destination_path)
        emit_progress(68, "Template de Premiere copiado")
        return

    # Compatibilidade com template unico antigo.
    legacy_candidate = templates_premiere / DEFAULT_SEED_TEMPLATE_NAME
    if legacy_candidate.exists() and legacy_candidate.is_file():
        shutil.copy2(legacy_candidate, destination_path)
        emit_progress(68, "Template de Premiere copiado")
        return

    # Fallback final: usa o primeiro .prproj encontrado.
    if templates_premiere.exists() and templates_premiere.is_dir():
        for file_path in sorted(templates_premiere.iterdir(), key=lambda p: p.name):
            if file_path.is_file() and file_path.suffix.lower() == ".prproj":
                shutil.copy2(file_path, destination_path)
                emit_progress(68, "Template de Premiere copiado")
                return

    raise FileNotFoundError(
        "Nenhum template .prproj valido foi encontrado. "
        f"Coloque arquivos em: {templates_premiere / DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME} "
        f"e {templates_premiere / DEFAULT_SEED_TEMPLATE_REELS_NAME}"
    )


def create_youtube_project(base_path: Path, normalized_name: str) -> tuple[Path, Path, Path]:
    # Cria a estrutura de projeto YouTube sem sobrescrever diretorios existentes.
    emit_progress(24, "Montando hierarquia de pastas YouTube")
    now = datetime.now()
    year = f"{now.year}"
    month = f"{now.month:02d}"

    projects_root = resolve_type_root(base_path, "youtube")
    month_dir = projects_root / year / month
    prefix = get_prefix("youtube")
    sequence = get_next_number(month_dir, prefix)
    code = f"{prefix}_{sequence:03d}"
    folder_name = f"{code}_{normalized_name}"
    project_root = month_dir / folder_name

    # Garante que um novo projeto nao sobrescreva estrutura existente.
    while project_root.exists():
        sequence += 1
        code = f"{prefix}_{sequence:03d}"
        folder_name = f"{code}_{normalized_name}"
        project_root = month_dir / folder_name

    emit_progress(30, "Reservando identificador do projeto")

    footage_dir = project_root / "FOOTAGE"
    audio_dir = project_root / "AUDIO"
    project_dir = project_root / "PROJECT"
    thumb_dir = project_root / "THUMB"
    main_video_dir = footage_dir / "MAIN_VIDEO"
    inserts_dir = footage_dir / "INSERTS"
    images_dir = footage_dir / "IMAGES"
    audio_assets_dir = audio_dir / MEDIA_AUDIO_FOLDER

    footage_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(35, "Criando pasta FOOTAGE")
    audio_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(40, "Criando pasta AUDIO")
    project_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(45, "Criando pasta PROJECT")
    thumb_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(50, "Criando pasta THUMB")
    main_video_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(52, "Criando pasta MAIN_VIDEO")
    inserts_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(53, "Criando pasta INSERTS")
    images_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(54, "Criando pasta IMAGES")
    audio_assets_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(55, "Criando pasta de audio")

    project_file = project_dir / f"{code}.prproj"
    return project_file, footage_dir, thumb_dir


def create_reel_project(base_path: Path, normalized_name: str) -> tuple[Path, Path, Path]:
    # Cria a estrutura de projeto Reels sem sobrescrever diretorios existentes.
    _ = normalized_name
    emit_progress(24, "Montando hierarquia de pastas Reels")

    now = datetime.now()
    year = f"{now.year}"
    month = f"{now.month:02d}"

    projects_root = resolve_type_root(base_path, "reels")
    month_dir = projects_root / year / month
    prefix = get_prefix("reels")
    sequence = get_next_number(month_dir, prefix)
    code = f"{prefix}_{sequence:03d}"
    project_root = month_dir / code

    # Garante que um novo projeto nao sobrescreva estrutura existente.
    while project_root.exists():
        sequence += 1
        code = f"{prefix}_{sequence:03d}"
        project_root = month_dir / code

    emit_progress(30, "Reservando identificador do projeto")

    footage_dir = project_root / "FOOTAGE"
    audio_dir = project_root / "AUDIO"
    project_dir = project_root / "PROJECT"
    thumb_dir = project_root / "THUMB"
    main_video_dir = footage_dir / "MAIN_VIDEO"
    inserts_dir = footage_dir / "INSERTS"
    images_dir = footage_dir / "IMAGES"
    audio_assets_dir = audio_dir / MEDIA_AUDIO_FOLDER

    footage_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(38, "Criando pasta FOOTAGE")
    audio_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(42, "Criando pasta AUDIO")
    project_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(46, "Criando pasta PROJECT")
    thumb_dir.mkdir(parents=True, exist_ok=False)
    emit_progress(54, "Criando pasta THUMB")
    main_video_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(55, "Criando pasta MAIN_VIDEO")
    inserts_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(56, "Criando pasta INSERTS")
    images_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(57, "Criando pasta IMAGES")
    audio_assets_dir.mkdir(parents=True, exist_ok=True)
    emit_progress(58, "Criando pasta de audio")

    project_file = project_dir / f"{code}.prproj"
    return project_file, footage_dir, thumb_dir


def try_open_project_file(project_file: Path) -> None:
    # Tentativa best effort para abrir o arquivo sem interromper o fluxo em caso de erro.
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(project_file))
            return

        # Detecta WSL para abrir com o Windows host.
        if "microsoft" in platform.release().lower():
            win_path = subprocess.check_output(
                ["wslpath", "-w", str(project_file)],
                text=True,
            ).strip()
            subprocess.Popen(["cmd.exe", "/C", "start", "", win_path])
            return

        # Linux comum.
        subprocess.Popen(["xdg-open", str(project_file)])
    except Exception as exc:
        print(f"Aviso: nao foi possivel abrir automaticamente: {exc}", file=sys.stderr)


def main() -> int:
    # Le argumentos e prepara caminhos base do projeto.
    args = parse_args()
    emit_progress(4, "Validando parametros do projeto")

    base_path = Path(args.base_path).expanduser().resolve()
    project_type = args.type
    normalized_name = normalize_name(args.name)
    seed_youtube_template = (
        Path(args.seed_youtube_template).expanduser().resolve() if args.seed_youtube_template else None
    )
    seed_reels_template = (
        Path(args.seed_reels_template).expanduser().resolve() if args.seed_reels_template else None
    )
    model_root = Path(args.model_root).expanduser().resolve() if args.model_root else None

    # Valida que a base existe e aponta para um diretorio utilizavel.
    if not base_path.exists() or not base_path.is_dir():
        print(f"Erro: base-path invalido: {base_path}", file=sys.stderr)
        return 1
    emit_progress(12, "Base CONTENT_FACTORY validada")

    # Define os diretorios de templates usados para copiar arquivos iniciais.
    templates_premiere = base_path / "TEMPLATES" / "PREMIERE"
    templates_thumb = (
        base_path / "TEMPLATES" / "THUMBNAILS" / ("YOUTUBE" if project_type == "youtube" else "REELS")
    )
    emit_progress(18, "Localizando templates iniciais")

    try:
        # Cria a estrutura conforme o tipo do projeto.
        if project_type == "youtube":
            project_file, footage_dir, thumb_dir = create_youtube_project(base_path, normalized_name)
        else:
            project_file, footage_dir, thumb_dir = create_reel_project(base_path, normalized_name)
        emit_progress(56, "Estrutura de pastas do projeto criada")

        code = project_file.stem
        if project_file.exists():
            raise FileExistsError(f"Arquivo de projeto ja existe: {project_file}")

        # Copia template Premiere valido; nao cria .prproj vazio.
        copy_premiere_template(
            templates_premiere,
            project_file,
            project_type,
            seed_youtube_template,
            seed_reels_template,
            model_root,
        )
        emit_progress(72, "Template de Premiere aplicado")

        project_root = project_file.parent.parent
        copy_model_assets(model_root, project_type, project_root)

        thumb_name = normalized_name if normalized_name else code
        thumb_suffix = get_first_template_suffix(templates_thumb)
        thumb_destination = thumb_dir / f"{thumb_name}{thumb_suffix}"

        if thumb_destination.exists():
            raise FileExistsError(f"Arquivo de thumbnail ja existe: {thumb_destination}")

        # Copia template de thumbnail; se nao houver, cria placeholder vazio.
        emit_progress(84, "Preparando thumbnail inicial")
        copy_template(templates_thumb, thumb_destination)
        emit_progress(90, "Template de thumbnail aplicado")
        move_selected_files_to_project(project_root, args)

        print(f"PROJECT: {project_file}")
        print(f"FOOTAGE: {footage_dir}")
        print(f"THUMB: {thumb_dir}")
        emit_progress(95, "Finalizando criacao do projeto")

        # Abre o arquivo automaticamente apenas quando solicitado.
        if args.open:
            try_open_project_file(project_file)
            emit_progress(98, "Abrindo projeto no Premiere")

        emit_progress(100, "Projeto concluido")
        return 0
    except Exception as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


def get_first_template_suffix(template_dir: Path) -> str:
    # Mantem a extensao do primeiro template; se nao houver, usa placeholder sem extensao.
    if not template_dir.exists() or not template_dir.is_dir():
        return ""

    for file_path in sorted(template_dir.iterdir(), key=lambda p: p.name):
        if file_path.is_file():
            return file_path.suffix
    return ""


if __name__ == "__main__":
    raise SystemExit(main())
