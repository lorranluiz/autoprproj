from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
from pathlib import Path

TEMPLATE_YOUTUBE_NAME = "00_TEMPLATE_YOUTUBE.prproj"
TEMPLATE_REELS_NAME = "00_TEMPLATE_REELS.prproj"
MODEL_DIR_NAME = "project_models"
BACKUP_DIR_NAME = "Backup"
COPY_FOLDERS = ("FOOTAGE", "AUDIO", "THUMB")

# A estrutura de premiere espelha a de projetos: premiere/TYPE/{PROJECT,AUDIO,FOOTAGE,THUMB}
PREMIERE_TYPE_SUBFOLDERS = ("PROJECT", "FOOTAGE", "AUDIO", "THUMB")


def emit_progress(percent: int, message: str) -> None:
    print(f"PROGRESS:{max(0, min(100, percent))}:{message}", flush=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Define um projeto existente como modelo padrão de YouTube ou Reels."
    )
    parser.add_argument("--project-folder", required=True, help="Pasta raiz do projeto a ser usado como modelo.")
    parser.add_argument("--type", required=True, choices=["youtube", "reels"], help="Tipo do modelo.")
    parser.add_argument("--templates-root", required=True, help="Pasta templates do Autoprproj.")
    return parser.parse_args()


def template_name_for(project_type: str) -> str:
    return TEMPLATE_YOUTUBE_NAME if project_type == "youtube" else TEMPLATE_REELS_NAME


def find_source_project_file(project_folder: Path) -> Path:
    project_dir = project_folder / "PROJECT"
    if project_dir.exists() and project_dir.is_dir():
        prproj_files = sorted(project_dir.glob("*.prproj"))
        if prproj_files:
            return prproj_files[0]

    prproj_files = sorted(project_folder.rglob("*.prproj"))
    if prproj_files:
        return prproj_files[0]

    raise FileNotFoundError("Nenhum arquivo .prproj encontrado no projeto selecionado.")


def _remove_readonly(func, path, excinfo) -> None:
    """Handler para shutil.rmtree: remove atributo read-only e repete a operacao."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except Exception:
        pass


def reset_directory(directory: Path) -> None:
    if directory.exists():
        shutil.rmtree(directory, onerror=_remove_readonly)
    directory.mkdir(parents=True, exist_ok=True)


def copy_tree_if_exists(source: Path, destination: Path) -> None:
    if source.exists() and source.is_dir():
        shutil.copytree(source, destination, dirs_exist_ok=True)


def copy_file_if_exists(source: Path, destination: Path) -> None:
    if source.exists() and source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def backup_existing_model(model_root: Path, premiere_target: Path, backup_root: Path, template_name: str) -> None:
    reset_directory(backup_root)

    project_backup_file = backup_root / "PROJECT" / template_name
    copy_file_if_exists(premiere_target, project_backup_file)

    for folder_name in COPY_FOLDERS:
        copy_tree_if_exists(model_root / folder_name, backup_root / folder_name)


def save_model(project_folder: Path, model_type: str, templates_root: Path) -> tuple[Path, Path]:
    type_name = model_type.upper()
    template_name = template_name_for(model_type)

    premiere_dir = templates_root / "premiere"
    # Estrutura unificada: premiere/TYPE/{PROJECT,FOOTAGE,AUDIO,THUMB}
    model_root = premiere_dir / type_name
    backup_root = templates_root / MODEL_DIR_NAME / BACKUP_DIR_NAME / type_name
    # O .prproj fica em premiere/TYPE/PROJECT/
    premiere_target = model_root / "PROJECT" / template_name

    premiere_dir.mkdir(parents=True, exist_ok=True)
    for subfolder in PREMIERE_TYPE_SUBFOLDERS:
        (model_root / subfolder).mkdir(parents=True, exist_ok=True)
    backup_root.parent.mkdir(parents=True, exist_ok=True)

    emit_progress(12, "Validando projeto selecionado")
    source_project_file = find_source_project_file(project_folder)

    emit_progress(24, "Preparando backup do modelo anterior")
    backup_existing_model(model_root, premiere_target, backup_root, template_name)

    emit_progress(42, "Limpando estrutura do modelo atual")
    reset_directory(model_root)
    # Recria subpastas apos reset
    for subfolder in PREMIERE_TYPE_SUBFOLDERS:
        (model_root / subfolder).mkdir(parents=True, exist_ok=True)

    emit_progress(56, "Copiando arquivo de projeto modelo")
    # premiere_target ja e premiere/TYPE/PROJECT/template_name
    shutil.copy2(source_project_file, premiere_target)

    emit_progress(72, "Copiando arquivos de footage")
    copy_tree_if_exists(project_folder / "FOOTAGE", model_root / "FOOTAGE")

    emit_progress(84, "Copiando arquivos de audio")
    copy_tree_if_exists(project_folder / "AUDIO", model_root / "AUDIO")

    emit_progress(92, "Copiando arquivos de thumb")
    copy_tree_if_exists(project_folder / "THUMB", model_root / "THUMB")

    emit_progress(100, "Modelo atualizado com sucesso")
    return premiere_target, model_root


def main() -> int:
    args = parse_args()
    project_folder = Path(args.project_folder).expanduser().resolve()
    templates_root = Path(args.templates_root).expanduser().resolve()

    if not project_folder.exists() or not project_folder.is_dir():
        print(f"Erro: projeto invalido: {project_folder}", file=sys.stderr)
        return 1

    if not templates_root.exists() or not templates_root.is_dir():
        print(f"Erro: pasta templates invalida: {templates_root}", file=sys.stderr)
        return 1

    try:
        premiere_target, model_root = save_model(project_folder, args.type, templates_root)
        print(f"MODEL_PROJECT: {premiere_target}")
        print(f"MODEL_ASSETS: {model_root}")
        return 0
    except Exception as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
