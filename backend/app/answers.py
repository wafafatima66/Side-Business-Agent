"""How the endpoints for the apps answer (patchlet.py, product_shelf.py): every error is {"success": false, "error": "..."}."""
import logging

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

MAX_BODY = 3 * 1024 * 1024


def refuse(status: int, error: str | dict) -> JSONResponse:
    """error: the words, or {"code": ..., "error": ...} where the app has to tell errors apart."""
    return JSONResponse({"success": False, **(error if isinstance(error, dict) else {"error": error})}, status, headers={"Cache-Control": "no-store"})


def _say(exc: RequestValidationError) -> str:
    """The first problem in plain words, without repeating what was sent."""
    first = exc.errors()[0]
    where = [str(part) for part in first["loc"] if part not in ("body", "query", "path")]
    if first["type"] == "json_invalid":
        return "The request isn't valid JSON."
    if first["type"] == "value_error":
        return str(first["ctx"]["error"])
    return f"{where[0]} is missing or isn't valid." if where else "The request is empty or isn't valid."


class AppRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def answer(request: Request):
            try:
                size, parts = 0, []
                async for part in request.stream():
                    size += len(part)
                    if size > MAX_BODY:
                        return refuse(413, "That is too big to save.")
                    parts.append(part)
                request._body = b"".join(parts)  # where Starlette keeps a body that was read already
                response = await handle(request)
                response.headers["Cache-Control"] = "private, no-store"
                return response
            except HTTPException as exc:
                return refuse(exc.status_code, exc.detail)
            except RequestValidationError as exc:
                return refuse(422, _say(exc))
            except Exception as exc:  # only the kind of problem goes in the log, never what the person sent
                logging.getLogger(self.tags[0]).error("%s %s failed: %s", request.method, self.path, type(exc).__name__)
                return refuse(500, "Something went wrong here. Try again later.")
        return answer
