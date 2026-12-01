

def test_sessions_are_isolated(tmp_path):
    """Two browsers must never see or clear each other's documents."""
    from fastapi.testclient import TestClient
    from airgap.server import make_app

    app = make_app(str(tmp_path))
    a, b = TestClient(app), TestClient(app)
    a.get("/")
    b.get("/")

    r = a.post("/api/ingest", files={"file": ("returns.txt", b"the return window is 30 days")})
    assert r.status_code == 200
    assert "returns.txt" in a.get("/api/stats").json()["sources"]

    # session B sees none of A's documents
    assert b.get("/api/stats").json()["sources"] == []
    ans = b.post("/api/ask", json={"question": "what is the return window?"})
    assert ans.status_code == 200
    assert "30 days" not in str(ans.json())

    # B ingests its own doc; clearing A must leave B intact
    b.post("/api/ingest", files={"file": ("shipping.txt", b"shipping takes 5 days")})
    a.post("/api/clear")
    assert a.get("/api/stats").json()["sources"] == []
    assert "shipping.txt" in b.get("/api/stats").json()["sources"]
