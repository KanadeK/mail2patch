from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

from mail2patch import __version__


def _configured_directory(project_root: Path, variable: str, default_name: str) -> Path:
    configured = os.environ.get(variable, default_name)
    output = (project_root / configured).resolve()
    if output.parent != project_root or output.is_symlink():
        raise RuntimeError(f"{variable} must name a real directory directly under the project root")
    return output


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_output(project_root: Path) -> Path:
    output = _configured_directory(project_root, "MAIL2PATCH_RELEASE_DIR", "dist-release")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir()
    return output


def _copy_distributions(project_root: Path, output: Path) -> tuple[Path, Path]:
    dist = _configured_directory(project_root, "MAIL2PATCH_DIST_DIR", "dist")
    wheel_matches = tuple(dist.glob(f"mail2patch-{__version__}-py3-none-any.whl"))
    sdist_matches = tuple(dist.glob(f"mail2patch-{__version__}.tar.gz"))
    if len(wheel_matches) != 1 or len(sdist_matches) != 1:
        raise RuntimeError("run python -m build first; expected exactly one v0.1.0 wheel and sdist")
    wheel = output / wheel_matches[0].name
    sdist = output / sdist_matches[0].name
    shutil.copy2(wheel_matches[0], wheel)
    shutil.copy2(sdist_matches[0], sdist)
    return wheel, sdist


def _synthetic_mail_archive(project_root: Path, output: Path) -> Path:
    archive = output / f"mail2patch-{__version__}-synthetic-mail.zip"
    prefix = f"mail2patch-{__version__}-synthetic-mail"
    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as bundle:
        bundle.write(project_root / "LICENSE", f"{prefix}/LICENSE")
        bundle.write(project_root / "examples" / "README.md", f"{prefix}/README.md")
        for path in sorted((project_root / "examples" / "mail").iterdir()):
            if path.is_file():
                bundle.write(path, f"{prefix}/mail/{path.name}")
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise RuntimeError("synthetic mail ZIP failed integrity verification")
    return archive


def _docker_archive(project_root: Path, output: Path, wheel: Path) -> Path:
    archive = output / f"mail2patch-{__version__}-docker-demo.tar.gz"
    prefix = f"mail2patch-{__version__}-docker-demo"
    with tarfile.open(archive, "w:gz", format=tarfile.PAX_FORMAT) as bundle:
        for relative in (
            Path("docker") / "Dockerfile",
            Path("docker") / "compose.yml",
            Path("docker") / "README.md",
        ):
            bundle.add(project_root / relative, arcname=f"{prefix}/{relative.as_posix()}")
        bundle.add(wheel, arcname=f"{prefix}/dist/{wheel.name}")
        for mail in sorted((project_root / "examples" / "mail").glob("*.eml")):
            bundle.add(
                mail,
                arcname=f"{prefix}/examples/mail/{mail.name}",
            )
    with tarfile.open(archive, "r:gz") as bundle:
        names = bundle.getnames()
        if not any(name.endswith("/docker/Dockerfile") for name in names):
            raise RuntimeError("Docker demo archive is missing its Dockerfile")
    return archive


def _installed_wheel_smoke(project_root: Path, wheel: Path, sdist: Path) -> None:
    temp_parent = project_root / ".package-tmp"
    temp_parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="verify-", dir=temp_parent) as temporary:
        root = Path(temporary)
        installed = root / "installed"
        install = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-deps",
                "--target",
                str(installed),
                str(wheel),
            ],
            capture_output=True,
            check=False,
            text=True,
        )
        if install.returncode != 0:
            raise RuntimeError(f"wheel install failed: {install.stderr}")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(installed)
        imported = subprocess.run(
            [
                sys.executable,
                "-c",
                "import mail2patch; print(mail2patch.__file__)",
            ],
            capture_output=True,
            check=False,
            text=True,
            cwd=root,
            env=environment,
        )
        if imported.returncode != 0 or not Path(imported.stdout.strip()).resolve().is_relative_to(
            installed
        ):
            raise RuntimeError(f"wheel import did not use clean target: {imported.stderr}")
        smoke = subprocess.run(
            [sys.executable, "-m", "mail2patch", "version"],
            capture_output=True,
            check=False,
            text=True,
            cwd=root,
            env=environment,
        )
        if smoke.returncode != 0 or smoke.stdout.strip() != __version__:
            raise RuntimeError(f"installed wheel smoke failed: {smoke.stdout} {smoke.stderr}")

        extracted = root / "sdist"
        extracted.mkdir()
        with tarfile.open(sdist, "r:gz") as bundle:
            for member in bundle.getmembers():
                member_path = Path(member.name)
                if member_path.is_absolute() or ".." in member_path.parts:
                    raise RuntimeError("sdist contains an unsafe path")
            bundle.extractall(extracted, filter="data")
        if not tuple(extracted.glob("mail2patch-*/pyproject.toml")):
            raise RuntimeError("sdist extraction did not contain pyproject.toml")


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    output = _safe_output(project_root)
    wheel, sdist = _copy_distributions(project_root, output)
    synthetic = _synthetic_mail_archive(project_root, output)
    docker = _docker_archive(project_root, output, wheel)
    _installed_wheel_smoke(project_root, wheel, sdist)

    assets = (wheel, sdist, docker, synthetic)
    checksum = output / "SHA256SUMS.txt"
    checksum.write_text(
        "".join(f"{_sha256(path)}  {path.name}\n" for path in sorted(assets)),
        encoding="utf-8",
    )
    print(f"Packaged {len(assets)} verified assets in {output}")


if __name__ == "__main__":
    main()
