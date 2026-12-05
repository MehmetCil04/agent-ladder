import json
import socket

import httpx
import pytest

from ajan import tools as t
from ajan.agent import execute
from ajan.report import Report, Source


def make_ctx(root, handler=lambda r: httpx.Response(200, json={"ok": 1}), approve=lambda url: False):
    return t.ToolContext(root, approve, httpx.Client(transport=httpx.MockTransport(handler)), {"api.test"})


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "kok"
    (base / "src").mkdir(parents=True)
    (base / "src" / "a.py").write_text("x = 1\n# TODO: düzelt\n", encoding="utf-8")
    (base / "notlar.md").write_text("merhaba\n", encoding="utf-8")
    (base / ".env").write_text("KEY=TODO\n")
    (base / "resim.bin").write_bytes(b"\0\1TODO")
    (tmp_path / "disari.txt").write_text("gizli")
    (base / "link.txt").symlink_to(tmp_path / "disari.txt")
    return base


@pytest.fixture
def public_dns(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("8.8.8.8", 443))])


def test_search_finds_only_readable_text(root):
    ctx = make_ctx(root)
    r = execute(ctx, "search_text", {"query": "todo"})["result"]
    assert r["matches"] == [{"path": "src/a.py", "line": 2, "text": "# TODO: düzelt"}]
    assert "src/a.py" in ctx.seen


def test_list_skips_symlinks(root):
    r = execute(make_ctx(root), "list_files", {})["result"]
    assert {f["path"] for f in r["files"] if "access" not in f} == {"notlar.md", "resim.bin", "src/a.py"}


@pytest.mark.parametrize("path", ["../disari.txt", "/etc/passwd", "link.txt", ".env", "src/../../disari.txt"])
def test_read_blocks_escape_and_secrets(root, path):
    assert "error" in execute(make_ctx(root), "read_file", {"path": path})


def test_blocked_paths_are_visible_but_not_their_content(root):
    (root / ".ssh").mkdir()
    (root / ".ssh" / "config").write_text("ic-bilgi")
    ctx = make_ctx(root)
    blocked = [{"path": ".env", "access": "engelli"}, {"path": ".ssh/", "access": "engelli"}]

    def entries(tool, key, **args):
        r = execute(ctx, tool, args)["result"]
        assert "KEY=" not in str(r) and "ic-bilgi" not in str(r) and ".ssh/config" not in str(r)
        return sorted((x for x in r.get(key, []) if "access" in x), key=lambda x: x["path"])

    assert entries("list_files", "files") == blocked
    assert entries("list_files", "files", pattern=".ENV") == blocked
    assert entries("list_files", "files", pattern="*.py") == blocked[1:]
    assert entries("search_text", "not_searched", query="key") == blocked
    assert entries("list_files", "files", directory="src") == []


def test_existing_and_missing_secrets_differ(root):
    ctx = make_ctx(root)
    assert "engellendi" in execute(ctx, "read_file", {"path": ".env"})["error"]
    assert "bulunamadı" in execute(ctx, "read_file", {"path": "credentials.json"})["error"]


def test_read_truncation_allows_continuing(root):
    r = execute(make_ctx(root), "read_file", {"path": "src/a.py", "max_lines": 1})["result"]
    assert r["content"] == "1: x = 1" and r["truncated"]
    r = execute(make_ctx(root), "read_file", {"path": "src/a.py", "start_line": 2})["result"]
    assert r["content"].startswith("2: ") and not r["truncated"]


def test_bad_args_become_messages(root):
    assert "limit" in execute(make_ctx(root), "list_files", {"limit": 9999})["error"]
    assert "yok" in execute(make_ctx(root), "rm_rf", {})["error"]


def test_fetch_ok_and_records_source(root, public_dns):
    ctx = make_ctx(root)
    assert execute(ctx, "fetch_api", {"url": "https://api.test/x", "fields": []})["result"]["body"] == '{"ok":1}'
    assert "https://api.test/x" in ctx.seen_urls


def test_long_field_does_not_hide_later_fields(root, public_dns):
    ctx = make_ctx(root, lambda r: httpx.Response(200, json={"description": "x" * 50_000, "version": "1.2"}))
    r = execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": []})["result"]
    assert '"version":"1.2"' in r["body"] and r["truncated"] and len(r["body"]) < 300


def test_big_list_is_outlined(root, public_dns):
    ctx = make_ctx(root, lambda r: httpx.Response(200, json=[{"n": i, "deep": {"a": {"b": 1}}} for i in range(500)]))
    r = execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": []})["result"]
    body = json.loads(r["body"])
    assert body[0] == {"n": 0, "deep": "{1 alan}"} and "497" in body[-1] and r["truncated"]


def test_fields_is_required(root):
    assert "fields" in execute(make_ctx(root), "fetch_api", {"url": "https://api.test/"})["error"]


