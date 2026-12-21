"""Your endpoint for webhook deliveries, on FastAPI. Make the webhook once:

    hook = hr.webhooks.create("https://example.com/hooks/racing", ["result.final"], "SE")
    # keep hook["secret"]: here read from HARNESS_RACING_WEBHOOK_SECRET

Run: uvicorn examples.webhook_receiver_fastapi:app
"""

import os

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request

from harness_racing import Event, SignatureVerificationError, webhooks

app = FastAPI()
SECRET = os.environ["HARNESS_RACING_WEBHOOK_SECRET"]


def handle(event: Event) -> None:
    print(event.type, event.data)


@app.post("/hooks/racing", status_code=204)
async def racing(request: Request, tasks: BackgroundTasks, x_signature: str = Header("")) -> None:
    try:
        event = webhooks.verify(await request.body(), x_signature, SECRET)
    except SignatureVerificationError:
        raise HTTPException(400)
    tasks.add_task(handle, event)   # answer fast, work after: a delivery that waits too long is tried again
