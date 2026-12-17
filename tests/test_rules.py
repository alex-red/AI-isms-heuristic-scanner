import pytest

from ai_isms import analyze
from ai_isms.rules import RULES


def ids(text, **kw):
    return {f.rule_id for f in analyze(text, **kw).findings}


def test_catalog_has_40_rules_across_six_dimensions():
    assert len(RULES) == 40
    assert len({r.category for r in RULES.values()}) == 6


@pytest.mark.parametrize("rule_id,text", [
    ("R01", "It's not about speed. It's about transformation."),
    ("R01", "AI isn't just changing how we work—it's reshaping what's possible."),
    ("R02", "We shipped the change last week. The result? Latency dropped across the board."),
    ("R04", "Here's what most people miss: the cache was never warm."),
    ("R05", "We rewrote the scheduler over two quarters and cut costs by a third.\n\nAnd that changes everything."),
    ("L03", "In today's rapidly evolving digital landscape, teams need tools."),
    ("L02", "Our robust, scalable, and innovative platform helps."),
    ("L06", "This feature is a double-edged sword for the team."),
    ("T01", "Great question! The answer is 42."),
    ("T04", "I'll be honest, the migration was painful."),
    ("T05", "This could potentially reduce costs in some cases."),
    ("T06", "Let's dive in and configure the server."),
    ("D04", "We did this in order to reduce latency."),
    ("C02", "This design matters because it is important."),
    ("C07", "To succeed, stay curious and embrace change."),
    ("L07", "The guard is load-bearing: without it the parser quietly accepts bad input, and the test refuses to pass."),
    ("R01", "Remote work is more than just a trend."),
    ("R07", "The festival returned in 2024, highlighting the importance of community in the region."),
    ("C08", "Experts say the market will keep growing, and studies show customers agree."),
])
def test_rule_fires(rule_id, text):
    assert rule_id in ids(text)


@pytest.mark.parametrize("rule_id,text", [
    ("R01", "The service is not ready yet because the database migration failed on Tuesday."),
    ("R02", "Should we cache the result? We measured it, and the cache saved 40 ms per request on average, so yes."),
    ("L01", "We use a robust retry policy."),  # a single word is never flagged
    ("L07", "The beam is load-bearing, so we left it in place and reinforced the joists around it instead."),
    ("S01", "One dash — here. Then plain sentences follow for a while and nothing else happens at all in this text."),
    ("R01", "The file wasn't found. It is created on first run by the installer."),
    ("R01", "The bill was more than a million dollars."),
    ("R07", "The light fell across the water, reflecting the hills."),  # one descriptive participle is prose
    ("C08", "Experts say the effect is small (Smith et al., 2021)."),  # cited
    ("C02", "The API key expired so we rotated the key and redeployed the worker."),
    ("C02", "Use `it is what it is` as the test string."),  # inline code is not prose
    ("C05", "Use `groundbreaking` as the label."),
])
def test_rule_does_not_fire(rule_id, text):
    assert rule_id not in ids(text)


def test_staccato_and_uniform_rhythm():
    stacc = "We tried. It failed. We retried. It failed again. Then we read the logs carefully and found the bug."
    assert "S02" in ids(stacc + " " + stacc)
    uniform = " ".join(["The team reviewed every open ticket this week."] * 2 + [
        "The service handled more traffic than last month.", "The new cache reduced load on the main database.",
        "The deploy pipeline now runs in under ten minutes.", "The on-call rotation added two more engineers today.",
        "The dashboard shows error rates for every single region.", "The budget review is scheduled for next Tuesday morning.",
        "The design doc covers the migration plan in detail.", "The release notes list every change we shipped.",
    ])
    assert "S03" in ids(uniform)


def test_em_dash_density():
    text = " ".join(["The plan — such as it was — worked for a while, then stalled."] * 4)
    assert "S01" in ids(text)


