"""De-slop edits: only safe, verified, mechanical changes."""

from ai_isms.fix import apply_edits, candidate_edits, deslop
from ai_isms import analyze


def test_wordy_phrases_are_shortened_with_case_kept():
    res = deslop("In order to ship, we cut scope. We did this in order to reduce latency by 40 ms.")
    assert res.text == "To ship, we cut scope. We did this to reduce latency by 40 ms."
    assert all(e.rule_id == "D04" for e in res.applied)


def test_empty_sentences_and_lead_ins_are_removed():
    text = ("Great question! It's worth noting that the cache expires after 10 minutes. "
            "Restart the worker to clear it. Hope this helps!")
    res = deslop(text)
    assert res.text == "The cache expires after 10 minutes. Restart the worker to clear it."


def test_edits_never_touch_code_numbers_or_negations():
    text = "Run `in order to` as a test string. It is important to note that 3 is not 4."
    res = deslop(text)
    assert "`in order to`" in res.text and "3 is not 4" in res.text


def test_whether_or_not_is_left_alone():
    assert deslop("We ship whether or not it rains, because the date is fixed.").applied == []


def test_intensifiers_only_when_habitual():
    one = "The design is truly simple and easy to follow for new contributors on the team."
    assert deslop(one).applied == []
    many = ("This is truly remarkable. It is incredibly fast, undeniably useful and truly elegant. "
            "We are incredibly proud of it and truly grateful to everyone who helped.")
    res = deslop(many)
    assert "truly" not in res.text.lower() and "incredibly" not in res.text.lower()
    assert res.text.startswith("This is remarkable.")


def test_apply_edits_checks_text_still_matches():
    import pytest
    edits = candidate_edits(analyze("We did this in order to win."))
    with pytest.raises(ValueError):
        apply_edits("Different text entirely, nothing matches here.", edits)


def test_cli_suggest_prints_a_diff(tmp_path, capsys):
    from ai_isms.cli import main
    f = tmp_path / "draft.md"
    f.write_text("We did this in order to reduce latency.\n")
    assert main([str(f), "--suggest"]) == 0
    out = capsys.readouterr().out
    assert "-We did this in order to reduce latency." in out and "+We did this to reduce latency." in out
    assert f.read_text() == "We did this in order to reduce latency.\n"  # --suggest never writes
    assert main([str(f), "--apply"]) == 0
    assert f.read_text() == "We did this to reduce latency.\n"


def test_cli_rejects_bad_threshold_overrides():
    import pytest
    from ai_isms.cli import main
    for bad in ("S01=3", "ZZ9.per250=3", "S01.window=0", "S01.per250=abc"):
        with pytest.raises(SystemExit):
            main(["--set", bad, "-"])


def test_removing_filler_may_expose_but_not_introduce():
    res = deslop("Great question! Let's dive in. Our solutions empower teams to unlock growth and value. "
                 "These opportunities foster innovation and drive impact across the organization. "
                 "This approach creates value and transformation for every stakeholder in the business.")
    assert "Great question" not in res.text
    assert all(e.replacement == "" for e, _ in res.exposed)
