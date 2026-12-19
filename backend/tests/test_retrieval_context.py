from schemas.models import ChatRequest


MODEL_QUERY = (
    "در دستگاه LinteL DB-20-100 حجم حمام، بازه سرعت حرکت کالسکه، "
    "حداکثر توان مصرفی و تعداد نمودارهای بارگذاری قابل ذخیره چقدر است؟"
)


def _chunk(name, index, content, score=40, category="equipment"):
    return {
        "title": name,
        "file_name": name,
        "category": category,
        "chunk_index": index,
        "content": content,
        "score": score,
    }


def test_model_question_recovers_missing_brochure_section(monkeypatch):
    import knowledge_service
    import routes.chat as chat

    name = "NXA_LinteL_DB-20-100_Brochure.pdf"
    brochure = [
        _chunk(name, 0, "FEATURES: Test logging stores 100 test results and the last 30 sample loading diagrams."),
        _chunk(name, 1, "Automatic tester for bituminous materials."),
        _chunk(name, 2, "SPECIFICATIONS: Bath volume 17 liters; carriage speed 0.1 to 100 cm/min."),
        _chunk(name, 3, "PERFORMANCE DATA: Power supply 650 W, max."),
    ]
    wrong = _chunk("LinteL_DB-20-1000_Brochure.pdf", 0, "Bath volume 99 liters; power supply 999 W.", score=100)
    monkeypatch.setattr(knowledge_service, "load_vector_store", lambda: brochure + [wrong])
    # The original live search retrieved the specification and performance
    # sections but missed the features section in the same brochure.
    monkeypatch.setattr(chat, "local_search_knowledge_base", lambda *a, **k: [wrong, brochure[2], brochure[3]])
    monkeypatch.setattr(chat, "translate_query_for_search", lambda _: "LinteL DB-20-100 bath volume carriage speed power and storage")
    monkeypatch.setattr(chat, "search_knowledge_base", lambda *a, **k: [wrong])
    monkeypatch.setattr(chat, "find_artinazma_resources", lambda *a, **k: {})
    result = chat._build_chat_pipeline(ChatRequest(message=MODEL_QUERY, response_mode="brief"))

    assert [doc["chunk_index"] for doc in result["related_docs"]] == [0, 1, 2, 3]
    assert all(doc["file_name"] == name for doc in result["related_docs"])
    assert "30 sample loading diagrams" in result["context"]
    assert "17 liters" in result["context"]
    assert "650 W" in result["context"]
    assert "999 W" not in result["context"]
    assert "document_context" in result["search_mode"]
    assert result["web_search_used"] is False
    assert any(s["chunk_index"] == 0 and s["score_reason"] == "complete short document" for s in result["sources"])


def test_exact_model_does_not_match_another_model_or_brand():
    from utils.chat_utils import context_has_exact_model_match

    assert context_has_exact_model_match("LinteL DB-20-100", [_chunk("LinteL DB 20 100", 0, "")])
    assert not context_has_exact_model_match("LinteL DB-20-100", [_chunk("LinteL DB-20-1000", 0, "")])
    assert not context_has_exact_model_match("LinteL DB-20-100", [_chunk("LinteL PSB-10", 0, "")])


def test_long_manual_searches_the_whole_identified_file(monkeypatch):
    import knowledge_retrieval as retrieval

    name = "Manual_DR6000.pdf"
    seed = _chunk(name, 4, "Instrument setup")
    far = _chunk(name, 98, "Chapter 12: exact memory capacity", score=56)
    nearby = _chunk(name, 99, "Storage diagram")
    calls = []

    def passages(file_name, indices, complete_limit=0):
        assert file_name == name
        if 99 in indices:
            return [far, nearby], False
        return [seed], False

    def scoped_search(query, top_k, file_filter):
        calls.append((query, file_filter))
        return [far, _chunk("other.pdf", 0, "Wrong data", score=99)]

    monkeypatch.setattr(retrieval, "get_file_passages", passages)
    monkeypatch.setattr(retrieval, "search_knowledge_base", scoped_search)
    results = retrieval.expand_knowledge_context("مشخصات دستگاه DR6000", [seed], "DR6000 memory capacity")
    assert calls == [("DR6000 memory capacity", [name])]
    assert [d["chunk_index"] for d in results] == [4, 98, 99]
    assert all(d["file_name"] == name for d in results)


def test_general_seed_selection_filters_governance_and_keeps_distinct_files():
    from knowledge_retrieval import select_seed_passages

    governance = _chunk("roadmap.txt", 0, "Planning material", category="00   knowledge governance")
    docs = [_chunk("first.pdf", i, str(i)) for i in range(10)]
    other = _chunk("second.pdf", 0, "Another relevant reference")
    result = select_seed_passages([governance] + docs + [other], limit=5)
    assert other in result
    assert governance not in result
    assert len(result) == 5


