"""Passage selection and document expansion for the chat knowledge base."""

import logging
import re
from collections import defaultdict

from knowledge_service import get_file_passages, search_knowledge_base
from utils.chat_utils import (
    _VECTOR_RELEVANT_THRESHOLD,
    context_has_exact_model_match,
    matches_model_identifier,
    model_identifiers,
    vector_relevance,
)

logger = logging.getLogger("artin_scheduler")

_MAX_CONTEXT_CHUNKS = 36
_SHORT_DOCUMENT_CHUNKS = 16


def is_answer_source(doc: dict) -> bool:
    category = re.sub(r"[^a-z0-9]+", " ", str(doc.get("category", "")).lower()).strip()
    return not category.startswith("00 knowledge governance")


def passage_key(doc: dict) -> tuple:
    return (
        doc.get("file_name", ""),
        doc.get("chunk_index", (doc.get("content") or "")[:80]),
    )


def unique_passages(docs: list[dict]) -> list[dict]:
    unique = {}
    for doc in docs:
        if is_answer_source(doc):
            unique.setdefault(passage_key(doc), doc)
    return list(unique.values())


def select_seed_passages(docs: list[dict], limit: int = 8) -> list[dict]:
    """Reserve room for sources from different files before repeated passages."""
    picked, remaining = [], []
    counts = defaultdict(int)
    for doc in unique_passages(docs):
        name = doc.get("file_name", "")
        if counts[name] < 3:
            picked.append(doc)
            counts[name] += 1
        else:
            remaining.append(doc)
    return (picked + remaining)[:limit]


def _named_model_match(identifiers: list[str], doc: dict) -> bool:
    name = f"{doc.get('title', '')} {doc.get('file_name', '')}"
    return any(matches_model_identifier(identifier, name) for identifier in identifiers)


def requested_document_identifiers(message: str) -> list[str]:
    """Recognize requests for a particular file or an internal document code."""
    filenames = re.findall(r"(?<![\w.-])[\w.-]+\.(?:pdf|txt|md)(?!\w)", message, re.I)
    if re.search(r"سند داخلی|راهنمای داخلی|کد سند|internal document|document code", message, re.I):
        codes = re.findall(r"\b(?:[A-Za-z]+[-_]){2,}\d+\b", message)
        if not codes:
            codes = model_identifiers(message)[:1]
        filenames.extend(codes)
    return list(dict.fromkeys(filenames))


def select_named_document_passages(identifiers: list[str], candidates: list[dict]) -> list[dict]:
    candidates = unique_passages(candidates)
    matches = [
        doc for doc in candidates
        if _named_model_match(identifiers, doc)
        or any(
            not identifier.lower().endswith((".pdf", ".txt", ".md"))
            and matches_model_identifier(identifier, doc.get("content", ""))
            for identifier in identifiers
        )
    ]
    files = {doc.get("file_name") for doc in matches}
    return select_seed_passages(matches + [doc for doc in candidates if doc.get("file_name") in files])


def select_model_passages(message: str, candidates: list[dict], limit: int = 8) -> list[dict]:
    """Keep actual model matches, preferring files dedicated to the requested model."""
    identifiers = model_identifiers(message)
    matches = [
        doc for doc in unique_passages(candidates)
        if context_has_exact_model_match(message, [doc])
    ]
    named = [doc for doc in matches if _named_model_match(identifiers, doc)]
    # Reserve one passage for each explicitly requested model when comparing models.
    reserved = []
    for identifier in identifiers:
        matching = next((doc for doc in named if _named_model_match([identifier], doc)), None)
        if matching is not None:
            reserved.append(matching)
    distinct_files = {}
    for doc in named:
        distinct_files.setdefault(doc.get("file_name"), doc)
    return select_seed_passages(reserved + list(distinct_files.values())[:3] + named + matches, limit)


