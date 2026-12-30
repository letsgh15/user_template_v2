"""Proste testy dla scripts/check.py (uruchom: pytest)."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts import check

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"


def test_build_steps_check_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=False)}
    assert "--check" in steps["ruff format"]
    assert "--fix" not in steps["ruff check"]
    assert "-check" in steps["terraform fmt"]


def test_build_steps_fix_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=True)}
    assert "--fix" in steps["ruff check"]
    assert "--check" not in steps["ruff format"]
    assert "-check" not in steps["terraform fmt"]


def test_run_skips_missing_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "narzedzie-ktorego-nie-ma-xyz")
    assert check.run(step) is True
    assert "SKIP" in capsys.readouterr().out


def test_help_exits_zero():
    result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "--fix" in result.stdout


RUFF_CHECK = ("ruff check", "ruff", ["ruff", "check", "scripts"], "ruff")
TF_VALIDATE = ("terraform validate", "terraform", ["terraform", "validate"], "terraform")


def as_tuples(steps):
    return [(s.name, s.group, s.cmd, s.tool) for s in steps]


def test_build_steps_exact_commands_in_check_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert as_tuples(check.build_steps(fix=False)) == [
        RUFF_CHECK,
        ("ruff format", "ruff", ["ruff", "format", "scripts", "--check"], "ruff"),
        (
            "terraform fmt",
            "terraform",
            ["terraform", "fmt", "-recursive", "-check", "-diff"],
            "terraform",
        ),
    ]


def test_build_steps_exact_commands_in_fix_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert as_tuples(check.build_steps(fix=True)) == [
        ("ruff check", "ruff", ["ruff", "check", "scripts", "--fix"], "ruff"),
        ("ruff format", "ruff", ["ruff", "format", "scripts"], "ruff"),
        ("terraform fmt", "terraform", ["terraform", "fmt", "-recursive"], "terraform"),
    ]


def test_validate_is_added_only_after_terraform_init(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    (tmp_path / ".terraform").mkdir()
    assert as_tuples(check.build_steps(fix=False))[-1] == TF_VALIDATE


def python_step(code):
    return check.Step("krok", "ruff", [sys.executable, "-c", code], sys.executable)


def test_run_success_hides_tool_output(capsys):
    assert check.run(python_step("print('szum')")) is True
    assert capsys.readouterr().out == "OK    krok\n"


def test_run_failure_shows_stdout_and_stderr(capsys):
    code = "import sys; print('na stdout'); print('na stderr', file=sys.stderr); sys.exit(3)"
    assert check.run(python_step(code)) is False
    assert capsys.readouterr().out == "FAIL  krok\nna stdout\nna stderr\n"


def test_run_uses_project_root_as_cwd(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    assert check.run(python_step("open('slad', 'w').close()")) is True
    assert (tmp_path / "slad").exists()


@pytest.fixture
def run_main(tmp_path, monkeypatch):
    """Uruchamia main() z podanymi argumentami, bez wywoływania prawdziwych narzędzi."""

    def _run_main(*argv, failing=()):
        executed = []

        def fake_run(step):
            executed.append(step)
            return step.name not in failing

        monkeypatch.setattr(check, "ROOT", tmp_path)
        monkeypatch.setattr(check, "run", fake_run)
        monkeypatch.setattr(sys, "argv", ["check.py", *argv])
        return check.main(), executed

    return _run_main


def test_main_returns_zero_when_all_steps_pass(run_main, capsys):
    code, executed = run_main()
    assert code == 0
    assert [s.name for s in executed] == ["ruff check", "ruff format", "terraform fmt"]
    assert "--fix" not in executed[0].cmd
    assert capsys.readouterr().out == "\nWszystko OK.\n"


def test_main_runs_all_steps_and_lists_failures(run_main, capsys):
    code, executed = run_main(failing=("ruff check", "terraform fmt"))
    assert code == 1
    assert len(executed) == 3
    assert capsys.readouterr().out == "\nNiepowodzenia: ruff check, terraform fmt\n"


def test_main_passes_fix_flag(run_main):
    _, executed = run_main("--fix")
    assert "--fix" in executed[0].cmd


@pytest.mark.parametrize(
    ("argv", "groups"),
    [
        (("--skip", "ruff"), {"terraform"}),
        (("--skip", "terraform"), {"ruff"}),
        (("--skip", "ruff", "--skip", "terraform"), set()),
    ],
)
def test_main_skips_selected_groups(run_main, argv, groups):
    code, executed = run_main(*argv)
    assert code == 0
    assert {s.group for s in executed} == groups


def test_main_rejects_unknown_group(run_main):
    with pytest.raises(SystemExit) as error:
        run_main("--skip", "nieznana")
    assert error.value.code == 2