def test_l07_is_a_local_cluster():
    terms = "The fix is load-bearing. It quietly refuses bad input."
    filler = " ".join(["The team reviewed the open tickets and closed most of them this week."] * 80)
    assert "L07" in ids(terms)
    # A cluster stays a cluster when unrelated text is appended: long documents must not dilute it away.
    assert "L07" in ids(terms + " " + filler)
    # The same three words spread across 1,000 words are not a cluster.
    spread = filler[:2000] + " The fix is load-bearing. " + filler[:2000] + " It quietly works. " + filler[:2000] + " It refuses."
    assert "L07" not in ids(spread)


def test_l07_survives_unicode_case_folding():
    analyze("The premıse is quietly falsified, and the plainly refusing seam is load-bearing.")  # dotless i


def test_l01_counts_inflections_once():
    assert "L01" not in ids("We delve, he delves, they keep delving into it.")
    assert "L01" in ids("We delve into a rich tapestry of pivotal ideas.")


def test_d01_ignores_contradictions_and_changed_numbers():
    base = "The server must accept signed requests from every registered client in the cluster."
    assert "D01" not in ids(base + " " + base.replace("must accept", "must not accept"))
    assert "D01" not in ids(base + " " + base.replace("must", "may"))
    t = "Retries are capped at 3 attempts for each upload job on the worker. "
    assert "D01" not in ids(t + t.replace("3", "5"))
    assert "D01" in ids(base + " " + base)


def test_d01_reports_document_sentence_numbers():
    s = "The server must accept signed requests from every registered client in the cluster."
    f = next(f for f in analyze(f"# Title\n\nIntro line here.\n\n{s} {s}").findings if f.rule_id == "D01")
    assert "Sentences 3 and 4" in f.message  # heading is sentence 1


def test_d03_ignores_a_summary_heading_that_opens_the_text():
    body = ("This change adds a retry loop to the uploader so transient network failures no longer abort the job. "
            "We log the attempt count. The default is three attempts with backoff starting at 200 ms.\n\n")
    assert "D03" not in ids("## Summary\n\n" + body * 2)


def test_r01_r06_do_not_double_count():
    r = analyze("It's not a tool, it's a mindset. This isn't about speed, it's about trust.\n\n"
                "Growth is not a number, it is a culture. We ship code. It's not magic, it's discipline.")
    r06 = next(f for f in r.findings if f.rule_id == "R06")
    assert r06.weight < 1.0  # same spans as R01: counted once


def test_checklists_and_changelogs_do_not_count_as_repeated_starters():
    checklist = "\n".join(f"- [x] I have {v} the change." for v in ("tested", "documented", "reviewed", "linted"))
    assert "S07" in ids(checklist)  # the box is masked, so "I" is the starter
    changelog = "\n\n".join(f"1.8{i}.0 - Fixed a crash in the parser on empty input number {i}." for i in range(5))
    assert "S07" not in ids(changelog)


def test_code_blocks_are_ignored():
    text = "Run the script below.\n\n```python\n# In today's fast-paced world, delve into the tapestry\nprint('Great question!')\n```\n"
    assert ids(text) == set()


def test_disable_and_only():
    text = "Great question! It's not about speed. It's about transformation."
    assert "T01" not in ids(text, disabled=["T01"])
    assert ids(text, only=["R01"]) == {"R01"}


def test_profile_can_disable_rule():
    text = "Let's dive in and configure the server. Feel free to ask questions."
    assert "T06" in ids(text, profile="general")
    assert "T06" not in ids(text, profile="casual")


def test_findings_have_valid_spans(formulaic):
    r = analyze(formulaic)
    for f in r.findings:
        assert f.spans and all(0 <= s.start < s.end <= len(formulaic) for s in f.spans)
        assert 1 <= f.severity <= 5 and 0 <= f.confidence <= 1
        assert f.id


def test_human_text_is_clean(specific):
    assert analyze(specific).findings == []


def test_quoted_mentions_are_not_uses():
    text = 'Avoid openers like "In today\'s rapidly evolving landscape" and templates like “It\'s not X, it\'s Y”.'
    assert ids(text) == set()


def test_bold_label_paragraph_is_a_heading():
    from ai_isms.text import parse

    doc = parse("**Setup** (optional)\n\nInstall the package first.")
    assert doc.paragraphs[0].kind == "heading"
