import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_VERSION
from app.routes import router

app = FastAPI(title=APP_NAME, version=APP_VERSION)


@app.get("/")
async def root():
    return {"name": APP_NAME, "version": APP_VERSION, "status": "OK"}


app.include_router(router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse(os.path.join("app", "static", "favicon.ico"))