def _neighbor_indices(docs: list[dict]) -> list[int]:
    indices = set()
    for doc in docs:
        index = doc.get("chunk_index")
        if isinstance(index, int):
            indices.update(range(max(0, index - 1), index + 2))
    return sorted(indices)


def _additional_passage(row: dict, reason: str) -> dict:
    return {
        "title": row.get("title", ""),
        "category": row.get("category", ""),
        "file_name": row.get("file_name", ""),
        "chunk_index": row.get("chunk_index", 0),
        "content": row.get("content", ""),
        "score": 0.0,
        "score_reason": reason,
        "score_breakdown": {"algorithm": "document_context"},
    }


def expand_knowledge_context(
    message: str, seeds: list[dict], english_query: str | None = None,
) -> list[dict]:
    """Complete short relevant files and recover missing sections from longer ones.

    The seed ranking determines which files are worth expanding. Never expand an
    unrelated file just because the user named another model in the same question.
    The budget keeps already-selected sources and bounds the data sent to the LLM.
    """
    seeds = unique_passages(seeds)
    if not seeds:
        return []

    groups = defaultdict(list)
    for doc in seeds:
        if doc.get("file_name") and isinstance(doc.get("chunk_index"), int):
            groups[doc["file_name"]].append(doc)
    identifiers = model_identifiers(message)
    named_files = [name for name, docs in groups.items() if _named_model_match(identifiers, docs[0])]
    requested_documents = requested_document_identifiers(message)
    explicit_files = [
        name for name, docs in groups.items()
        if requested_documents and select_named_document_passages(requested_documents, docs)
    ]
    named_files = list(dict.fromkeys(explicit_files + named_files))
    primary_files = list(dict.fromkeys(named_files + list(groups)))[:3]
    complete_passages = []
    adjacent_passages = []
    scoped = []
    long_named_files = []
    for position, name in enumerate(primary_files):
        anchors = groups[name]
        # A named brochure/standard can be used in full if short. General
        # queries get one small complete document and neighbors from others.
        complete_limit = _SHORT_DOCUMENT_CHUNKS if name in named_files else 6 if position == 0 else 0
        try:
            rows, complete = get_file_passages(name, _neighbor_indices(anchors), complete_limit)
        except Exception as exc:
            logger.warning("Unable to expand knowledge file %s: %s", name, exc)
            continue
        reason = "complete short document" if complete else "adjacent passage from selected document"
        destination = complete_passages if complete else adjacent_passages
        destination.extend(_additional_passage(row, reason) for row in rows)
        if name in named_files and not complete:
            long_named_files.append(name)

    # A scattered specification in a long manual can be far from the original
    # hits. Search within the verified file(s), using the translated question
    # for English technical documents, before adding their local surroundings.
    if long_named_files:
        try:
            scoped = search_knowledge_base(
                english_query or message, top_k=10, file_filter=long_named_files,
            )
            scoped = [
                doc for doc in scoped
                if doc.get("file_name") in long_named_files
                and vector_relevance(doc) >= _VECTOR_RELEVANT_THRESHOLD
            ]
            for name in long_named_files:
                anchors = [doc for doc in scoped if doc.get("file_name") == name]
                if not anchors:
                    continue
                rows, _ = get_file_passages(name, _neighbor_indices(anchors))
                adjacent_passages.extend(
                    _additional_passage(row, "adjacent passage from file-scoped search")
                    for row in rows
                )
        except Exception as exc:
            logger.warning("File-scoped knowledge search failed: %s", exc)

    # Keep passages from each file together, in original document order, while
    # preserving the ranking of the files themselves.
    expanded = unique_passages(seeds + complete_passages + scoped + adjacent_passages)[:_MAX_CONTEXT_CHUNKS]
    by_file = defaultdict(list)
    for doc in expanded:
        by_file[doc.get("file_name", "")].append(doc)
    return [
        doc for rows in by_file.values()
        for doc in sorted(rows, key=lambda row: row.get("chunk_index") or 0)
    ]
