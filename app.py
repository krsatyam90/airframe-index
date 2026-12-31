import os
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from agents import Desk
from documents import read_image
from sample import generate

demo = "AIRFRAME_ROOT" not in os.environ
root = Path(os.getenv("AIRFRAME_ROOT", "demo"))
if demo and not root.exists():
    generate(root)
desk = Desk(root)
app = FastAPI(title="Airframe Index")


@app.get("/scopes")
def scopes():
    return dict(demo=demo, scopes=[dict(model=m, rev=r, count=len(i.parts))
                                   for (m, r), i in desk.index.items()])


@app.get("/pages/{page}")
def preview(page: int):
    image = desk.previews.get(f"/pages/{page}")
    if not image:
        raise HTTPException(404, "Page unavailable")
    return Response(image, media_type="image/png")


def lookup(model, rev, query, compare, raw):
    if (model, rev) not in desk.index or (compare and (model, compare) not in desk.index):
        raise HTTPException(404, "Unknown model or revision")
    try:
        return dict(demo=demo, **desk.run(model, rev, query, read_image(raw) if raw else None, compare))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(422, "Use a readable PNG or JPEG under 12 megapixels") from exc


@app.post("/lookup")
async def search(request: Request, model: str, rev: str, q: str = "", compare: str = ""):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 5000000:
            raise HTTPException(413, "Maximum upload is 5 MB")
        data.extend(chunk)
    if len(q) > 300 or (bool(q.strip()) == bool(data)):
        raise HTTPException(422, "Provide one query up to 300 characters or one image")
    return await run_in_threadpool(lookup, model, rev, q, compare, bytes(data))


app.mount("/", StaticFiles(directory="web", html=True))
