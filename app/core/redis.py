import json
import logging
from typing import Any, Optional

import redis.asyncio as redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisCache:
    def __init__(self) -> None:
        self.client: Optional[redis.Redis] = None

    async def connect(self) -> None:
        if not settings.CACHE_ENABLED:
            logger.info("Redis cache disabled")
            return

        try:
            self.client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
                retry_on_timeout=True,
                health_check_interval=30,
            )

            await self.client.ping()
            logger.info("Redis connected successfully")

        except Exception as error:
            logger.warning(f"Redis connection failed. Cache disabled: {error}")
            self.client = None

    async def disconnect(self) -> None:
        if self.client:
            await self.client.aclose()
            self.client = None
            logger.info("Redis disconnected")

    async def get(self, key: str) -> Optional[Any]:
        if not settings.CACHE_ENABLED or not self.client:
            return None

        try:
            value = await self.client.get(key)

            if value is None:
                return None

            return json.loads(value)

        except RedisError as error:
            logger.warning(f"Redis GET failed for key={key}: {error}")
            return None

        except json.JSONDecodeError as error:
            logger.warning(f"Redis JSON decode failed for key={key}: {error}")
            return None

        except Exception as error:
            logger.warning(f"Unexpected Redis GET error for key={key}: {error}")
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        if not settings.CACHE_ENABLED or not self.client:
            return False

        try:
            ttl = ttl or settings.CACHE_DEFAULT_TTL
            payload = json.dumps(value, default=str)

            await self.client.setex(key, ttl, payload)
            return True

        except RedisError as error:
            logger.warning(f"Redis SET failed for key={key}: {error}")
            return False

        except TypeError as error:
            logger.warning(f"Redis JSON serialization failed for key={key}: {error}")
            return False

        except Exception as error:
            logger.warning(f"Unexpected Redis SET error for key={key}: {error}")
            return False

    async def delete(self, *keys: str) -> bool:
        if not settings.CACHE_ENABLED or not self.client or not keys:
            return False

        try:
            await self.client.delete(*keys)
            return True

        except RedisError as error:
            logger.warning(f"Redis DELETE failed for keys={keys}: {error}")
            return False

        except Exception as error:
            logger.warning(f"Unexpected Redis DELETE error for keys={keys}: {error}")
            return False

    async def delete_pattern(self, pattern: str) -> bool:
        if not settings.CACHE_ENABLED or not self.client:
            return False

        try:
            keys = [key async for key in self.client.scan_iter(match=pattern)]

            if keys:
                await self.client.delete(*keys)

            return True

        except RedisError as error:
            logger.warning(f"Redis DELETE PATTERN failed for pattern={pattern}: {error}")
            return False

        except Exception as error:
            logger.warning(f"Unexpected Redis DELETE PATTERN error for pattern={pattern}: {error}")
            return False

    async def ping(self) -> bool:
        if not self.client:
            return False

        try:
            return await self.client.ping()

        except RedisError:
            return False

        except Exception:
            return False


redis_cache = RedisCache()