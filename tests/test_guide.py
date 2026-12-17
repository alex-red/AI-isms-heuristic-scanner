import threading
import urllib.error
import urllib.request

import pytest

from ai_isms.cli import main
from ai_isms.fix import SAFE_REWRITES
from ai_isms.guide import build_site, llm_guide
from ai_isms.rules import RULES
from ai_isms.server import make_server


def test_guide_covers_every_rule_and_safe_rewrite():
    g = llm_guide()
    for rid, r in RULES.items():
        assert f"- {rid} {r.name}" in g
    for phrase, short in SAFE_REWRITES.items():
        assert phrase in g and short in g
    for must in ("Preserve meaning", "Never invent specifics", "## Verify", "## What to return"):
        assert must in g


def test_guide_profile_filter():
    g = llm_guide("technical")
    assert "- technical:" in g and "- creative:" not in g
    with pytest.raises(ValueError):
        llm_guide("nope")


def test_guide_example_change_log_matches_the_scanner():
    from ai_isms import analyze

    before = ("Great question! In today's fast-paced world, caching isn't just a nice-to-have — it's a game-changer. "
              "It's worth noting that our Redis layer cut p95 latency from 180 ms to 40 ms, highlighting the "
              "importance of a robust architecture. Experts say caching is essential. I hope this helps!")
    found = {f.rule_id for f in analyze(before).findings}
    g = llm_guide()
    log = g[g.index("Change log:"):g.index("## What to return")]
    claimed = {w.strip(",:") for line in log.splitlines() if line.startswith("- ") for w in line[2:].split()
               if w.strip(",:") in RULES}
    assert claimed and claimed <= found
    assert not analyze("Our Redis layer cut p95 latency from 180 ms to 40 ms.").findings


def test_cli_prints_guide(capsys):
    assert main(["--llm-guide"]) == 0
    assert capsys.readouterr().out == llm_guide()
    assert main(["--llm-guide", "-p", "chat"]) == 0
    assert capsys.readouterr().out == llm_guide("chat")


def test_build_site(tmp_path):
    build_site(tmp_path)
    assert (tmp_path / "llm.txt").read_text(encoding="utf-8") == llm_guide()
    assert "&lt;" not in (tmp_path / "llm.txt").read_text(encoding="utf-8")
    assert "<pre>" in (tmp_path / "llm" / "index.html").read_text(encoding="utf-8")


def test_server_routes():
    srv = make_server("127.0.0.1", 0, quiet=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/llm") as r:
            assert r.status == 200
            assert r.headers["Content-Type"].startswith("text/plain")
            assert r.read().decode() == llm_guide()
        with urllib.request.urlopen(base + "/llm/?profile=academic") as r:
            assert r.read().decode() == llm_guide("academic")
        for path, code in (("/llm?profile=nope", 400), ("/missing", 404)):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + path)
            assert e.value.code == code
    finally:
        srv.shutdown()
        srv.server_close()
