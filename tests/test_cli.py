"""End-to-end CLI smoke tests."""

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
