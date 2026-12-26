import json
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest

import astm_link_service as astm
import standard_customer_access as access


@pytest.fixture
def registry(tmp_path, monkeypatch):
    path = tmp_path / "approved_standard_downloads.json"
    monkeypatch.setattr(astm, "_APPROVED_DOWNLOADS", path)
    monkeypatch.setattr(astm, "_INVENTORY_DOWNLOADS", tmp_path / "astm_inventory_downloads.json")
    monkeypatch.setattr(astm, "verify_astm_code", lambda code: True)
    monkeypatch.setattr(access, "verified_google_email", lambda customer_id: "verified@example.com")
    monkeypatch.setattr(access, "grant_standard_viewer", lambda *args: True)
    return path


def _entry(file_id):
    return {
        "distribution": "customer_download",
        "drive_file_id": file_id,
        "license_reference": "Synthetic test permission",
    }


def _write(path, entries):
    path.write_text(json.dumps(entries), encoding="utf-8")


@pytest.mark.parametrize("request_text", [
    "استاندارد ASTM D1945 را نیاز داشتم",
    "دانلود ASTM D ۱۹۴۵ – ۱۴",
    "لینک ASTM D1945-2014",
    "PDF استاندارد D1945 ویرایش ۲۰۱۴",
])
def test_approved_edition_link(registry, request_text):
    _write(registry, {"D1945-14": _entry("test_pdf_2014")})
    tail = astm.astm_link_tail(request_text, "", customer_id=1)
    assert "[دانلود PDF استاندارد ASTM D1945-14]" in tail
    assert "https://drive.google.com/uc?export=download&id=test_pdf_2014)" in tail
    assert "https://store.astm.org/standards/d1945)" in tail


def test_official_link_already_in_answer_is_not_repeated(registry):
    _write(registry, {"D1945-14": _entry("test_pdf")})
    official = astm.official_astm_url("D1945")
    answer = f"[صفحهٔ رسمی ASTM]({official})"
    tail = astm.astm_link_tail("دانلود ASTM D1945", answer, customer_id=1)
    assert "id=test_pdf" in tail
    assert official not in tail


@pytest.mark.parametrize("request_text", [
    "لینک دانلود ASTM D1945-25",
    "دانلود ASTM D1945-14 (2019)",
    "دانلود ASTM D1945-14R19",
    "دانلود ASTM D1945 نسخه ۲۰۲۵",
    "دانلود ASTM D1945 نسخهٔ ۲۰۲۵",
    "دانلود ASTM D1945 (2025)",
    "دانلود آخرین نسخه ASTM D1945",
])
def test_no_substitution_for_requested_edition(registry, request_text):
    _write(registry, {"D1945-14": _entry("test_pdf_2014")})
    tail = astm.astm_link_tail(request_text, "")
    assert "drive.google.com" not in tail
    assert "https://store.astm.org/standards/d1945" in tail


def test_reapproved_edition_and_followup(registry):
    _write(registry, {
        "D1945-14": _entry("test_pdf_2014"),
        "D1945-14(2019)": _entry("test_pdf_reapproved"),
    })
    tail = astm.astm_link_tail("لینک دانلودش", "", "استاندارد ASTM D1945-14R19 چیست؟", customer_id=1)
    assert "id=test_pdf_reapproved" in tail
    assert "id=test_pdf_2014" not in tail
    assert "id=test_pdf_reapproved" not in astm.remove_standard_download_links(tail)


@pytest.mark.parametrize("fields", [
    {"distribution": "internal"},
    {"license_reference": ""},
    {"expires_on": "2000-01-01"},
    {"expires_on": None},
    {"drive_file_id": "pdf&extra=not-allowed"},
])
def test_ineligible_registry_entries_use_official_page(registry, fields):
    _write(registry, {"D1945-14": _entry("test_pdf") | fields})
    tail = astm.astm_link_tail("دانلود ASTM D1945", "")
    assert "drive.google.com" not in tail
    assert "https://store.astm.org/standards/d1945" in tail


def test_revoking_the_entry_takes_effect_on_next_answer(registry):
    _write(registry, {"D1945-14": _entry("test_pdf")})
    assert "id=test_pdf" in astm.astm_link_tail("دانلود ASTM D1945", "", customer_id=1)
    registry.unlink()
    assert "drive.google.com" not in astm.astm_link_tail("دانلود ASTM D1945", "")


