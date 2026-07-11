import store


def test_named_params_translated_for_postgres():
    sql = "WHERE (:repo IS NULL OR repo = :repo) AND reviewed_at >= :since"
    assert store._to_pg(sql) == (
        "WHERE (%(repo)s IS NULL OR repo = %(repo)s) AND reviewed_at >= %(since)s"
    )


def test_sqlite_store_does_not_translate(tmp_path):
    db = tmp_path / "t.db"
    s = store.connect(str(db))
    # A `:name` query must run as-is on SQLite (no translation applied).
    s.conn.execute("CREATE TABLE t (v TEXT)")
    s.conn.execute("INSERT INTO t (v) VALUES ('x')")
    row = s.execute("SELECT v FROM t WHERE v = :v", {"v": "x"}).fetchone()
    assert row["v"] == "x"
