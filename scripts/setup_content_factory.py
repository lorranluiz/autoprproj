from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME = "00_TEMPLATE_YOUTUBE.prproj"
DEFAULT_SEED_TEMPLATE_REELS_NAME = "00_TEMPLATE_REELS.prproj"


def emit_progress(percent: int, message: str) -> None:
	print(f"PROGRESS:{max(0, min(100, percent))}:{message}", flush=True)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description="Cria a estrutura CONTENT_FACTORY e opcionalmente semeia template Premiere."
	)
	parser.add_argument(
		"--seed-youtube-template",
		default=None,
		help="Caminho absoluto/relativo para o template .prproj do YouTube.",
	)
	parser.add_argument(
		"--seed-reels-template",
		default=None,
		help="Caminho absoluto/relativo para o template .prproj do Reels.",
	)
	return parser.parse_args()


def resolve_seed_template_path(explicit_path: str | None, default_name: str) -> Path | None:
	if explicit_path:
		candidate = Path(explicit_path).expanduser().resolve()
		if candidate.exists() and candidate.is_file():
			return candidate

	# Fallback no modo script: autoprproj/templates/premiere/<nome_padrao>
	local_candidate = (
		Path(__file__).resolve().parent.parent / "templates" / "premiere" / default_name
	)
	if local_candidate.exists() and local_candidate.is_file():
		return local_candidate

	return None


def main() -> int:
	args = parse_args()
	emit_progress(2, "Inicializando criacao da estrutura")

	base_dir = Path.cwd() / "CONTENT_FACTORY"

	# Diretórios principais
	content_factory = base_dir
	global_dir = base_dir / "GLOBAL"
	global_assets = global_dir / "ASSETS"
	global_fonts = global_dir / "FONTS"
	global_thumb_assets = global_dir / "THUMB_ASSETS"
	global_mogrt = global_dir / "MOGRT"
	global_sfx = global_dir / "SFX"
	global_music = global_dir / "MUSIC"

	templates_dir = base_dir / "TEMPLATES"
	templates_premiere = templates_dir / "PREMIERE"
	templates_thumbnails = templates_dir / "THUMBNAILS"
	templates_thumbnails_youtube = templates_thumbnails / "YOUTUBE"
	templates_thumbnails_reels = templates_thumbnails / "REELS"

	projects_dir = base_dir / "PROJECTS"
	projects_youtube = projects_dir / "YOUTUBE"
	projects_reels = projects_dir / "REELS"

	exports_dir = base_dir / "EXPORTS"
	exports_youtube = exports_dir / "YOUTUBE"
	exports_youtube_videos = exports_youtube / "VIDEOS"
	exports_youtube_thumbnails = exports_youtube / "THUMBNAILS"
	exports_reels = exports_dir / "REELS"
	exports_reels_videos = exports_reels / "VIDEOS"
	exports_reels_thumb = exports_reels / "THUMB"

	# Cria cada diretório explicitamente e avança o progresso de forma realista.
	directories = [
		content_factory,
		global_dir,
		global_assets,
		global_fonts,
		global_thumb_assets,
		global_mogrt,
		global_sfx,
		global_music,
		templates_dir,
		templates_premiere,
		templates_thumbnails,
		templates_thumbnails_youtube,
		templates_thumbnails_reels,
		projects_dir,
		projects_youtube,
		projects_reels,
		exports_dir,
		exports_youtube,
		exports_youtube_videos,
		exports_youtube_thumbnails,
		exports_reels,
		exports_reels_videos,
		exports_reels_thumb,
	]

	total_dirs = len(directories)
	for index, directory in enumerate(directories, start=1):
		directory.mkdir(parents=True, exist_ok=True)
		percent = 5 + int((index / total_dirs) * 70)
		emit_progress(percent, f"Criando pastas da fabrica ({index}/{total_dirs})")

	seed_youtube_template = resolve_seed_template_path(
		args.seed_youtube_template,
		DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME,
	)
	seed_reels_template = resolve_seed_template_path(
		args.seed_reels_template,
		DEFAULT_SEED_TEMPLATE_REELS_NAME,
	)

	youtube_destination = templates_premiere / DEFAULT_SEED_TEMPLATE_YOUTUBE_NAME
	reels_destination = templates_premiere / DEFAULT_SEED_TEMPLATE_REELS_NAME
	emit_progress(78, "Aplicando templates de Premiere")

	if seed_youtube_template is not None:
		shutil.copy2(seed_youtube_template, youtube_destination)
		emit_progress(86, "Template YouTube atualizado")
		print(f"Template Premiere YouTube semeado em: {youtube_destination}")
	elif not youtube_destination.exists():
		print(
			"Aviso: template Premiere YouTube nao encontrado para semear. "
			f"Esperado: {youtube_destination}",
			file=sys.stderr,
		)

	if seed_reels_template is not None:
		shutil.copy2(seed_reels_template, reels_destination)
		emit_progress(94, "Template Reels atualizado")
		print(f"Template Premiere Reels semeado em: {reels_destination}")
	elif not reels_destination.exists():
		print(
			"Aviso: template Premiere Reels nao encontrado para semear. "
			f"Esperado: {reels_destination}",
			file=sys.stderr,
		)

	emit_progress(100, "Estrutura concluida")
	print("Estrutura criada com sucesso")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