def test_admin_imports_existing_drive_inventory_in_one_batch(app_client, admin_headers, registry):
    endpoint = "/admin/knowledge/standard-downloads/import"
    payload = {
        "csv": (
            "\ufeffprimary_astm_code,edition_year,edition_suffix,reapproval_year,reapproval_suffix,drive_id\n"
            "D1945,2014,,2019,,synthetic_drive_pdf_1\n"
            "D445,2024,a,,,synthetic_drive_pdf_2\n"
        ),
        "shared_license_reference": "Synthetic batch permission",
        "confirmed_customer_distribution": True,
    }
    assert app_client.post(endpoint, json=payload).status_code == 401
    unconfirmed = payload | {"confirmed_customer_distribution": False}
    assert app_client.post(endpoint, json=unconfirmed, headers=admin_headers).status_code == 422
    assert not registry.exists()

    template = app_client.get("/admin/knowledge/standard-downloads/template", headers=admin_headers)
    assert template.content.decode("utf-8-sig").strip() == "designation,drive_file,license_reference,expires_on"
    assert app_client.post(endpoint, json=payload, headers=admin_headers).json() == {
        "added": 2, "unchanged": 0, "registered": 2,
    }
    assert app_client.post(endpoint, json=payload, headers=admin_headers).json() == {
        "added": 0, "unchanged": 2, "registered": 2,
    }
    tail = astm.astm_link_tail("دانلود ASTM D1945-14(2019)", "", customer_id=1)
    assert "id=synthetic_drive_pdf_1" in tail
    assert "store.astm.org/standards/d1945" in tail


def test_import_rejects_bad_rows_and_conflicts_without_partial_writes(app_client, admin_headers, registry):
    endpoint = "/admin/knowledge/standard-downloads/import"
    original = {"D1945-14": _entry("registered_pdf")}
    _write(registry, original)
    header = "designation,drive_file,license_reference,expires_on\n"
    valid = "ASTM D445-24a,https://drive.google.com/file/d/synthetic_pdf/view,Approval,\n"
    payload = {"confirmed_customer_distribution": True}
    for rejected_row in (
        "D86-24,https://drive.google.com/drive/folders/synthetic_folder,Approval,\n",
        "D1945-14,different_pdf,Approval,\n",
        "D86-24,different_pdf,,\n",
        "D86-24,different_pdf,Approval,2000-01-01\n",
        "D86-24,synthetic_pdf,Approval,\n",
    ):
        response = app_client.post(
            endpoint, json=payload | {"csv": header + valid + rejected_row}, headers=admin_headers,
        )
        assert response.status_code == 422
        assert response.json()["detail"]["row"] == 3
        assert json.loads(registry.read_text(encoding="utf-8")) == original

    response = app_client.post(endpoint, json=payload | {"csv": header + valid}, headers=admin_headers)
    assert response.json() == {"added": 1, "unchanged": 0, "registered": 2}
    assert json.loads(registry.read_text(encoding="utf-8"))["D445-24a"] == _entry("synthetic_pdf") | {
        "license_reference": "Approval",
    }


def test_chat_endpoints_return_the_exact_approved_designation(authenticated_client, monkeypatch, registry):
    import routes.chat as chat
    import ws_chat

    _write(registry, {"D1945-14": _entry("test_pdf")})
    model_text = "نسخهٔ ASTM D1945-99 برای آنالیز گاز طبیعی است."
    for name in ("local_search_knowledge_base", "search_knowledge_base", "search_web_sources"):
        monkeypatch.setattr(chat, name, lambda *args, **kwargs: [])
    monkeypatch.setattr(chat, "translate_query_for_search", lambda _: "")
    monkeypatch.setattr(chat, "find_artinazma_resources", lambda *args, **kwargs: {})
    monkeypatch.setattr(chat, "ask_expert_assistant", lambda **kwargs: model_text)
    monkeypatch.setattr(chat, "ask_expert_assistant_stream", lambda **kwargs: iter([model_text]))
    monkeypatch.setattr(ws_chat, "ask_expert_assistant_stream", lambda **kwargs: iter([model_text]))
    body = {"message": "استاندارد ASTM D1945 را نیاز داشتم"}
    answer = authenticated_client.post("/chat", json=body).json()["answer"]
    response = authenticated_client.post("/chat/stream", json=body)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert "".join(event["text"] for event in events if event["type"] == "chunk") == answer
    assert "D1945-99" not in answer
    assert "[دانلود PDF استاندارد ASTM D1945-14]" in answer
    assert "https://store.astm.org/standards/d1945)" in answer

    ticket = authenticated_client.post("/customers/ws-ticket").json()["ticket"]
    with authenticated_client.websocket_connect(f"/ws/chat?ticket={ticket}") as websocket:
        assert websocket.receive_json()["type"] == "connected"
        websocket.send_json({"type": "chat", **body})
        chunks = []
        while True:
            event = websocket.receive_json()
            assert event["type"] != "error", event
            if event["type"] == "chunk":
                chunks.append(event["text"])
            if event["type"] == "done":
                assert "".join(chunks) == answer
                break


