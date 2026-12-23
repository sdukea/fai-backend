import logging
import os
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from supabase import Client, ClientOptions, create_client

load_dotenv()

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
log = logging.getLogger("uvicorn.error")


def get_supabase() -> Client:
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(SUPABASE_URL, SUPABASE_KEY, options)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{SUPABASE_URL}/auth/v1/health", headers={"apikey": SUPABASE_KEY})
    response.raise_for_status()
    log.info("Server running and connected to Supabase")
    yield


app = FastAPI(title="Auth API", version="1.0", lifespan=lifespan)
