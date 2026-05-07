from __future__ import annotations

import argparse
import sys
from pathlib import Path


def emit_progress(percent: int, message: str) -> None:
	print(f"PROGRESS:{max(0, min(100, percent))}:{message}", flush=True)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description="Cria a estrutura CONTENT_FACTORY."
	)
	return parser.parse_args()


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

	emit_progress(100, "Estrutura concluida")
	print("Estrutura criada com sucesso")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
