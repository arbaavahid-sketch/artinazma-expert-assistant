"""
WebSocket chat endpoint for real-time streaming AI responses.
Supports: typing indicators, heartbeat, auto-reconnect, and session management.
"""
import json
import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from starlette.websockets import WebSocketState

from ai_service import ask_expert_assistant_stream
from db_service import (
    save_expert_question,
    save_user_memory,
    save_chat_message,
)
from schemas.models import ChatRequest
from auth_service import verify_access_token
from ws_ticket_service import consume_ticket

logger = logging.getLogger("artin_ws")

router = APIRouter()

_active_connections: dict[str, WebSocket] = {}


def _safe_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


async def _send_safe(ws: WebSocket, data: dict):
    try:
        if ws.client_state == WebSocketState.CONNECTED:
            await ws.send_text(_safe_json(data))
    except Exception:
        pass


async def _authenticate_ws(
    ws: WebSocket,
    ticket: Optional[str],
    token: Optional[str],
) -> Optional[dict]:
    """
    Authenticate a WebSocket connection.
    Preferred: one-time ticket -- keeps JWT out of server logs.
    Fallback:  raw JWT token -- kept for backwards-compat.
    """
    if ticket:
        return consume_ticket(ticket)
    if token:
        try:
            return verify_access_token(token)
        except Exception:
            return None
    return None


async def _heartbeat(ws: WebSocket, interval: int = 25):
    try:
        while ws.client_state == WebSocketState.CONNECTED:
            await asyncio.sleep(interval)
            await _send_safe(ws, {"type": "ping", "ts": asyncio.get_event_loop().time()})
    except Exception:
        pass


@router.websocket("/ws/chat")
async def websocket_chat(
    ws: WebSocket,
    ticket: Optional[str] = Query(None),
    token: Optional[str] = Query(None),
):
    await ws.accept()

    customer = await _authenticate_ws(ws, ticket, token)
    customer_id = str(customer.get("sub", customer.get("customer_id", ""))) if customer else None
    if not customer_id:
        await ws.close(code=1008, reason="Please log in.")
        return
    from db_service import get_customer_by_id
    account = get_customer_by_id(int(customer_id))
    if not account or account.get("is_blocked") or account.get("approval_status", "approved") != "approved":
        await ws.close(code=1008, reason="Account is unavailable.")
        return
    conn_id = f"ws_{id(ws)}"

    _active_connections[conn_id] = ws
    logger.info("WS connected: %s (customer: %s)", conn_id, customer_id or "anonymous")

    await _send_safe(ws, {
        "type": "connected",
        "customer_id": customer_id,
        "conn_id": conn_id,
    })

    heartbeat_task = asyncio.create_task(_heartbeat(ws))

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _send_safe(ws, {"type": "error", "message": "Invalid JSON"})
                continue

            msg_type = msg.get("type", "chat")

            if msg_type == "pong":
                continue
            if msg_type == "typing":
                continue
            if msg_type == "chat":
                await _handle_chat_message(ws, msg, customer_id)
                continue

            await _send_safe(ws, {"type": "error", "message": f"Unknown type: {msg_type}"})

    except WebSocketDisconnect:
        logger.info("WS disconnected: %s", conn_id)
    except Exception as e:
        logger.error("WS error: %s -- %s", conn_id, e)
    finally:
        heartbeat_task.cancel()
        _active_connections.pop(conn_id, None)


