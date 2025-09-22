
import asyncio
from nats.aio.client import Client as NATS
from app.config import settings

_nats = NATS()

async def get_nc():
    if not _nats.is_connected:
        await _nats.connect(servers=[settings.nats_url])
    return _nats

async def publish(subject: str, payload: bytes):
    nc = await get_nc()
    await nc.publish(subject, payload)
