
import os, json, asyncio, logging
from nats.aio.client import Client as NATS
from sqlalchemy.orm import Session
from app.db.db import SessionLocal
from app.db.models import Finding
from . import gemini

SUBJECT = os.getenv("FINDINGS_CREATED_SUBJECT", "sre.findings.created.*")
NATS_URL = os.getenv("NATS_URL", "nats://127.0.0.1:4222")
log = logging.getLogger("llm.subscriber")

async def _handle_msg(nc: NATS, msg):
    try:
        data = json.loads(msg.data.decode("utf-8"))
        out = await gemini.summarize_finding(data)
        db: Session = SessionLocal()
        try:
            f = db.query(Finding).filter(Finding.id == data["id"]).one_or_none()
            if f:
                f.ai_summary = out.get("summary", "")
                f.ai_risk_label = out.get("risk_label", "UNKNOWN")
                f.ai_recommendations = out.get("recommendations", "")
                db.add(f); db.commit()
        finally:
            db.close()
        await nc.publish(f"sre.findings.annotated.{data['id']}", b"ok")
    except Exception as e:
        log.exception("annotate failed: %s", e)

async def run():
    nc = NATS()
    await nc.connect(servers=[NATS_URL])
    await nc.subscribe(SUBJECT, cb=lambda msg: asyncio.create_task(_handle_msg(nc, msg)))
    log.info("LLM subscriber listening on %s", SUBJECT)
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
