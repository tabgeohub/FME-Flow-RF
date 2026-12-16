from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile as StarletteUploadFile

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from actions import run_action
from fme_client import FMEClient, FMEError


app = FastAPI(title="FME Flow Console", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Credentials(BaseModel):
    url: str = Field(default="https://tst-fmeflow.intranet.rijkswaterstaat.nl")
    username: str
    password: str
    ca_bundle: Optional[str] = None
    use_proxy: bool = True
    http_proxy: str = "http://webproxy.rws.nl:8080"
    https_proxy: str = "http://webproxy.rws.nl:8080"
    bypass_proxy: bool = False


class ActionPayload(BaseModel):
    credentials: Credentials
    params: Dict[str, Any] = Field(default_factory=dict)


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/api/actions/{action_id}")
async def execute_action(action_id: str, request: Request) -> JSONResponse:
    files = {}  # type: Dict[str, Tuple[str, bytes]]
    content_type = request.headers.get("content-type", "")

    try:
        if content_type.startswith("multipart/form-data"):
            form = await request.form()
            payload_raw = form.get("payload")
            if not isinstance(payload_raw, str):
                raise HTTPException(status_code=400, detail="Missing payload")
            body = ActionPayload.model_validate(json.loads(payload_raw))
            for key in ("workspace", "main_workspace", "receiver_workspace", "excel"):
                upload = form.get(key)
                if isinstance(upload, StarletteUploadFile) and upload.filename:
                    files[key] = (upload.filename, await upload.read())
        else:
            body = ActionPayload.model_validate(await request.json())
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid request: {exc}") from exc

    creds = body.credentials
    client = None
    try:
        client = FMEClient(
            url=creds.url,
            username=creds.username,
            password=creds.password,
            ca_bundle=creds.ca_bundle or None,
            use_proxy=creds.use_proxy,
            http_proxy=creds.http_proxy,
            https_proxy=creds.https_proxy,
            bypass_proxy=creds.bypass_proxy,
        )
        result = run_action(action_id, client, body.params, files)
        return JSONResponse(
            {
                "ok": bool(result.get("ok", True)),
                "action_id": action_id,
                "summary": result.get("summary", "Done"),
                "hint": result.get("hint") or "",
                "data": result.get("data"),
            }
        )
    except FMEError as exc:
        return JSONResponse(
            {
                "ok": False,
                "action_id": action_id,
                "summary": exc.message,
                "hint": exc.hint,
                "http_status": exc.http_status,
                "data": None,
            }
        )
    except Exception as exc:
        return JSONResponse(
            {
                "ok": False,
                "action_id": action_id,
                "summary": f"Unexpected error: {exc}",
                "hint": "",
                "data": None,
            }
        )
    finally:
        if client is not None:
            client.close()
