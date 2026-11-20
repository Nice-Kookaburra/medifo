from contextlib import asynccontextmanager

from fastapi import FastAPI

from pipeline.api import warm_up
from pipeline.routes import router


@asynccontextmanager
async def lifespan(app):
    warm_up()  # load the models before the first request
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok"}
