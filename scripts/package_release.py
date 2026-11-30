"""Create reproducible AudioVerse demo, docs, Flutter Web, and Android APK packages.

Excludes local secrets, virtual environments, runtime SQLite DBs, and build caches.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
SUFFIX = date.today().isoformat()
EXCLUDED = {
    ".venv",
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".dart_tool",
    ".gradle",
    ".kotlin",
    "ephemeral",
    "Pods",
    "local_data",
    "build",
    "dist",
    "coverage",
    ".idea",
    ".vscode",
}


def eligible(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    return (
        path.is_file()
        and not any(p in EXCLUDED or p.endswith(".egg-info") for p in rel.parts)
        and not rel.name.startswith(".env")
        and not rel.name.startswith(".flutter-plugins")
        and rel.name
        not in {
            "SHA256SUMS.txt",
            "local.properties",
            "Generated.xcconfig",
            "flutter_export_environment.sh",
        }
        and not rel.name.endswith((".db", ".iml", ".lock-shm", ".lock-wal", ".zip"))
    )


def checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_zip(dest: Path, docs_only: bool = False) -> tuple[int, int]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    all_files = sorted(
        (x for x in ROOT.rglob("*") if eligible(x)), key=lambda p: p.as_posix()
    )

    def included(p: Path) -> bool:
        if not docs_only:
            return True
        r = p.relative_to(ROOT)
        return r.parts[0] == "docs" or r.as_posix() in {
            "README.md",
            "AGENTS.md",
            "CONTENT_LICENSE.md",
            "LICENSE",
            "CHANGELOG.md",
            "CONTRIBUTING.md",
            "scripts/agent_bootstrap_prompt.txt",
        }

    files = [p for p in all_files if included(p)]
    manifest = "".join(
        f"{checksum(p.read_bytes())}  {p.relative_to(ROOT).as_posix()}\n"
        for p in files
    )
    prefix = "audioverse-demo" if not docs_only else "AudioVerse_Documentation"
    with zipfile.ZipFile(
        dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8
    ) as z:
        for file in files:
            z.write(file, arcname=f"{prefix}/{file.relative_to(ROOT).as_posix()}")
        z.writestr(f"{prefix}/SHA256SUMS.txt", manifest)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(files) + 1
    return len(files), dest.stat().st_size


def package_directory_zip(src_dir: Path, dest: Path, prefix: str) -> tuple[int, int]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    files = sorted((p for p in src_dir.rglob("*") if p.is_file()), key=lambda p: p.as_posix())
    with zipfile.ZipFile(
        dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8
    ) as z:
        for file in files:
            z.write(file, arcname=f"{prefix}/{file.relative_to(src_dir).as_posix()}")
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(files)
    return len(files), dest.stat().st_size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=OUT)
    parser.add_argument("--suffix", default=SUFFIX)
    parser.add_argument("--include-apk", action="store_true")
    parser.add_argument("--include-flutter-web", action="store_true")
    args = parser.parse_args()

    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[Path] = []

    for dest, docs in [
        (out_dir / f"AudioVerse_Demo_{args.suffix}.zip", False),
        (out_dir / f"AudioVerse_Documentation_{args.suffix}.zip", True),
    ]:
        count, size = create_zip(dest, docs)
        print(f"{dest.name}: files={count}, bytes={size}")
        artifacts.append(dest)

    if args.include_apk:
        apk_src = ROOT / "mobile" / "build" / "app" / "outputs" / "flutter-apk" / "app-debug.apk"
        if not apk_src.is_file():
            raise FileNotFoundError(
                f"Debug APK not found at {apk_src}; run `flutter build apk --debug` first"
            )
        apk_dest = out_dir / f"AudioVerse_Android_Debug_{args.suffix}.apk"
        shutil.copy2(apk_src, apk_dest)
        print(f"{apk_dest.name}: bytes={apk_dest.stat().st_size}")
        artifacts.append(apk_dest)

    if args.include_flutter_web:
        web_src = ROOT / "mobile" / "build" / "web"
        if not (web_src / "index.html").is_file():
            raise FileNotFoundError(
                f"Flutter Web build not found at {web_src}; run `flutter build web` first"
            )
        web_dest = out_dir / f"AudioVerse_FlutterWeb_{args.suffix}.zip"
        count, size = package_directory_zip(web_src, web_dest, "audioverse-flutter-web")
        print(f"{web_dest.name}: files={count}, bytes={size}")
        artifacts.append(web_dest)

    sum_lines = [f"{checksum(p.read_bytes())}  {p.name}" for p in artifacts]
    sums_path = out_dir / f"SHA256SUMS_{args.suffix}.txt"
    sums_path.write_text("\n".join(sum_lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {sums_path.name} ({len(sum_lines)} packaged artifacts)")


if __name__ == "__main__":
    main()
