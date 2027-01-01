from fastapi import FastAPI

from app.config import APP_NAME, APP_VERSION
from app.routes import router

app = FastAPI(title=APP_NAME, version=APP_VERSION)


@app.get("/")
async def root():
    return {"name": APP_NAME, "version": APP_VERSION, "status": "OK"}


app.include_router(router)
