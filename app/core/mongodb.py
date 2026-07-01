from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings
from app.core.mongo_indexes import create_indexes

mongo_client: AsyncIOMotorClient | None = None
mongo_db = None


async def connect_mongo():
    global mongo_client, mongo_db

    mongo_client = AsyncIOMotorClient(
        settings.MONGO_URL,
        maxPoolSize=100,
        minPoolSize=10,
        serverSelectionTimeoutMS=5000,
    )

    mongo_db = mongo_client[settings.MONGO_DB_NAME]

    await mongo_db.command("ping")
    await create_indexes(mongo_db)


async def close_mongo():
    if mongo_client:
        mongo_client.close()


def get_mongo_db():
    return mongo_db