import threading

from sol_core.data.cache import SqliteCache


def test_ttl_expiry(tmp_path):
    t = [1000.0]
    c = SqliteCache(tmp_path / "c.db", clock=lambda: t[0])
    c.set("k", b"v", ttl_s=10)
    assert c.get("k") == b"v"
    t[0] = 1011.0
    assert c.get("k") is None


def test_missing_key(tmp_path):
    assert SqliteCache(tmp_path / "c.db").get("nope") is None


def test_counter(tmp_path):
    c = SqliteCache(tmp_path / "c.db")
    assert c.incr("x") == 1
    assert c.incr("x", 2) == 3
    assert c.get_counter("x") == 3 and c.get_counter("y") == 0


def test_json_roundtrip(tmp_path):
    c = SqliteCache(tmp_path / "c.db")
    c.set_json("j", {"a": [1, 2]}, ttl_s=60)
    assert c.get_json("j") == {"a": [1, 2]}


def test_concurrent_incr(tmp_path):
    c = SqliteCache(tmp_path / "c.db")
    threads = [threading.Thread(target=lambda: [c.incr("n") for _ in range(50)]) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert c.get_counter("n") == 200