def test_plain_d86_request_shows_available_editions_without_ai(authenticated_client, monkeypatch, registry):
    import routes.chat as chat

    _write(registry, {
        "D86-15": _entry("test_pdf_15"),
        "D86-17": _entry("test_pdf_17"),
    })
    for name in ("local_search_knowledge_base", "search_knowledge_base", "search_web_sources"):
        monkeypatch.setattr(chat, name, lambda *args, **kwargs: [])
    monkeypatch.setattr(chat, "translate_query_for_search", lambda _: "")
    monkeypatch.setattr(chat, "find_artinazma_resources", lambda *args, **kwargs: {})
    model = MagicMock(side_effect=AssertionError("Direct file requests do not need an AI answer"))
    monkeypatch.setattr(chat, "ask_expert_assistant", model)
    monkeypatch.setattr(chat, "ask_expert_assistant_stream", model)

    body = {"message": "استاندارد D86 رو میخوام"}
    response = authenticated_client.post("/chat/stream", json=body)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    answer = "".join(event["text"] for event in events if event["type"] == "chunk")
    assert answer.startswith("ویرایش‌های موجود")
    assert "`D86-15`" in answer and "`D86-17`" in answer
    assert "store.astm.org/standards/d86" in answer
    assert "drive.google.com" not in answer
    model.assert_not_called()
    assert not astm.is_direct_astm_source_request("روش آزمون ASTM D86 را توضیح بده")

    selection = {
        "message": "ASTM D86-17",
        "history": [
            {"role": "user", "content": body["message"]},
            {"role": "assistant", "content": answer},
            {"role": "user", "content": "ASTM D86-17"},
            {"role": "assistant", "content": "اطلاعات فنی نسخهٔ ۲۰۱۷"},
        ],
    }
    response = authenticated_client.post("/chat/stream", json=selection)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    selected = "".join(event["text"] for event in events if event["type"] == "chunk")
    assert "id=test_pdf_17" in selected and "id=test_pdf_15" not in selected
    assert "store.astm.org/standards/d86" in selected
    model.assert_not_called()
    assert astm.is_direct_astm_source_request("ASTM D86-17")
    assert astm.is_direct_astm_source_request("D 86 - 17")
    assert not astm.is_direct_astm_source_request("C10-40")
    assert not astm.is_direct_astm_source_request("ASTM D86-17 چیست؟")


def test_guest_unverified_and_ambiguous_requests_never_share(registry, monkeypatch):
    share = MagicMock(return_value=True)
    monkeypatch.setattr(access, "grant_standard_viewer", share)
    _write(registry, {
        "D1945-14": _entry("restricted_pdf_14") | {"distribution": "public_download"},
        "D1945-25": _entry("restricted_pdf_25"),
    })
    message = "دانلود ASTM D1945-14 برای other@gmail.com"
    assert "drive.google.com" not in astm.astm_link_tail(message, "")
    assert "drive.google.com" not in astm.astm_link_tail("دانلود ASTM D1945", "", customer_id=1)
    monkeypatch.setattr(access, "verified_google_email", lambda _: "")
    assert "standard-download-account?edition=D1945-14" in astm.astm_link_tail(message, "", customer_id=1)
    share.assert_not_called()
    monkeypatch.setattr(access, "verified_google_email", lambda _: "verified@gmail.com")
    assert "restricted_pdf_14" in astm.astm_link_tail(message, "", customer_id=1)
    share.assert_called_once_with("restricted_pdf_14", "verified@gmail.com", None)


def test_astm_inventory_uses_only_exact_private_file_and_checksum(registry, monkeypatch):
    grant = MagicMock(return_value=True)
    monkeypatch.setattr(access, "grant_standard_viewer", grant)
    checksum = "a" * 32
    _write(astm._INVENTORY_DOWNLOADS, {
        "D1945-14": {
            "distribution": "astm_inventory", "drive_file_id": "inventory_pdf", "md5_checksum": checksum,
        },
    })
    assert "inventory_pdf" not in astm.astm_link_tail("دانلود ASTM D1945-25", "", customer_id=1)
    grant.assert_not_called()
    tail = astm.astm_link_tail("دانلود ASTM D1945-14", "", customer_id=1)
    assert "inventory_pdf" in tail and "store.astm.org/standards/d1945" in tail
    grant.assert_called_once_with("inventory_pdf", "verified@example.com", None, expected_md5=checksum)


