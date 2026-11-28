"""Installer configuration invariants (plan M11, Q20; ADR 0007, 0008, 0009).

The installer itself is built and smoke-tested on the Windows runner
(``.github/workflows/release.yml``); these tests pin the settings that must
not drift.
"""

import re
from pathlib import Path
from typing import Any

import yaml

PACKAGING = Path(__file__).resolve().parents[2] / "packaging"
ISS = (PACKAGING / "bomgen.iss").read_text(encoding="utf-8")
SPEC = (PACKAGING / "bomgen.spec").read_text(encoding="utf-8")


def setup_value(key: str) -> str:
    match = re.search(rf"^{key}=(.*)$", ISS, flags=re.MULTILINE)
    assert match, f"[Setup] has no {key}"
    return match.group(1).strip()


def test_installer_is_per_user_without_admin_rights() -> None:
    assert setup_value("PrivilegesRequired") == "lowest"
    assert "PrivilegesRequiredOverridesAllowed" not in ISS
    assert setup_value("DefaultDirName").startswith("{autopf}")


def test_installer_targets_64_bit_windows_10_21h2_and_later() -> None:
    assert setup_value("ArchitecturesAllowed") == "x64compatible"
    assert setup_value("ArchitecturesInstallIn64BitMode") == "x64compatible"
    assert setup_value("MinVersion") == "10.0.19044"


def test_installer_registers_bomlib_association_for_current_user() -> None:
    assert setup_value("ChangesAssociations") == "yes"
    association = [line for line in ISS.splitlines() if "Software\\Classes" in line]
    assert any(".bomlib" in line for line in association)
    assert all(line.startswith("Root: HKA;") for line in association)
    assert all("uninsdelete" in line for line in association)
    assert '"{app}\\{#AppExeName}"" ""%1"""' in ISS


def test_installer_registers_bomproj_association_for_current_user() -> None:
    lines = [line for line in ISS.splitlines() if "Software\\Classes" in line]
    project = [line for line in lines if ".bomproj" in line or "ProjectProgId" in line]
    assert any('Subkey: "Software\\Classes\\.bomproj"' in line for line in project)
    assert any(r"Software\Classes\{#ProjectProgId}\shell\open\command" in line for line in project)
    assert all(line.startswith("Root: HKA;") for line in project)
    assert all("uninsdelete" in line for line in project)
    assert re.search(r"#define ProjectProgId \"bomgen\.project\"", ISS)


def test_each_association_opens_its_file_with_the_app() -> None:
    commands = [line for line in ISS.splitlines() if "shell\\open\\command" in line]
    assert len(commands) == 2
    assert all('"{app}\\{#AppExeName}"" ""%1"""' in line for line in commands)


def test_installer_output_name_carries_the_version() -> None:
    assert setup_value("OutputBaseFilename") == "bomgen-setup-{#AppVersion}"


def test_installer_keeps_user_libraries_on_uninstall() -> None:
    assert "[UninstallDelete]" not in ISS
    assert "{localappdata}\\bomgen" not in ISS


def test_spec_builds_windowed_app_and_console_cli_from_existing_entry_scripts() -> None:
    for script in ("entry_app.py", "entry_cli.py"):
        assert script in SPEC
        assert (PACKAGING / script).is_file()
    assert re.search(r"name=APP_EXE_NAME,.*?console=False", SPEC, flags=re.DOTALL)
    assert re.search(r'name="bomgen",.*?console=True', SPEC, flags=re.DOTALL)


def test_spec_bundles_the_ui_where_the_window_looks_for_it() -> None:
    # window.INDEX is <bomgen package>/app/ui/index.html; frozen, that is
    # <bundle>/bomgen/app/ui, which collect_data_files("bomgen.app") reproduces.
    from bomgen.app import window

    assert window.INDEX.relative_to(Path(window.__file__).parents[2]).as_posix() == (
        "bomgen/app/ui/index.html"
    )
    assert 'collect_data_files("bomgen.app"' in SPEC
    assert '"ui/' in SPEC


