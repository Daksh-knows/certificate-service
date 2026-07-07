"""API integration tests using FastAPI's TestClient."""

from __future__ import annotations

import base64


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "default" in body["templates"]


def test_generate_inline_and_verify(client):
    payload = {
        "template": "default",
        "delivery": "inline",
        "data": {
            "student_name": "Alice Johnson",
            "course": "Generative AI",
            "university": "Sandip University",
            "date_range": "13th April 2026 to 18th April 2026",
            "collaborator": "Sixladders",
        },
    }
    resp = client.post("/generate", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["delivery"] == "inline"
    assert body["pdf_base64"]
    assert base64.b64decode(body["pdf_base64"]).startswith(b"%PDF")

    cert_id = body["certificate_id"]
    v = client.get(f"/verify/{cert_id}")
    assert v.status_code == 200
    vbody = v.json()
    assert vbody["valid"] is True
    assert vbody["record"]["student_name"] == "Alice Johnson"

    # Test download endpoint
    d = client.get(f"/download/{cert_id}")
    assert d.status_code == 200
    assert d.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in d.headers["content-disposition"]
    assert d.content.startswith(b"%PDF")

    # Test delete endpoint
    del_resp = client.delete(f"/delete/{cert_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["success"] is True

    # Verify it is no longer available
    v2 = client.get(f"/verify/{cert_id}")
    assert v2.status_code == 200
    assert v2.json()["valid"] is False


def test_verify_unknown_id(client):
    v = client.get("/verify/DOESNOTEXIST")
    assert v.status_code == 200
    assert v.json()["valid"] is False


def test_download_unknown_id(client):
    d = client.get("/download/DOESNOTEXIST")
    assert d.status_code == 404
    assert d.json()["detail"] == "Certificate not found."


def test_delete_unknown_id(client):
    r = client.delete("/delete/DOESNOTEXIST")
    assert r.status_code == 404
    assert r.json()["detail"] == "Certificate not found."


def test_unknown_template_returns_400(client):
    payload = {
        "template": "nope",
        "data": {"student_name": "X", "course": "Y"},
    }
    resp = client.post("/generate", json=payload)
    assert resp.status_code == 400


def test_bulk_zip_inline(client):
    payload = {
        "template": "default",
        "delivery": "inline",
        "zip": True,
        "records": [
            {"data": {"student_name": "Alice", "course": "GenAI"}},
            {"data": {"student_name": "Bob", "course": "GenAI"}},
        ],
    }
    resp = client.post("/generate/bulk", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["count"] == 2
    assert body["zipped"] is True
    assert base64.b64decode(body["zip_base64"])[:2] == b"PK"  # ZIP magic
    assert len(body["items"]) == 2

    # Cleanup generated records
    for item in body["items"]:
        cid = item["certificate_id"]
        del_r = client.delete(f"/delete/{cid}")
        assert del_r.status_code == 200


def test_custom_vars_flow_through(client):
    payload = {
        "template": "workshop",
        "delivery": "inline",
        "data": {"student_name": "Carol", "course": "Kubernetes"},
        "custom_vars": {"organization": "Cloud Native Foundation"},
    }
    resp = client.post("/generate", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["pdf_base64"]

    # Cleanup generated record
    cid = body["certificate_id"]
    del_r = client.delete(f"/delete/{cid}")
    assert del_r.status_code == 200


def test_custom_background(client):
    # 1x1 PNG base64
    custom_bg = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
    payload = {
        "template": "default",
        "delivery": "inline",
        "data": {"student_name": "Dave", "course": "React"},
        "custom_background_base64": custom_bg,
    }
    resp = client.post("/generate", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["pdf_base64"]

    # Cleanup
    cid = body["certificate_id"]
    del_r = client.delete(f"/delete/{cid}")
    assert del_r.status_code == 200


def test_custom_background_invalid_base64(client):
    payload = {
        "template": "default",
        "delivery": "inline",
        "data": {"student_name": "Dave", "course": "React"},
        "custom_background_base64": "!!!INVALID_BASE64!!!",
    }
    resp = client.post("/generate", json=payload)
    assert resp.status_code == 400
    assert "Invalid base64 in custom background" in resp.json()["detail"]