@pytest.mark.parametrize("fields, expected", [
    (["info.version"], {"info.version": "1.2"}),
    (["items.name"], {"items.name": ["a", "b"]}),
    (["items.1.name"], {"items.1.name": "b"}),
    (["info.version", "yok.x"], {"info.version": "1.2", "_missing": ["yok.x"]}),
])
def test_fields_select_part_of_json(root, public_dns, fields, expected):
    data = {"info": {"version": "1.2", "description": "x" * 5000}, "items": [{"name": "a"}, {"name": "b"}]}
    ctx = make_ctx(root, lambda r: httpx.Response(200, json=data))
    r = execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": fields})["result"]
    assert json.loads(r["body"]) == expected and not r["truncated"]


def test_wrong_fields_give_a_hint_and_are_not_a_source(root, public_dns):
    ctx = make_ctx(root)
    out = execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": ["surum"]})
    assert "['ok']" in out["error"] and not ctx.seen_urls


def test_fields_on_non_json(root, public_dns):
    ctx = make_ctx(root, lambda r: httpx.Response(200, text="<html>"))
    assert "JSON" in execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": ["a"]})["error"]


@pytest.mark.parametrize("url", ["http://api.test/", "file:///etc/passwd", "https://u:p@api.test/",
                                 "https://api.test:8443/", "https://baska.test/", "https://api.test:abc/"])
def test_fetch_rejects(root, public_dns, url):
    assert "error" in execute(make_ctx(root), "fetch_api", {"url": url, "fields": []})


@pytest.mark.parametrize("ip", ["127.0.0.1", "192.168.1.1", "169.254.169.254", "::1"])
def test_fetch_blocks_private_network(root, monkeypatch, ip):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (ip, 443))])
    assert "Yerel" in execute(make_ctx(root), "fetch_api", {"url": "https://api.test/", "fields": []})["error"]


def test_fetch_does_not_follow_redirect(root, public_dns):
    ctx = make_ctx(root, lambda r: httpx.Response(302, headers={"location": "https://evil.test/"}))
    assert "Yönlendirme" in execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": []})["error"]


def test_approval_is_remembered(root, public_dns):
    asked = []
    ctx = make_ctx(root, approve=lambda url: asked.append(url) or True)
    for _ in range(2):
        assert "result" in execute(ctx, "fetch_api", {"url": "https://yeni.test/", "fields": []})
    assert len(asked) == 1


def submit(ctx, *sources):
    return execute(ctx, "submit_report", {"title": "t", "summary": "s", "limitations": [], "findings": [
        {"statement": "x", "sources": list(sources), "confidence": "yüksek"}]})


def test_report_with_invented_source_is_rejected(root):
    ctx = make_ctx(root)
    src = {"type": "dosya", "ref": "src/a.py", "lines": "1,2"}
    assert "reddedildi" in submit(ctx, src)["error"]
    execute(ctx, "read_file", {"path": "src/a.py"})
    assert "result" in submit(ctx, src)


def test_search_is_evidence_only_if_it_was_done(root):
    ctx = make_ctx(root)
    src = {"type": "arama", "ref": "Parola"}
    assert "reddedildi" in submit(ctx, src)["error"]
    execute(ctx, "search_text", {"query": "parola"})
    assert "result" in submit(ctx, src)


def test_listing_and_failed_read_are_search_evidence(root):
    ctx = make_ctx(root)
    folder, secret = {"type": "arama", "ref": "."}, {"type": "arama", "ref": "src/.env"}
    assert "error" in submit(ctx, folder) and "error" in submit(ctx, secret)
    execute(ctx, "list_files", {})
    execute(ctx, "read_file", {"path": "src/.env"})
    assert "result" in submit(ctx, folder)
    assert "result" in submit(ctx, secret)
    assert "error" in submit(ctx, {"type": "dosya", "ref": "src/.env"})


def test_evidence_types_are_not_interchangeable(root, public_dns):
    ctx = make_ctx(root)
    execute(ctx, "search_text", {"query": "yok.py"})
    execute(ctx, "fetch_api", {"url": "https://api.test/", "fields": []})
    for bad in ({"type": "dosya", "ref": "yok.py"}, {"type": "arama", "ref": "search_text"},
                {"type": "api", "ref": "yok.py"}, {"type": "dosya", "ref": "https://api.test/"},
                {"type": "api", "ref": "https://api.test/baska"}, {"type": "kafadan", "ref": "x"}):
        assert "error" in submit(ctx, bad), bad
    assert "result" in submit(ctx, {"type": "api", "ref": "https://api.test/"})


@pytest.mark.parametrize("text, label", [("a.py", "a.py"), ("a.py:12", "a.py:12"), ("v.csv:2,6-8", "v.csv:2,6-8"),
                                         ("https://api.test/x", "https://api.test/x")])
def test_plain_text_sources_still_work(text, label):
    assert Source.model_validate(text).label() == label


def test_schema_has_no_refs():
    s = t.json_schema(Report)
    assert "$" not in str(s)
    assert s["properties"]["title"]["type"] == "string"
    assert s["properties"]["findings"]["items"]["properties"]["confidence"]["enum"] == ["yüksek", "orta", "düşük"]
