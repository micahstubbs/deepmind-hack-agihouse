"""End-to-end CLI smoke tests."""

import re
from types import SimpleNamespace

from cellforge.cli import main


def test_cli_full_slice_runs_and_localizes_break(tmp_path, capsys):
    rc = main(["--inject-break", "silent_drop:S003", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    # The whole story is present in the output.
    assert "Advisory artifacts" in out
    assert "Compiled Opentrons protocol" in out
    assert "def run(protocol" in out
    assert "HANDOFF_SILENT_DROP" in out
    assert "localized to: handoff" in out
    # Artifacts were written.
    assert (tmp_path / "protocol.py").exists()
    assert (tmp_path / "report.md").exists()


def test_cli_repair_demo_reaches_feasible(tmp_path, capsys):
    rc = main([
        "--assay", "fixtures/assay_repair_demo.json",
        "--inject-break", "none",
        "--out", str(tmp_path),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Repairs applied" in out
    assert "Flex" in out


def test_cli_clean_run_has_no_findings(tmp_path, capsys):
    rc = main(["--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "cleanly" in out


def test_cli_unknown_break_kind_errors_loudly(tmp_path, capsys):
    # Regression: a typo'd break kind used to silently report "all clean" (exit 0).
    rc = main(["--inject-break", "silentdrop:S003", "--out", str(tmp_path)])
    err = capsys.readouterr().err
    assert rc == 2
    assert "unknown --inject-break kind" in err


def test_cli_missing_assay_file_is_clean_error(tmp_path, capsys):
    # Regression: a missing assay file used to dump a raw traceback.
    rc = main(["--assay", "does_not_exist.json", "--out", str(tmp_path)])
    captured = capsys.readouterr()
    assert rc == 2
    assert "assay file not found" in captured.err
    assert "Traceback" not in captured.err


def test_cli_break_sample_not_in_assay_warns(tmp_path, capsys):
    rc = main(["--inject-break", "silent_drop:S999", "--out", str(tmp_path)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "will not fire" in captured.err
    assert "cleanly" in captured.out


def test_cli_wrong_id_requires_target(tmp_path, capsys):
    rc = main(["--inject-break", "wrong_id:S002", "--out", str(tmp_path)])
    assert rc == 2
    assert "requires a target id" in capsys.readouterr().err


def test_cli_shows_schedule_view(tmp_path, capsys):
    rc = main(["--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Schedule (deadlock-free, resource-aware)" in out
    assert "makespan:" in out
    assert "utilization" in out
    assert "amplify" in out  # an op appears in the timeline


def test_cli_hamilton_compiles_vendor2(tmp_path, capsys):
    rc = main(["--hamilton", "--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Hamilton STAR method" in out
    assert "VENUS" in out
    assert (tmp_path / "method_hamilton.txt").exists()


def test_cli_hamilton_off_by_default(tmp_path, capsys):
    rc = main(["--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Hamilton STAR method" not in out
    assert not (tmp_path / "method_hamilton.txt").exists()


def test_cli_shows_handoff_reconciliation_and_run_level_finding(tmp_path, capsys):
    rc = main(["--inject-break", "silent_drop:S003", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "hand-off reconciliation:" in out
    assert "landed_in_LIMS=3" in out
    assert "HANDOFF_COUNT_MISMATCH" in out
    assert "(run-level)" in out


def test_cli_from_text_inline(tmp_path, capsys):
    desc = (
        "PCR run\n"
        "For samples S001-S003\n"
        "Add 18 ul mastermix to the pcr plate from the reagents reservoir\n"
        "Thermocycle 25 cycles\n"
    )
    rc = main(["--from-text", desc, "--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "designing a cell for: PCR run" in out
    assert "feasible=True" in out


def test_cli_from_text_file(tmp_path, capsys):
    rc = main([
        "--from-text", "fixtures/assay_pcr_prep.txt",
        "--inject-break", "none", "--out", str(tmp_path),
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "feasible=True" in out


def test_cli_from_text_unparseable_errors(tmp_path, capsys):
    rc = main(["--from-text", "blah blah nothing here", "--out", str(tmp_path)])
    assert rc == 2
    assert "could not parse any steps" in capsys.readouterr().err


def test_cli_operator_dry_run(tmp_path, capsys):
    rc = main(["--operator-dry-run", "--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Tier-3 operator dry-run" in out
    assert "status: complete" in out
    # humanoid 5th grounding layer: safety interlock + perception verification
    assert "human in workspace: BLOCKED" in out
    assert "verification failed" in out


def test_cli_operator_dry_run_off_by_default(tmp_path, capsys):
    rc = main(["--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Tier-3 operator dry-run" not in out


def _graduation_cycles(output: str) -> list[tuple[int, str, str, int]]:
    rows = []
    pattern = re.compile(
        r"^\s*cycle\s+(\d+):\s+(agreement|DISAGREEMENT)\s+->\s+"
        r"tier=(\w+)\s+streak=(\d+)"
    )
    for line in output.splitlines():
        match = pattern.match(line)
        if match:
            cycle, outcome, tier, streak = match.groups()
            rows.append((int(cycle), outcome, tier, int(streak)))
    return rows


def test_cli_graduate_n_clean_cycles_then_demotes(tmp_path, capsys):
    rc = main(["--graduate", "10", "--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Tier graduation across runs" in out
    assert _graduation_cycles(out) == [
        (1, "agreement", "ADVISORY", 1),
        (2, "agreement", "ADVISORY", 2),
        (3, "agreement", "ADVISORY", 3),
        (4, "agreement", "ADVISORY", 4),
        (5, "agreement", "CONFIG", 0),
        (6, "agreement", "CONFIG", 1),
        (7, "agreement", "CONFIG", 2),
        (8, "agreement", "CONFIG", 3),
        (9, "agreement", "CONFIG", 4),
        (10, "agreement", "OPERATOR", 0),
        (11, "DISAGREEMENT", "CONFIG", 0),
    ]
    assert "final trust tier for ('pcr_cell', 'transfer'): CONFIG" in out


def test_cli_graduate_off_by_default(tmp_path, capsys):
    rc = main(["--inject-break", "none", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Tier graduation across runs" not in out


def test_cli_deepmind_smoke_uses_client_and_exits(monkeypatch, capsys):
    class FakeClient:
        def generate_text(self, prompt: str) -> str:
            assert "cellforge-deepmind-ok" in prompt
            return "cellforge-deepmind-ok"

    monkeypatch.setattr(
        "cellforge.cli.load_deepmind_config",
        lambda: SimpleNamespace(model="gemini-test-model"),
    )
    monkeypatch.setattr("cellforge.cli.DeepMindClient", lambda _config: FakeClient())

    rc = main(["--deepmind-smoke"])
    captured = capsys.readouterr()

    assert rc == 0
    assert "DeepMind/Gemini API smoke check: ok" in captured.out
    assert "Advisory artifacts" not in captured.out


def test_cli_deepmind_smoke_reports_missing_key(monkeypatch, capsys):
    from cellforge.deepmind import DeepMindConfigError

    def missing_config():
        raise DeepMindConfigError("Set GEMINI_API_KEY in .env")

    monkeypatch.setattr("cellforge.cli.load_deepmind_config", missing_config)

    rc = main(["--deepmind-smoke"])

    assert rc == 2
    assert "Set GEMINI_API_KEY" in capsys.readouterr().err