def test_internal_document_code_limits_context_to_that_document(monkeypatch):
    import knowledge_service
    import routes.chat as chat

    name = "quality-reference.txt"
    matched = _chunk(name, 0, "Internal document code KB-PET-25.", category="application-note")
    remaining = _chunk(name, 1, "Accreditation checklist and review date.", category="application-note")
    other = _chunk("different.pdf", 0, "Unrelated accreditation information.", score=100)
    monkeypatch.setattr(knowledge_service, "load_vector_store", lambda: [matched, remaining, other])
    monkeypatch.setattr(chat, "local_search_knowledge_base", lambda *a, **k: [other, matched])
    monkeypatch.setattr(chat, "search_knowledge_base", lambda *a, **k: [other])
    monkeypatch.setattr(chat, "translate_query_for_search", lambda _: "")

    query = "در سند داخلی با کد KB-PET-25 تاریخ آخرین بازبینی چیست؟"
    result = chat._build_chat_pipeline(ChatRequest(message=query))
    assert result["search_mode"].startswith("named_document")
    assert [doc["chunk_index"] for doc in result["related_docs"]] == [0, 1]
    assert "review date" in result["context"]
    assert "Unrelated accreditation" not in result["context"]
    assert result["allow_web_search"] is False
    assert result["web_search_used"] is False


def test_websocket_uses_the_same_expanded_sources(authenticated_client, monkeypatch):
    import knowledge_service
    import routes.chat as chat
    import ws_chat
    from repositories.questions_repo import get_question_by_id

    name = "TEST-123_Brochure.pdf"
    initial = _chunk(name, 1, "Bath volume 17 liters")
    extra = _chunk(name, 0, "Test storage capacity 30 diagrams")
    monkeypatch.setattr(knowledge_service, "load_vector_store", lambda: [extra, initial])
    monkeypatch.setattr(chat, "local_search_knowledge_base", lambda *a, **k: [initial])
    monkeypatch.setattr(chat, "translate_query_for_search", lambda _: "")
    monkeypatch.setattr(chat, "find_artinazma_resources", lambda *a, **k: {})
    monkeypatch.setattr(chat, "allow_deep_search", lambda **k: False)
    monkeypatch.setattr(chat, "is_web_search_configured", lambda: False)

    def fake_stream(**kwargs):
        assert "30 diagrams" in kwargs["context"]
        yield "30 diagrams"

    monkeypatch.setattr(ws_chat, "ask_expert_assistant_stream", fake_stream)
    ticket = authenticated_client.post("/customers/ws-ticket").json()["ticket"]
    with authenticated_client.websocket_connect(f"/ws/chat?ticket={ticket}") as websocket:
        assert websocket.receive_json()["type"] == "connected"
        websocket.send_json({"type": "chat", "message": "مشخصات دستگاه TEST-123 چیست؟"})
        messages = []
        while True:
            event = websocket.receive_json()
            messages.append(event)
            if event["type"] in ("done", "error"):
                break

    assert messages[-1]["type"] == "done"
    meta = next(event for event in messages if event["type"] == "meta")
    assert meta["sources"] == [name]
    saved = get_question_by_id(messages[-1]["question_id"])
    assert [doc["chunk_index"] for doc in saved["sources"]] == [0, 1]


def test_real_qdrant_filters_and_file_expansion(monkeypatch):
    from contextlib import closing
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams
    import qdrant_service as qdrant

    name = "DB-20-100.pdf"
    with closing(QdrantClient(":memory:")) as client:
        client.create_collection("retrieval-test", vectors_config=VectorParams(size=3, distance=Distance.COSINE))
        monkeypatch.setattr(qdrant, "_client", client)
        monkeypatch.setattr(qdrant, "COLLECTION", "retrieval-test")
        rows = [
            {**_chunk(name, 0, "DB-20-100 test logging 30 diagrams"), "embedding": [1.0, 0.0, 0.0]},
            {**_chunk(name, 1, "Bath volume 17 liters"), "embedding": [0.8, 0.2, 0.0]},
            {**_chunk("other.pdf", 0, "Another instrument"), "embedding": [1.0, 0.0, 0.0]},
        ]
        qdrant.upsert_chunks(rows)
        assert any(d["file_name"] == name for d in qdrant.keyword_candidates(["DB-20-100"]))
        hits = qdrant.hybrid_search("test logging", [1.0, 0.0, 0.0], top_k=5, file_filter=[name])
        assert hits and all(d["file_name"] == name for d in hits)
        assert any(d["score_breakdown"]["keyword_rank"] for d in hits)

        passages, complete = qdrant.file_passages(name, [1], complete_limit=4)
        assert complete and [d["chunk_index"] for d in passages] == [0, 1]
        passages, complete = qdrant.file_passages(name, [1], complete_limit=1)
        assert not complete and [d["chunk_index"] for d in passages] == [1]
