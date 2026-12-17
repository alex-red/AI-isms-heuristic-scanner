import pytest
from ai_isms import analyze
from ai_isms.engine import consolidate
from ai_isms.models import Finding, Span


def test_short_text_is_ungraded():
    r = analyze("Great question! It's not about speed. It's about transformation.")
    assert r.scores["overall"] is None
    assert r.scores["band"] == "Ungraded"
    assert r.findings  # findings are still reported


def test_formulaic_scores_far_above_specific(formulaic, specific):
    s, h = analyze(formulaic).scores, analyze(specific).scores
    assert s["overall"] >= 40
    assert h["overall"] <= 12
    assert set(s["dimensions"]) == set(h["dimensions"])


def test_overlapping_findings_are_downweighted():
    a = Finding("L02", "generic_vocabulary", "a", [Span(0, 20)], 3, 0.9, id="F1")
    b = Finding("C05", "semantic_emptiness", "b", [Span(2, 18)], 2, 0.6, id="F2")
    consolidate([a, b])
    assert a.weight == 1.0 and b.weight == 0.35
    assert "F1" in b.related


def test_report_serializes(formulaic):
    d = analyze(formulaic).to_dict()
    assert d["findings"][0]["excerpt"]
    assert len(d["sentences"]) > 10
    assert d["paragraphs"]


def test_score_comes_only_from_visible_findings():
    # Twenty identical sentences: the contribution estimate rates most of them 0, but with only S01
    # enabled there are no findings, so there is nothing to score.
    r = analyze("The server must accept signed requests. " * 20, only=["S01"])
    assert r.findings == [] and r.scores["overall"] == 0.0
    assert r.scores["noncontributing_share"] > 0.5  # still reported


def test_profile_scaling_is_continuous():
    from ai_isms.models import Finding, Span
    from ai_isms.scoring import finding_points
    f = Finding("S01", "structure_rhythm", "m", [Span(0, 1)], severity=1, confidence=1.0)
    g = Finding("S01", "structure_rhythm", "m", [Span(0, 1)], severity=1, confidence=1.0, scale=0.8)
    assert finding_points(g, 100) == pytest.approx(0.8 * finding_points(f, 100))


def test_band_matches_displayed_score():
    from ai_isms.scoring import band
    assert band(round(11.96, 1))[0] == "Light"


def test_crlf_offsets_point_into_the_original_text():
    text = "Great question!\r\nIn today's fast-paced world, we must delve into the details.\r\n"
    r = analyze(text)
    assert r.text == text
    t01 = next(f for f in r.findings if f.rule_id == "T01")
    assert text[t01.spans[0].start:t01.spans[0].end] == "Great question"
    l03 = next(f for f in r.findings if f.rule_id == "L03")
    assert text[l03.spans[0].start:l03.spans[0].end].lower().startswith("in today's")


def test_config_records_threshold_overrides():
    assert analyze("Some text here.", thresholds={"S01.per250": 5}).config["thresholds"] == {"S01.per250": 5}