def test_drive_grants_only_named_viewer_and_reuses_permission(tmp_path, monkeypatch):
    monkeypatch.setattr(astm, "_APPROVED_DOWNLOADS", tmp_path / "registry.json")
    monkeypatch.setenv("STANDARD_DRIVE_SHARING_ACCOUNT_FILE", "unused-test.json")
    drive = MagicMock()
    monkeypatch.setattr(access, "_sharing_drive", lambda: drive)
    metadata = drive.files.return_value.get.return_value.execute
    metadata.return_value = {"mimeType": "application/vnd.google-apps.folder"}
    permissions = drive.permissions.return_value
    assert not access.grant_standard_viewer("test_file", "verified@gmail.com", None)
    metadata.return_value = {"mimeType": "application/pdf"}
    listed = permissions.list.return_value.execute
    listed.return_value = {"permissions": [{"type": "anyone", "role": "reader"}]}
    assert not access.grant_standard_viewer("test_file", "verified@gmail.com", None)
    permissions.create.assert_not_called()
    listed.return_value = {"permissions": []}
    permissions.create.return_value.execute.return_value = {"id": "p1", "role": "reader", "type": "user"}
    assert access.grant_standard_viewer("test_file", "verified@gmail.com", None)
    assert permissions.create.call_args.kwargs["fileId"] == "test_file"
    assert permissions.create.call_args.kwargs["body"] == {
        "type": "user", "role": "reader", "emailAddress": "verified@gmail.com",
    }
    assert permissions.create.call_args.kwargs["sendNotificationEmail"] is False
    listed.return_value = {
        "permissions": [{"type": "user", "role": "reader", "emailAddress": "verified@gmail.com"}],
    }
    assert access.grant_standard_viewer("test_file", "verified@gmail.com", None)
    assert permissions.create.call_count == 1
    for role in ("owner", "writer"):
        listed.return_value = {
            "permissions": [{"type": "user", "role": role, "emailAddress": "verified@gmail.com"}],
        }
        assert access.grant_standard_viewer("test_file", "verified@gmail.com", None)
    assert permissions.create.call_count == 1
    permissions.update.assert_not_called()


def test_google_oauth_resumes_exact_edition_after_matching_state(authenticated_client, monkeypatch, registry):
    from routes import customers

    monkeypatch.setattr(customers, "google_account_configuration", lambda: (
        "test-client", "test-secret", "http://testserver/customers/standard-google/callback",
    ))
    verify = MagicMock(return_value=True)
    monkeypatch.setattr(customers, "verify_google_account", verify)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    auth = "/customers/standard-google"
    grant = MagicMock(return_value=True)
    monkeypatch.setattr(access, "grant_standard_viewer", grant)
    _write(registry, {"D86-17": _entry("test_pdf_17"), "D86-15": _entry("test_pdf_15")})
    assert authenticated_client.post(f"{auth}/start").status_code == 200
    bad = authenticated_client.get(f"{auth}/callback?code=example&state=bad", follow_redirects=False)
    assert bad.headers["location"].endswith("status=failed")
    verify.assert_not_called()
    start = authenticated_client.post(f"{auth}/start", params={"edition": "ASTM D86-17"})
    values = parse_qs(urlsplit(start.json()["authorization_url"]).query)
    ok = authenticated_client.get(
        f"{auth}/callback", params={"state": values["state"][0], "code": "example"}, follow_redirects=False,
    )
    result = parse_qs(urlsplit(ok.headers["location"]).query)
    assert result == {"status": ["connected"], "edition": ["D86-17"]}
    assert verify.call_args.args[1:] == ("example", values["nonce"][0])
    grant.assert_not_called()
    download = authenticated_client.post(f"{auth}/download", params={"edition": result["edition"][0]})
    assert download.json() == {
        "designation": "D86-17",
        "download_url": "https://drive.google.com/uc?export=download&id=test_pdf_17",
        "official_url": "https://store.astm.org/standards/d86",
    }
    grant.assert_called_once_with("test_pdf_17", "verified@example.com", None)
    monkeypatch.setattr(access, "verified_google_email", lambda _: "")
    assert authenticated_client.post(f"{auth}/download", params={"edition": "D86-15"}).status_code == 403
    grant.assert_called_once()


def test_google_email_requires_provider_proof_and_matches_customer(monkeypatch):
    monkeypatch.setattr(access, "google_account_configuration", lambda: ("client", "secret", "redirect"))
    monkeypatch.setattr(access, "_approved_customer_email", lambda _: "owner@gmail.com")
    response = MagicMock()
    response.json.return_value = {"id_token": "test-token"}
    monkeypatch.setattr(access.requests, "post", lambda *args, **kwargs: response)
    claims = {"email": "other@gmail.com", "email_verified": True, "nonce": "nonce"}
    monkeypatch.setattr(access.id_token, "verify_oauth2_token", lambda *args: claims)
    store = MagicMock()
    monkeypatch.setattr(access, "set_setting", store)
    assert not access.verify_google_account(1, "code", "nonce")
    claims["email"] = "owner@gmail.com"
    assert not access.verify_google_account(1, "code", "wrong")
    store.assert_not_called()
    assert access.verify_google_account(1, "code", "nonce")
    store.assert_called_once_with("standard_google_email:1", "owner@gmail.com")
