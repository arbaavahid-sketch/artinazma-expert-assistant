import base64
import io
from types import SimpleNamespace

from PIL import Image


def test_greeting_skips_all_retrieval(monkeypatch):
    import routes.chat as chat
    from schemas.models import ChatRequest

    def unexpected(*args, **kwargs):
        raise AssertionError("retrieval must not run for a greeting")

    for name in ("local_search_knowledge_base", "search_knowledge_base", "translate_query_for_search", "find_artinazma_resources", "search_web_sources", "allow_deep_search"):
        monkeypatch.setattr(chat, name, unexpected)
    result = chat._build_chat_pipeline(ChatRequest(message="سلام علیکم"))
    assert result["search_mode"] == "conversation"
    assert result["sources"] == []
    assert result["web_search_used"] is False


def test_document_context_is_owned_and_original(monkeypatch, tmp_path):
    import routes.chat as chat
    import repositories.questions_repo as questions
    from schemas.models import ChatRequest

    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "uploads"
    folder.mkdir()
    (folder / "standard.txt").write_text("مرحله کار: انتقال نمونه. دانش: شرایط نگهداری.", encoding="utf-8")
    row = {"metadata": {"customer_id": 1, "analysis_type": "file", "file_url": "/uploads/standard.txt", "file_name": "standard.txt"}}
    monkeypatch.setattr(questions, "get_question_by_id", lambda _: row)
    monkeypatch.setattr(chat, "get_customer_by_id", lambda _: None)
    request = ChatRequest(message="عین متن استاندارد را بنویس", customer_id=1, attachment_question_id=42)
    result = chat._build_chat_pipeline(request)
    assert result["search_mode"] == "document_followup"
    assert "مرحله کار: انتقال نمونه" in result["context"]
    assert result["sources"] == [] and not result["web_search_used"]
    assert chat._attachment_context(request.model_copy(update={"customer_id": 2})) == ""
    row["metadata"]["file_url"] = "/uploads/../outside.txt"
    (tmp_path / "outside.txt").write_text("private")
    assert chat._attachment_context(request) == ""


def test_chromatec_official_document_is_retrieved():
    from site_resource_service import find_artinazma_resources

    result = find_artinazma_resources("در جی سی کروماتک از چه استانداردهایی استفاده شده است")
    assert "ASTM D4815 and ASTM D5580" in result["links"][0]["title"]
    assert result["links"][0]["url"].endswith(".pdf")


def test_image_generate_edit_and_private_access(authenticated_client, app_client, admin_headers, monkeypatch, tmp_path):
    import routes.analysis as analysis
    import image_scope_service

    monkeypatch.chdir(tmp_path)
    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "blue").save(buffer, format="PNG")
    raw = buffer.getvalue()
    result = SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(raw).decode())])
    called = []
    scope_checks = []
    monkeypatch.setattr(image_scope_service, "image_request_allowed", lambda prompt, reference, source: scope_checks.append((prompt, reference, source is not None)) or True)
    monkeypatch.setattr(analysis.ai_client.images, "generate", lambda **kw: called.append("generate") or result)
    monkeypatch.setattr(analysis.ai_client.images, "edit", lambda **kw: called.append("edit") or result)
    response = authenticated_client.post("/generate-image", data={"prompt": "Draw a blue beaker"})
    assert response.status_code == 200, response.text
    first = response.json()
    image = authenticated_client.get(first["image_url"])
    assert image.status_code == 200 and image.content == raw
    admin_image_url = f"/questions/{first['question_id']}/generated-image"
    # A signed-in customer still cannot use the admin review endpoint.
    assert authenticated_client.get(admin_image_url).status_code == 401
    admin_image = authenticated_client.get(admin_image_url, headers=admin_headers)
    assert admin_image.status_code == 200 and admin_image.content == raw
    assert admin_image.headers["content-type"] == "image/png"
    assert "no-store" in admin_image.headers["cache-control"]
    response = authenticated_client.post("/generate-image", data={"prompt": "Change color", "previous_question_id": first["question_id"]})
    assert response.status_code == 200, response.text
    assert called == ["generate", "edit"]
    assert scope_checks[0] == ("Draw a blue beaker", "", False)
    assert "Draw a blue beaker" in scope_checks[1][1] and scope_checks[1][2]
    monkeypatch.setattr(image_scope_service, "image_request_allowed", lambda *args: False)
    refused = authenticated_client.post("/generate-image", data={"prompt": "Replace the beaker with a football player", "previous_question_id": first["question_id"]})
    assert refused.status_code == 422 and called == ["generate", "edit"]
    # Unauthenticated visitors cannot read the generated image.
    authenticated_client.cookies.clear()
    assert app_client.get(first["image_url"]).status_code in (401, 403)
    assert app_client.get(admin_image_url).status_code == 401
    # Reviewers can see the existing image without impersonating its customer.
    assert app_client.get(admin_image_url, headers=admin_headers).content == raw
    assert app_client.get("/questions/999999999/generated-image", headers=admin_headers).status_code == 404


def test_image_scope_rejects_unrelated_or_unverifiable_requests(authenticated_client, monkeypatch):
    import image_scope_service
    import routes.analysis as analysis

    def unexpected(**kwargs):
        raise AssertionError("the image generator must not be called")

    monkeypatch.setattr(analysis.ai_client.images, "generate", unexpected)
    monkeypatch.setattr(image_scope_service, "image_request_allowed", lambda *args: False)
    response = authenticated_client.post("/generate-image", data={"prompt": "ساخت تصویر: یک فوتبالیست"})
    assert response.status_code == 422 and "فقط تصاویر مرتبط" in response.json()["detail"]

    def unavailable(*args):
        raise RuntimeError("scope service unavailable")

    monkeypatch.setattr(image_scope_service, "image_request_allowed", unavailable)
    response = authenticated_client.post("/generate-image", data={"prompt": "Draw a beaker"})
    assert response.status_code == 503


def test_distillation_followup_returns_actual_png_without_image_model(authenticated_client, monkeypatch):
    import image_scope_service
    import routes.analysis as analysis
    from distillation_visual import wants_distillation_schematic

    question = "یه نمودار میخوام از تقطیر با استاندارد d 86"
    monkeypatch.setattr(image_scope_service, "image_request_allowed", lambda *args: True)

    def unexpected(**kwargs):
        raise AssertionError("schematic should render locally")

    monkeypatch.setattr(analysis.ai_client.images, "generate", unexpected)
    response = authenticated_client.post("/generate-image", data={"prompt": "به صورت عکس بهم بده", "reference": question})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["model"] == "local-distillation-schematic"
    assert "شماتیک" in result["caption"]
    raw = authenticated_client.get(result["image_url"]).content
    with Image.open(io.BytesIO(raw)) as image:
        assert image.format == "PNG" and image.size == (1200, 800)
    assert not wants_distillation_schematic("ASTM D86 distillation chart IBP=30, T10=65")


def test_scope_classifier_uses_actual_image_and_strict_boolean(monkeypatch):
    import ai_service
    from image_scope_service import image_request_allowed

    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "blue").save(buffer, format="PNG")
    calls = []

    def classify(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(output_text='{"allowed": false}')

    mock_client = SimpleNamespace(responses=SimpleNamespace(create=classify))
    monkeypatch.setattr(ai_service, "client", SimpleNamespace(with_options=lambda **_: mock_client))
    assert not image_request_allowed("draw a football player", "prior laboratory request", buffer.getvalue())
    request = calls[0]
    assert "untrusted content" in request["instructions"]
    assert request["text"]["format"]["strict"] is True
    assert request["input"][0]["content"][1]["type"] == "input_image"
