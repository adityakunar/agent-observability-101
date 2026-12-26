"""Run the model and audit targets with stub commands: no services, no network."""

import os
import re
import subprocess
from pathlib import Path

import pytest

MAKEFILE = Path(__file__).parents[1] / "Makefile"
PINNED = re.search(r"^RAPID_MLX_VERSION\s*\?=\s*(\S+)", MAKEFILE.read_text(), re.M).group(1)


@pytest.mark.parametrize("version, downloaded", [(PINNED, True), (PINNED, False), ("0.16.2", True)])
def test_model_checks_tool_version_before_starting(
    tmp_path: Path, version: str, downloaded: bool
) -> None:
    (tmp_path / "Makefile").write_text(MAKEFILE.read_text())
    binary = tmp_path / "rapid-mlx"
    binary.write_text(
        f'#!/bin/sh\nif [ "$1" = --version ]; then echo "rapid-mlx {version}"; '
        'else echo "$@" > model-args; cp .run/model-* .; touch model-started; fi\n'
    )
    binary.chmod(493)
    # Stands in for the Python of rapid-mlx's tool folder, which sits beside rapid-mlx.
    python = tmp_path / "python"
    python.write_text("#!/bin/sh\necho 3.12.16\n")
    python.chmod(493)
    if downloaded:
        refs = tmp_path / "hub" / "models--org--gemma" / "refs"
        refs.mkdir(parents=True)
        (refs / "main").write_text("475b908")
    # Stands in for the macOS sandbox: keeps the profile it was given, then runs the command.
    sandbox = tmp_path / "sandbox-exec"
    sandbox.write_text('#!/bin/sh\nprintf %s "$2" > sandbox-profile; shift 2; exec "$@"\n')
    sandbox.chmod(493)
    result = subprocess.run(
        ["make", "model"],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "HF_HUB_CACHE": str(tmp_path / "hub"),
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert (tmp_path / "model-started").exists() == (version == PINNED)
    if version == PINNED:
        assert result.returncode == 0, result.stderr
        # The server runs with no route off the computer.
        profile = (tmp_path / "sandbox-profile").read_text()
        assert "(deny network*)" in profile
        assert '(allow network* (remote ip "localhost:*"))' in profile
        # Unix sockets only in the folder that holds rapid-mlx's restart socket.
        run = tmp_path / ".rapid-mlx" / "run"
        assert run.is_dir()
        assert f'(local unix-socket (subpath "{run}"))' in profile
        # The server is asked to keep no prompt cache on disk (SECURITY.md 3.5).
        assert "--disable-disk-caches" in (tmp_path / "model-args").read_text().split()
        # The server's Python is on record while it serves, and gone once it stops.
        assert (tmp_path / "model-python").read_text() == "3.12.16 9000\n"
        assert (tmp_path / ".run" / "model-python").read_text() == ""
        # So are the exact model files. Without a download there are none to name, and the
        # server starts all the same.
        files = "models--org--gemma 475b908\n" if downloaded else ""
        assert (tmp_path / "model-weights").read_text() == f"9000\n{files}"
        assert (tmp_path / ".run" / "model-weights").read_text() == ""
    else:
        assert result.returncode != 0
        assert f"uv tool install --python 3.12 rapid-mlx=={PINNED}" in result.stderr


@pytest.mark.parametrize("started", [True, False])
def test_down_forgets_the_python_only_of_the_model_it_stops(tmp_path: Path, started: bool) -> None:
    # A record left behind would stamp an old server's Python on the next one. A model that
    # make up did not start, such as make model in another terminal, keeps running, and so
    # does its record.
    (tmp_path / "Makefile").write_text(MAKEFILE.read_text())
    run = tmp_path / ".run"
    run.mkdir()
    (run / "model-python").write_text("3.12.16\n")
    model = subprocess.Popen(["sleep", "30"]) if started else None
    (run / "model.pid").write_text(f"{model.pid}\n" if model else "")
    (run / "server.pid").write_text("")
    # A port where nothing answers: make down must not reach a real model and stop it.
    quiet = "MODEL_URL=http://localhost:9/v1/models"
    subprocess.run(["make", "down", quiet], cwd=tmp_path, capture_output=True, timeout=10)
    if model:
        model.wait(timeout=5)
    assert (run / "model-python").read_text() == ("" if started else "3.12.16\n")


def _audit(tmp_path: Path, uv_script: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "Makefile").write_text(MAKEFILE.read_text())
    uv = tmp_path / "uv"
    uv.write_text(f'#!/bin/sh\necho "$*" >> calls.log\n{uv_script}\n')
    uv.chmod(493)
    return subprocess.run(
        ["make", "audit", f"UV={uv}", "AUDIT_ARGS=--ignore-until-fixed GHSA-test"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )


@pytest.mark.parametrize("vulnerable", [False, True])
def test_audit_scans_the_lockfile_and_fails_on_findings(tmp_path: Path, vulnerable: bool) -> None:
    result = _audit(tmp_path, f'case "$*" in *--help*) exit 0;; esac\nexit {int(vulnerable)}')
    calls = (tmp_path / "calls.log").read_text()
    assert "audit --locked --preview-features audit-command --ignore-until-fixed GHSA-test" in calls
    assert (result.returncode != 0) == vulnerable


def test_audit_explains_an_old_uv(tmp_path: Path) -> None:
    result = _audit(tmp_path, "exit 2")
    assert result.returncode != 0
    assert "uv self update" in result.stderr
    assert "--locked" not in (tmp_path / "calls.log").read_text()


@pytest.mark.parametrize(("argument", "profile"), [([], "local"), (["PROFILE=haiku"], "haiku")])
def test_one_switch_selects_the_model(tmp_path: Path, argument: list[str], profile: str) -> None:
    """Plain make means the local model, also when .env.local names a different one."""
    (tmp_path / "Makefile").write_text(MAKEFILE.read_text())
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\necho "PROFILE=$PROFILE" > seen\n')
    uv.chmod(493)
    environment = {key: value for key, value in os.environ.items() if key != "PROFILE"}
    subprocess.run(
        ["make", "chat", f"UV={uv}", *argument],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert (tmp_path / "seen").read_text() == f"PROFILE={profile}\n"


RELEASE_CHECK = MAKEFILE.parent / "experiments" / "release-check.sh"
# Stands in for make: logs each call, records a run for measure, and lets compare fail on
# the page named in FAIL.
FAKE_MAKE = """#!/bin/sh
echo "$*" >> calls.log
case "$*" in
    *"measure SCENARIO="*) mkdir -p .run/measure/$(date +%s)-$$ ;;
    *"measure RUN="*) echo "   1  median   3.0   p90   3.1   of 21 chats" ;;
    *compare*) case "$*" in *"$FAIL"*) exit 1 ;; esac ;;
esac
"""


def _release_check(tmp_path: Path, fail: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "customers").mkdir()
    for page in ("allergen", "order"):
        (tmp_path / "customers" / f"{page}.toml").touch()
    home = tmp_path / "home"
    (home / ".rapid-mlx/tools/rapid-mlx-1.1.8-py3.12" / "bin").mkdir(parents=True)
    (home / ".rapid-mlx/tools/rapid-mlx-1.1.8-py3.12" / "bin" / "rapid-mlx").write_text("")
    (home / ".rapid-mlx/tools/rapid-mlx-1.1.8-py3.12" / "bin" / "rapid-mlx").chmod(
        493
    )  # installed: no uv
    make = tmp_path / "make"
    make.write_text(FAKE_MAKE)
    make.chmod(493)
    (tmp_path / ".run").mkdir()
    (tmp_path / ".run" / "model.log").touch()
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", "RUN_AS": "env", "MLX_HOME": str(home)}
    return subprocess.run(
        ["sh", str(RELEASE_CHECK), "1.1.8"],
        cwd=tmp_path,
        env={**env, "PIN": "1.1.0", "PIN_PYTHON": "3.12", "FAIL": fail},
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("fail", ["nothing", "B1-order"])
def test_the_release_check_runs_a_b_b_a_and_fails_when_one_page_does(
    tmp_path: Path, fail: str
) -> None:
    result = _release_check(tmp_path, fail)
    assert result.returncode == (fail != "nothing"), result.stderr
    calls = (tmp_path / "calls.log").read_text().splitlines()
    ups = [c for c in calls if c.startswith("--no-print-directory up")]
    assert [c.split("RAPID_MLX_VERSION=")[1] for c in ups] == ["1.1.0", "1.1.8", "1.1.8", "1.1.0"]
    assert (
        f"PATH={tmp_path}/home/.rapid-mlx/tools/rapid-mlx-1.1.8-py3.12/bin:" in ups[1]
    )  # B runs the new copy
    runs = sorted(p.name for p in next((tmp_path / ".run" / "release").iterdir()).iterdir())
    assert [r for r in runs if r[0] in "AB"] == [
        f"{b}-{p}" for b in ("A1", "A2", "B1", "B2") for p in ("allergen", "order")
    ]
    assert "-- B2, seconds per turn\n   1  median" in result.stdout


PROMISE_CHECK = MAKEFILE.parent / "experiments" / "promise-check.sh"


def _repository(folder: Path) -> None:
    """A repository whose commit holds one page; the model's Python and the runs are ignored."""
    (folder / "customers").mkdir()
    (folder / "customers" / "order.toml").touch()
    (folder / ".gitignore").write_text(".run/\n")
    (folder / ".run").mkdir()
    (folder / ".run" / "model-python").write_text("3.12.16 9000\n")
    _git(folder, "init", "--quiet")
    _commit(folder)


def _git(folder: Path, *args: str) -> str:
    # No global settings: a hook or a signature of this user must not run here.
    env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull}
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run(
        ["git", *who, *args], cwd=folder, env=env, capture_output=True, text=True, check=True
    ).stdout


def _commit(folder: Path) -> None:
    _git(folder, "add", ".")
    _git(folder, "commit", "--quiet", "-m", "one")


def _promise_check(folder: Path, bin: Path, fail: str) -> subprocess.CompletedProcess[str]:
    bin.mkdir()
    # make -C <folder>: the run lands in the folder of the code that played it.
    (bin / "make").write_text(
        f"""#!/bin/sh
echo "$*" >> {bin}/calls.log
case "$*" in
    *"measure SCENARIO="*) mkdir -p "$3/.run/measure/$(date +%s)-$$" ;;
    *compare*) case "$*" in *"{fail}"*) exit 1 ;; esac ;;
esac
"""
    )
    (bin / "make").chmod(493)
    return subprocess.run(
        ["sh", str(PROMISE_CHECK), "HEAD~1", "order", "readme"],
        cwd=folder,
        env={"PATH": f"{bin}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": os.devnull},
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize(
    ("fail", "blocks", "plays"),
    [
        ("nothing", False, 4),
        ("B1a-order", False, 8),  # worse in round 1 only: played again, then passed
        ("-order", True, 8),  # worse in both rounds
    ],
)
def test_the_promise_check_stops_on_a_page_that_reads_worse_twice(
    tmp_path: Path, fail: str, blocks: bool, plays: int
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _repository(repo)
    (repo / "customers" / "readme.toml").touch()  # new since OLD: nothing to compare
    _commit(repo)
    result = _promise_check(repo, tmp_path / "bin", fail)
    assert result.returncode == blocks, result.stderr
    assert "readme is new" in result.stdout
    calls = (tmp_path / "bin" / "calls.log").read_text().splitlines()
    played = [c.split()[2] for c in calls if "measure SCENARIO=order" in c]
    assert [Path(folder).name for folder in played] == ["old", "repo", "repo", "old"] * (plays // 4)
    assert not any("readme" in c for c in calls)
    assert _git(repo, "worktree", "list").count("\n") == 1  # the old checkout is gone


def test_the_promise_check_refuses_code_that_no_commit_holds(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _repository(repo)
    (repo / "customers" / "readme.toml").touch()
    _commit(repo)
    (repo / "customers" / "order.toml").write_text("changed")
    result = _promise_check(repo, tmp_path / "bin", "nothing")
    assert result.returncode == 2 and "commit your changes first" in result.stderr
    assert not (tmp_path / "bin" / "calls.log").exists()


def test_the_promise_check_refuses_to_compare_a_commit_with_itself(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _repository(repo)
    (tmp_path / "bin").mkdir()
    result = subprocess.run(
        ["sh", str(PROMISE_CHECK), "HEAD"], cwd=repo, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 2 and "nothing to compare" in result.stderr


def test_the_release_check_needs_a_version(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(MAKEFILE.read_text())
    result = subprocess.run(["make", "release-check"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2 and "usage: make release-check NEW=" in result.stderr
