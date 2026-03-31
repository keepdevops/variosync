#!/usr/bin/env python3
"""
Interactive Docker Buildx + Push script for keepdevops/variosync

Enhanced version selection:
- Prominent prompt to enter custom version or name
- Smart auto-detection (git / env / timestamp) as default suggestion
- Accepts semantic versions, dates, codenames, etc.
"""

import subprocess
import os
import datetime
import sys
import getpass
from typing import Optional


def run_cmd(cmd: list, capture: bool = False, check: bool = True, input_text: str = None) -> Optional[str]:
    """Helper for running shell commands with better feedback"""
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture,
            text=True,
            check=check,
            input=input_text,
        )
        return result.stdout.strip() if capture else None
    except subprocess.CalledProcessError as e:
        print(f"Command failed: {' '.join(cmd)}")
        print(f"Exit code: {e.returncode}")
        if e.stderr:
            print(f"Error:\n{e.stderr.strip()}")
        raise


def get_git_version() -> str:
    try:
        desc = run_cmd(
            ['git', 'describe', '--tags', '--always', '--dirty', '--abbrev=7'],
            capture=True
        )
        if desc:
            return desc
    except:
        pass
    return ""


def suggest_version() -> str:
    """Try different sources → return best guess or empty"""
    if os.environ.get('IMAGE_VERSION'):
        return os.environ['IMAGE_VERSION']

    git_ver = get_git_version()
    if git_ver:
        return git_ver

    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def get_version_from_user() -> str:
    """Interactive version input — main entry point for version choice"""
    auto_suggestion = suggest_version()

    print("\n" + "═" * 60)
    print("              VERSION SELECTION")
    print("═" * 60)

    if auto_suggestion:
        print(f"Auto-detected / suggested version : {auto_suggestion}")
        print("  (from git tag/commit or timestamp)")
    else:
        print("No git tags or commit info found → timestamp fallback available")

    print("\nWhat version / tag / name do you want to use?")
    print("  • Press Enter              → use the suggested version above")
    print("  • Type a custom version    → e.g. v1.3.2, beta-25, 2026-01-rel")
    print("  • Type 'ts' or 'time'      → force timestamp version")
    print("  • Type 'skip' or 'abort'   → quit now")

    while True:
        choice = input("\nVersion → ").strip()

        if not choice:
            if auto_suggestion:
                return auto_suggestion
            else:
                print("No suggestion available → using timestamp")
                return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

        if choice.lower() in ('ts', 'time', 'timestamp'):
            ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            print(f"→ Using timestamp version: {ts}")
            return ts

        if choice.lower() in ('skip', 'abort', 'q', 'quit', 'exit'):
            print("Aborted.")
            sys.exit(0)

        # Accept almost anything as version (sensible length check)
        if 1 <= len(choice) <= 64 and choice.strip():
            print(f"→ Using your custom version: {choice}")
            return choice

        print("Invalid input — try again (or press Enter to use suggestion)")


def ensure_builder(builder_name: str = "multi-platform-builder") -> None:
    builders_output = run_cmd(['docker', 'buildx', 'ls', '--format', '{{.Name}}'], capture=True) or ""
    builders = builders_output.splitlines()

    if builder_name in builders:
        print(f"→ Using existing builder: {builder_name}")
        run_cmd(['docker', 'buildx', 'use', builder_name])
    else:
        print(f"→ Creating new builder: {builder_name}")
        run_cmd([
            'docker', 'buildx', 'create',
            '--name', builder_name,
            '--driver', 'docker-container',
            '--use'
        ])

    print("→ Bootstrapping builder...")
    run_cmd(['docker', 'buildx', 'inspect', '--bootstrap', builder_name])


def interactive_docker_login() -> bool:
    try:
        run_cmd(['docker', 'whoami'], check=True)  # quick auth check
        print("→ Already authenticated with Docker Hub")
        return True
    except:
        pass

    print("\nDocker login required to push images.")
    username = input("Username [keepdevops]: ").strip() or "keepdevops"
    password = getpass.getpass("Password / Access Token: ").strip()

    if not password:
        print("No credentials → push disabled")
        return False

    try:
        run_cmd(
            ['docker', 'login', '-u', username, '--password-stdin'],
            input_text=password + '\n'
        )
        print("→ Login successful")
        return True
    except:
        print("Login failed → push disabled")
        return False


def main():
    image_base = "keepdevops/variosync"
    default_platforms = "linux/amd64,linux/arm64"

    print("\n╔════════════════════════════════════════════════════════════╗")
    print("║        Interactive Docker Build + Push (variosync)         ║")
    print("╚════════════════════════════════════════════════════════════╝")

    # ── VERSION (main interactive part) ─────────────────────────────
    version = get_version_from_user()

    full_image   = f"{image_base}:{version}"
    latest_image = f"{image_base}:latest"

    print(f"\nImages that will be created:")
    print(f"  • {full_image}")
    print(f"  • {latest_image}")

    # ── Platforms ───────────────────────────────────────────────────
    print(f"\nDefault platforms: {default_platforms}")
    platforms_input = input("Platforms (comma-separated or Enter for default): ").strip()
    platforms = platforms_input if platforms_input else default_platforms

    # ── Build mode ──────────────────────────────────────────────────
    print("\nBuild options:")
    print("  1 = Build & push to Docker Hub")
    print("  2 = Build locally only (test / inspect image)")
    print("  3 = Dry run (show command only)")
    mode = input("Choose [1]: ").strip() or "1"

    push = (mode == "1")
    actually_build = (mode in ("1", "2"))
    dry_run = (mode == "3")

    # ── Summary ─────────────────────────────────────────────────────
    print("\n" + "─" * 70)
    print("Build Summary:")
    print(f"  Target images : {full_image} + {latest_image}")
    print(f"  Platforms     : {platforms}")
    print(f"  Action        : {'Push to registry' if push else 'Local build only' if actually_build else 'Dry run'}")
    print("─" * 70)

    if input("\nProceed? [Y/n]: ").strip().lower() not in ('', 'y', 'yes'):
        print("Aborted.")
        return

    # ── Execute ─────────────────────────────────────────────────────
    if push:
        interactive_docker_login()

    try:
        ensure_builder()

        build_cmd = [
            'docker', 'buildx', 'build',
            '--platform', platforms,
            '-t', full_image,
            '-t', latest_image,
        ]

        if dry_run:
            build_cmd.append('--dry-run')
            print("\nDRY RUN MODE — would execute:")
            print("  " + " ".join(build_cmd + ['.']))
            return

        if push:
            build_cmd.append('--push')
            print(f"\nBuilding & pushing → {full_image}")
        else:
            build_cmd.extend(['--load', '--progress=plain'])
            print(f"\nBuilding locally → {full_image}")

        build_cmd.append('.')

        run_cmd(build_cmd)

        print("\n" + "═" * 70)
        if push:
            print(" SUCCESS — Multi-platform image pushed")
            print(f"   • {full_image}")
            print(f"   • {latest_image}  (convenience :latest tag)")
            print("\nFor Render.com:")
            print(f"   Image → {full_image}")
            print(f"   or    → {image_base}:latest")
        else:
            print(" SUCCESS — Local multi-arch build completed")
            print(f"Test it:")
            print(f"  docker run -it --rm --platform linux/amd64 {full_image}")
            print(f"  docker run -it --rm --platform linux/arm64 {full_image}")
        print("═" * 70)

    except KeyboardInterrupt:
        print("\nAborted by user.")
    except Exception as e:
        print(f"\nBuild failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