def test_spec_collects_pywebview_without_listing_it_in_the_self_test_manifest() -> None:
    # The manifest is imported by --self-test, which must not need pywebview's backends.
    assert 'collect_submodules("webview")' in SPEC
    assert re.search(r"hiddenimports\s*=\s*bomgen_modules\s*\+\s*webview_modules", SPEC)
    assert re.search(r"write_text\([^)]*bomgen_modules", SPEC)


def test_release_workflow_installs_the_app_extra() -> None:
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    assert 'pip install ".[app]"' in workflow


def test_release_workflow_builds_the_example_project_with_the_frozen_and_installed_cli() -> None:
    # Building loads and runs everything (models, YAML, library, engine, writer) from the
    # bundle, so a missing data file or module fails the job; validate stays as the cheap check.
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    assert (PACKAGING.parent / "examples" / "project.yaml").is_file()
    assert workflow.count("validate examples\\project.yaml") == 2
    assert workflow.count("build examples\\project.yaml --out") == 2
    # The first output line is the workbook; the checks file and "0 failed" prove the report.
    assert workflow.count("$built[0]") == 2
    assert workflow.count('".checks.json"') == 2
    assert workflow.count("0 failed") >= 2


def test_release_workflow_has_no_variable_followed_by_a_colon() -> None:
    # PowerShell reads "$name:" as a scope prefix and the step fails to parse; write ${name}:.
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    scoped = re.findall(r"\$(?!(?:env|global|script|local):)\w+:", workflow)
    assert scoped == []


def test_installer_ships_the_default_library_and_fails_without_it() -> None:
    line = next(item for item in ISS.splitlines() if "default.bomlib" in item and "Source:" in item)
    assert 'DestDir: "{app}\\library"' in line
    assert "skipifsourcedoesntexist" not in line  # a missing package must fail the build


def test_release_workflow_packs_the_default_library_the_project_names_before_compiling() -> None:
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    project = yaml.safe_load((PACKAGING.parent / "examples" / "project.yaml").read_text("utf-8"))
    library = project["library"]
    # the version and the notes come from data/library (plan N5), not from the workflow
    assert library["version"] == LIBRARY_VERSION
    assert f"--name {library['name']} --version $version" in workflow
    assert "--notes $notes" in workflow
    assert "--add data\\device-db --out out\\default.bomlib" in workflow
    assert workflow.index("library pack data\\library\\psa-devices.yaml") < workflow.index(
        "Compile the installer"
    )


def test_release_workflow_proves_the_first_start_install_and_that_a_reinstall_keeps_it() -> None:
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    assert 'Show-Window "First start"' in workflow
    library = yaml.safe_load((PACKAGING.parent / "examples" / "project.yaml").read_text("utf-8"))[
        "library"
    ]
    # The first start must show the version the pack step names, not a stale one.
    assert f"{library['name']}\\s+$([regex]::Escape($version)) \\(active\\)" in workflow
    assert 'Show-Window "Second start"' in workflow
    assert "The library store changed on the second start" in workflow


def test_release_job_attaches_to_a_release_that_already_exists_for_the_tag() -> None:
    # v0.1.0 was published by hand in the GitHub UI first, and `gh release create` then failed.
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    assert 'gh release view "$TAG"' in workflow
    assert 'gh release upload "$TAG"' in workflow
    assert "--clobber" in workflow
    # v0.1.1 was made in the UI with no title or notes: an empty release gets the usual ones.
    assert 'gh release view "$TAG" --json body --jq .body' in workflow
    assert 'gh release edit "$TAG" --title "BOM Generator $VERSION"' in workflow


WORKFLOW_FILE = PACKAGING.parent / ".github" / "workflows" / "release.yml"


def release_workflow() -> dict[Any, Any]:
    # PyYAML reads the bare key `on` as True.
    loaded: dict[Any, Any] = yaml.safe_load(WORKFLOW_FILE.read_text(encoding="utf-8"))
    return loaded


