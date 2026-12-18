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


def test_image_generate_edit_and_private_access(authenticated_client, app_client, monkeypatch, tmp_path):
    import routes.analysis as analysis

    monkeypatch.chdir(tmp_path)
    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "blue").save(buffer, format="PNG")
    raw = buffer.getvalue()
    result = SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(raw).decode())])
    called = []
    monkeypatch.setattr(analysis.ai_client.images, "generate", lambda **kw: called.append("generate") or result)
    monkeypatch.setattr(analysis.ai_client.images, "edit", lambda **kw: called.append("edit") or result)
    response = authenticated_client.post("/generate-image", data={"prompt": "Draw a blue beaker"})
    assert response.status_code == 200, response.text
    first = response.json()
    image = authenticated_client.get(first["image_url"])
    assert image.status_code == 200 and image.content == raw
    response = authenticated_client.post("/generate-image", data={"prompt": "Change color", "previous_question_id": first["question_id"]})
    assert response.status_code == 200, response.text
    assert called == ["generate", "edit"]
    # Unauthenticated visitors cannot read the generated image.
    authenticated_client.cookies.clear()
    assert app_client.get(first["image_url"]).status_code in (401, 403)
