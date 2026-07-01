from app.core.redis import redis_cache


async def clear_dashboard_cache(user_id: str):
    await redis_cache.delete(
        f"dashboard:{user_id}",
        f"readiness:{user_id}",
        f"progress:{user_id}",
        f"lessons:{user_id}",
        f"tests:{user_id}",
        f"level_map:{user_id}",
        f"insights:{user_id}",
    )

    await redis_cache.delete_pattern("leaderboard:*")