def test_release_workflow_runs_when_main_changes_the_version_or_the_changelog() -> None:
    push = release_workflow()[True]["push"]
    assert push["branches"] == ["main"]
    assert push["tags"] == ["v*"]  # a tag pushed by hand still releases
    # GitHub ignores paths for tag pushes, so the filter only limits the main pushes.
    assert set(push["paths"]) >= {"src/bomgen/__init__.py", "pyproject.toml", "CHANGELOG.md"}


def test_release_workflow_skips_main_when_the_version_tag_already_exists() -> None:
    plan = release_workflow()["jobs"]["plan"]
    script = "\n".join(step.get("run", "") for step in plan["steps"])
    assert 'git ls-remote --tags origin "refs/tags/$tag"' in script
    assert "build=false" in script
    installer = release_workflow()["jobs"]["installer"]
    assert "plan" in installer["needs"]
    assert installer["if"] == "needs.plan.outputs.build == 'true'"


def test_release_needs_a_changelog_section_and_matching_versions() -> None:
    # Ali: never release with a missing changelog.
    plan = release_workflow()["jobs"]["plan"]
    script = "\n".join(step.get("run", "") for step in plan["steps"])
    assert "CHANGELOG.md" in script
    assert "## \\[" in script
    assert "pyproject.toml" in script
    assert "does not match bomgen.__version__" in script


def test_release_from_main_tags_the_tested_commit_in_the_same_run() -> None:
    # A tag made with GITHUB_TOKEN starts no other workflow, so build, tag and release share
    # one run, and the release waits for the installer job that tested this commit.
    jobs = release_workflow()["jobs"]
    release = jobs["release"]
    assert set(release["needs"]) == {"plan", "installer"}
    assert release["if"] == "needs.plan.outputs.release == 'true'"
    assert release["permissions"] == {"contents": "write"}
    script = "\n".join(step.get("run", "") for step in release["steps"])
    assert '--target "$GITHUB_SHA"' in script
    assert "--verify-tag" not in script
    env = next(
        step["env"] for step in release["steps"] if "gh release create" in step.get("run", "")
    )
    assert env["TAG"] == "${{ needs.plan.outputs.tag }}"


def test_release_runs_on_main_and_tags_are_never_cancelled() -> None:
    concurrency = release_workflow()["concurrency"]
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"


def test_spec_carries_libyaml_so_the_frozen_app_parses_fast() -> None:
    """Gap closure N3: without ``yaml._yaml`` the app falls back to the slow pure-Python loader."""
    assert re.search(r'hiddenimports\s*=.*\["yaml\._yaml"\]', SPEC)


# Plan N5 (audit 3.5): the shipped library's version is written once, in data/library/VERSION,
# and its notes in data/library/NOTES.md, in place of four hand edits per library milestone.
LIBRARY_DIR = PACKAGING.parent / "data" / "library"
LIBRARY_VERSION = (LIBRARY_DIR / "VERSION").read_text(encoding="utf-8").strip()


def test_the_shipped_library_version_is_written_once() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", LIBRARY_VERSION)
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text("utf-8")
    assert workflow.count("data\\library\\VERSION") == 2  # the pack step and the first start
    assert not re.search(r"psa-devices[^\n]*\d+\.\d+\.\d+", workflow)
    readme = (PACKAGING.parent / "README.md").read_text(encoding="utf-8")
    assert LIBRARY_VERSION not in readme  # its commands read the file or say <version>


def test_the_library_notes_start_with_the_shipped_version() -> None:
    """The pack step joins the version lines of NOTES.md, newest first, into the package's
    release notes; the newest is the version being shipped."""
    notes = (LIBRARY_DIR / "NOTES.md").read_text(encoding="utf-8").splitlines()
    versions = [line.split(":", 1)[0] for line in notes if re.match(r"\d+\.\d+\.\d+: ", line)]
    assert versions[0] == LIBRARY_VERSION
    assert len(versions) == len(set(versions)) >= 24
    workflow = (PACKAGING.parent / ".github" / "workflows" / "release.yml").read_text("utf-8")
    assert "data\\library\\NOTES.md" in workflow
