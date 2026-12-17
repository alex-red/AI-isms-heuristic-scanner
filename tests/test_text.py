from ai_isms.text import parse, stem


def test_sentence_split_handles_abbreviations_and_initials():
    doc = parse("Dr. Smith met J. Doe at 3.5 p.m. on Friday. They talked, e.g. about rust. Done!")
    assert [s.text for s in doc.sentences] == [
        "Dr. Smith met J. Doe at 3.5 p.m. on Friday.",
        "They talked, e.g. about rust.",
        "Done!",
    ]


def test_code_and_urls_are_masked_but_offsets_preserved():
    text = "Use `delve()` here.\n\n```\nIn today's fast-paced world\n```\n\nSee https://example.com/delve now."
    doc = parse(text)
    assert len(doc.masked) == len(text)
    assert "delve" not in doc.masked
    assert "fast-paced" not in doc.masked
    assert any(p.kind == "code" for p in doc.paragraphs)


def test_markdown_structure():
    doc = parse("# Title\n\nIntro line.\n\n- **One:** first\n- **Two:** second\n\n> quoted text")
    kinds = [p.kind for p in doc.paragraphs]
    assert kinds == ["heading", "prose", "list_item", "list_item", "quote"]
    assert doc.markdown["bold_lead_items"] == 2
    # Heading words are excluded from the prose word count.
    assert doc.word_count == 2 + 2 + 2 + 2


def test_stem():
    assert stem("solutions") == stem("solution")
    assert stem("changing") == stem("changed")


def test_unrendered_markdown_is_masked():
    text = ("Intro.\n\n<!-- Please fill this in! -->\n\n![logo](img.png) Done!\n\n> [!NOTE]\n> Read this.\n\n"
            "[comment]: # (Hidden note!)\n\n[^1]: A footnote stays.\n\nFish &amp; chips.")
    doc = parse(text)
    assert len(doc.masked) == len(text)
    for hidden in ("Please", "logo", "NOTE", "Hidden", "amp"):
        assert hidden not in doc.masked
    assert "footnote" in doc.masked
    assert doc.masked.count("!") == 1  # only the one in "Done!"


def test_tables_without_outer_pipes():
    doc = parse("a | b\n:--|--:\n1 | 2")
    assert [p.kind for p in doc.paragraphs] == ["table"] * 3


def test_invisible_markup_is_not_concrete_detail():
    from ai_isms.rules._util import specifics
    plain = "Our solutions drive growth and value for stakeholders across the ecosystem."
    for hidden in ("&amp;", "<!-- note -->", "[!NOTE]"):
        doc = parse(plain.replace("growth and", f"growth {hidden} and"))
        assert specifics(doc, doc.sentences[0]) == 0, hidden
    doc = parse(plain.replace("growth", "growth (`grow()`)"))
    assert specifics(doc, doc.sentences[0]) >= 1  # code still counts


def test_comment_marker_in_code_does_not_swallow_the_document():
    doc = parse("Use `<!--` here. Great question! This sentence must still be prose.")
    assert doc.word_count >= 8 and "Great" in doc.masked


def test_unclosed_comment_at_line_start_hides_the_rest():
    doc = parse("Real text.\n\n<!-- template instructions\nthat never close")
    assert "template" not in doc.masked and "Real" in doc.masked


def test_generics_and_comparisons_are_not_html():
    for t in ("Wrap it in a Box<T> first.", "Use Map<K, V> here.", "If a < b and c > d, stop."):
        assert parse(t).masked == t
    masked = parse("Some <b class='x'>bold</b> text.").masked
    assert "<b" not in masked and "</b>" not in masked and "bold" in masked


def test_sentence_starting_with_inline_code_is_split():
    doc = parse("Run `make`. `make test` fails on macOS.")
    assert len(doc.sentences) == 2


def test_number_is_one_detail():
    from ai_isms.rules._util import specifics
    doc = parse("It happened in 2026 at the plant.")
    assert specifics(doc, doc.sentences[0]) == 1
