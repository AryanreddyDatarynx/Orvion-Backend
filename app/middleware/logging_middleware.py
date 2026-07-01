import logging
import time
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("orvion.requests")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid4())
        start_time = time.time()

        try:
            response = await call_next(request)
            process_time = round(time.time() - start_time, 4)

            logger.info(
                f"request_id={request_id} "
                f"method={request.method} "
                f"path={request.url.path} "
                f"status_code={response.status_code} "
                f"process_time={process_time}s"
            )

            response.headers["X-Request-ID"] = request_id
            return response

        except Exception as error:
            process_time = round(time.time() - start_time, 4)

            logger.exception(
                f"request_id={request_id} "
                f"method={request.method} "
                f"path={request.url.path} "
                f"process_time={process_time}s "
                f"error={error}"
            )

            raise