import json
import logging
from time import perf_counter
from uuid import uuid4

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from meterly.errors import ApiError, error_response

BODY_LIMIT = 16 * 1024
logger = logging.getLogger("meterly.requests")


def configure_logging() -> None:
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


async def read_json_body(scope: Scope, receive: Receive) -> bytes:
    request = Request(scope)
    length = request.headers.get("content-length")
    if length is not None:
        try:
            size = int(length)
        except ValueError:
            raise ApiError(422, "validation_error", "Invalid Content-Length.") from None
        if size > BODY_LIMIT:
            raise ApiError(413, "payload_too_large", "JSON body exceeds 16 KiB.")
        if size < 0:
            raise ApiError(422, "validation_error", "Invalid Content-Length.")
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise ApiError(415, "unsupported_media_type", "Expected application/json.")
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            raise ApiError(422, "validation_error", "Incomplete request body.")
        chunk = message.get("body", b"")
        if len(body) + len(chunk) > BODY_LIMIT:
            raise ApiError(413, "payload_too_large", "JSON body exceeds 16 KiB.")
        body.extend(chunk)
        if not message.get("more_body", False):
            return bytes(body)


class RequestMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started = perf_counter()
        status = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                headers = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ]
                message["headers"] = [*headers, (b"x-request-id", request_id.encode("ascii"))]
            await send(message)

        try:
            downstream_receive = receive
            if scope["method"] in {"POST", "PUT", "PATCH"}:
                body = await read_json_body(scope, receive)
                delivered = False

                async def replay_body() -> Message:
                    nonlocal delivered
                    if not delivered:
                        delivered = True
                        return {"type": "http.request", "body": body, "more_body": False}
                    return await receive()

                downstream_receive = replay_body
            await self.app(scope, downstream_receive, send_with_id)
        except ApiError as exc:
            await error_response(Request(scope), exc)(scope, receive, send_with_id)
        except Exception:
            if response_started:
                raise
            error = ApiError(500, "internal_error", "Unexpected internal error.")
            await error_response(Request(scope), error)(scope, receive, send_with_id)
        finally:
            route = scope.get("route")
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "operation": getattr(route, "path", "unmatched"),
                        "method": scope["method"],
                        "status": status,
                        "duration_ms": round((perf_counter() - started) * 1000, 3),
                    }
                )
            )