async def _handle_chat_message(ws: WebSocket, msg: dict, customer_id: Optional[str]):
    message = (msg.get("message") or "").strip()
    if not message:
        await _send_safe(ws, {"type": "error", "message": "Empty message"})
        return

    session_id = msg.get("session_id")
    history = msg.get("history") or []
    request_id = msg.get("request_id", "")

    await _send_safe(ws, {"type": "typing_start", "request_id": request_id})

    try:
        from astm_link_service import is_direct_astm_source_request
        from routes.chat import (
            _build_chat_pipeline, _build_chat_metadata, _chat_astm_link_tail,
            _direct_astm_answer,
        )

        body = ChatRequest(
            message=message, history=history,
            customer_id=int(customer_id) if customer_id else None,
            user_id=f"customer_{customer_id}" if customer_id else "anonymous",
        )
        direct_astm = is_direct_astm_source_request(message)
        pipeline = await asyncio.to_thread(
            _build_chat_pipeline, body, ws.client.host if ws.client else "", direct_astm=direct_astm,
        )
        detected_domain = pipeline["detected_domain"]
        if direct_astm:
            pipeline["search_mode"] = "standard_download"
        context = pipeline["context"]
        sources = pipeline["sources"]
        # Preserve the WebSocket protocol's filename list for existing clients.
        source_names = list(dict.fromkeys(source["file_name"] for source in sources))

        await _send_safe(ws, {
            "type": "meta",
            "request_id": request_id,
            "detected_domain": detected_domain,
            "sources": source_names,
            "resource_links": pipeline["resource_links"],
            "resource_images": pipeline["resource_images"],
            "search_mode": pipeline["search_mode"],
            "web_search_used": pipeline["web_search_used"],
            "question_intent": pipeline["question_intent"],
            "question_intent_label": pipeline["question_intent_label"],
        })

        full_answer = ""
        try:
            chunks = [await asyncio.to_thread(_direct_astm_answer, body)] if direct_astm else ask_expert_assistant_stream(
                message=message,
                context=context,
                history=pipeline["history"],
                domain=detected_domain,
                allow_web_search=pipeline["allow_web_search"],
                customer_context=pipeline["customer_context"],
                use_live_web=pipeline["use_live_web"],
            )
            for chunk in chunks:
                full_answer += chunk
                await _send_safe(ws, {
                    "type": "chunk",
                    "request_id": request_id,
                    "text": chunk,
                })
        except Exception as exc:
            err_msg = f"Server error: {type(exc).__name__}"
            await _send_safe(ws, {"type": "error", "request_id": request_id, "message": err_msg})
            full_answer = err_msg
            final_text = None
        else:
            from edition_years import strip_unsupported_editions

            cleaned = full_answer if direct_astm else strip_unsupported_editions(full_answer, context)
            final_text = cleaned if cleaned != full_answer else None
            full_answer = cleaned
            astm_tail = "" if direct_astm else await asyncio.to_thread(_chat_astm_link_tail, body, full_answer)
            if astm_tail:
                full_answer += astm_tail
                if final_text is not None:
                    final_text = full_answer
                await _send_safe(ws, {
                    "type": "chunk",
                    "request_id": request_id,
                    "text": astm_tail,
                })

        question_id = None
        memory_id = None
        try:
            question_id = save_expert_question(
                question=message,
                answer=full_answer,
                sources=sources,
                detected_domain=detected_domain,
                metadata=_build_chat_metadata(pipeline, "standard_download" if direct_astm else "ai"),
            )
            if customer_id and customer_id != "anonymous":
                memory_id = save_user_memory(
                    user_id=customer_id,
                    question=message,
                    answer=full_answer,
                    detected_domain=detected_domain,
                    memory_type="chat",
                    metadata={"question_id": question_id, "sources": sources},
                )
            if session_id and customer_id:
                save_chat_message(int(session_id), "user", message)
                save_chat_message(int(session_id), "assistant", full_answer)
        except Exception as e:
            logger.warning("DB save error: %s", e)

        await _send_safe(ws, {
            "type": "done",
            "request_id": request_id,
            "question_id": question_id,
            "memory_id": memory_id,
            **({"final_text": final_text} if final_text is not None else {}),
        })

    except Exception as e:
        logger.error("Chat processing error: %s", e)
        await _send_safe(ws, {
            "type": "error",
            "request_id": request_id,
            "message": "Internal server error",
        })
    finally:
        await _send_safe(ws, {"type": "typing_stop", "request_id": request_id})


def get_active_connection_count() -> int:
    return len(_active_connections)
