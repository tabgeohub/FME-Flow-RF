from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Tuple, Optional

from fme_client import FMEClient, FMEError, sanitize


UploadedFiles = Dict[str, Tuple[str, bytes]]


def _now_id(prefix: str = "RF_TEST") -> str:
    return (
        f"{prefix}_"
        + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        + "_"
        + uuid.uuid4().hex[:8]
    )


def _require(params: dict[str, Any], *keys: str) -> None:
    missing = [key for key in keys if not str(params.get(key, "")).strip()]
    if missing:
        raise FMEError("Fill in: " + ", ".join(missing))


def _strip_secrets_from_connection(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": item.get("name"),
        "id": item.get("id"),
        "category": item.get("category"),
        "type": item.get("type"),
        "authenticationMethod": item.get("authenticationMethod"),
        "username": item.get("username"),
        "enabled": item.get("enabled"),
    }


def run_action(
    action_id: str,
    client: FMEClient,
    params: dict[str, Any],
    files: UploadedFiles,
) -> dict[str, Any]:
    handlers = {
        "01_connection": action_test_connection,
        "02_session_test": action_repository_permissions,
        "02_repositories": action_create_and_verify_repository,
        "03_create_repository": action_create_repository,
        "04_repository_diagnostic": action_check_repository,
        "04_workspace_upload": action_upload_workspace,
        "04_connections_workspaces": action_upload_e2e_workspaces,
        "05_connections": action_connections_api,
        "05_list_connections": action_list_connections,
        "05_web_connection": action_find_web_connection,
        "06_create_web_connection": action_create_web_connection,
        "06_delete_repository": action_delete_repository,
        "07_inspect_connection": action_inspect_connection,
        "08_connection_api": action_inspect_connection_api,
        "09_update_web_connection": action_update_web_connection,
        "10_verify_connection": action_verify_connection,
        "11_create_token": action_create_token,
        "12_create_token_connection": action_create_token_connection,
        "12_inspect_service": action_inspect_service_fields,
        "13_inspect_fme_service": action_inspect_fme_services,
        "14_discover_parameters": action_discover_parameters,
        "15_diagnose_notifications": action_diagnose_notifications,
        "15_topic_subscription": action_topic_subscription,
        "16_inspect_subscription": action_inspect_subscription,
        "19_publish_notification": action_publish_notification,
        "20_schedule_execution": action_schedule_execution,
        "nma_connect": action_test_connection,
        "nma_repositories": action_nma_repositories,
        "nma_workbenches": action_nma_workbenches,
        "nma_list_excel": action_nma_list_excel,
        "nma_upload_excel": action_nma_upload_excel,
        "nma_automation": action_nma_automation,
        "nma_jobs": action_nma_jobs,
    }
    handler = handlers.get(action_id)
    if handler is None:
        raise FMEError(f"Unknown action '{action_id}'")
    return handler(client, params, files)


def action_test_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    response = client.request("GET", "/repositories", expected=(200,), action="List repositories")
    content_type = response.headers.get("Content-Type", "")
    if "application/json" not in content_type:
        raise FMEError("FME Flow did not return JSON. Confirm the /fmeapiv4 path.")
    data = client.json(response, "List repositories")
    if not isinstance(data, dict) or "items" not in data:
        raise FMEError("Unexpected repositories response structure")
    count = data.get("totalCount", len(data.get("items", [])))
    return {
        "summary": f"Connected to FME Flow. {count} repository(ies) visible.",
        "data": {
            "status": response.status_code,
            "repository_count": count,
            "host": client.host,
        },
    }


def action_repository_permissions(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    name = str(params.get("repository") or "RobotFramework_E2E_Test").strip()
    endpoints = {
        "List repositories": "/repositories",
        "Get repository": f"/repositories/{client.encoded(name)}",
    }
    results = {}
    for label, path in endpoints.items():
        response = client.request("GET", path, action=label)
        results[label] = {
            "status": response.status_code,
            "content_type": response.headers.get("Content-Type", ""),
            "error": response.text[:300] if response.status_code >= 400 else "",
        }
    return {
        "summary": f"Checked API access for repository '{name}'.",
        "data": results,
    }


def action_create_repository(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "name")
    name = str(params["name"]).strip()
    description = str(params.get("description") or "Created from FME Flow Console").strip()
    response = client.request(
        "POST",
        "/repositories",
        json={"name": name, "description": description},
        action="Create repository",
    )
    status = response.status_code
    if status in (200, 201):
        result = "CREATED"
    elif status == 409:
        result = "ALREADY_EXISTS"
    else:
        raise FMEError(
            f"Repository creation failed: HTTP {status}",
            http_status=status,
            hint="Check Repositories > Create permission if this is 403.",
        )
    return {
        "summary": f"Repository '{name}' {result.lower().replace('_', ' ')}.",
        "data": {"name": name, "status": result, "http_status": status, "description": description},
    }


def action_create_and_verify_repository(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    created = action_create_repository(client, params, files)["data"]
    name = created["name"]
    response = client.request(
        "GET",
        f"/repositories/{client.encoded(name)}",
        expected=(200,),
        action="Verify repository",
    )
    details = client.json(response, "Verify repository")
    return {
        "summary": f"Repository '{name}' is ready ({created['status']}).",
        "data": {
            "create": created,
            "repository": sanitize(details) if isinstance(details, dict) else details,
            "accessible": True,
        },
    }


def action_check_repository(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "repository")
    name = str(params["repository"]).strip()
    response = client.request("GET", f"/repositories/{client.encoded(name)}", action="Get repository")
    status = response.status_code
    label = {
        200: "ACCESSIBLE",
        403: "FORBIDDEN_OR_NOT_FOUND",
        404: "NOT_FOUND",
    }.get(status, "UNEXPECTED_RESPONSE")
    if status != 200:
        raise FMEError(
            f"Repository '{name}' is not accessible ({label}, HTTP {status}).",
            http_status=status,
        )
    return {
        "summary": f"Repository '{name}' is accessible.",
        "data": {"repository": name, "status": label, "http_status": status},
    }


def _upload_workspace(client: FMEClient, repository: str, filename: str, content: bytes) -> dict[str, Any]:
    if not filename.lower().endswith(".fmw"):
        raise FMEError("Upload an FME workspace file ending in .fmw.")
    response = client.request(
        "POST",
        f"/repositories/{client.encoded(repository)}/items/upload",
        expected=(200, 201, 204),
        action="Upload workspace",
        params={"overwrite": "false"},
        files={"files": (filename, content, "application/octet-stream")},
        timeout=120,
    )
    return {"workspace": filename, "repository": repository, "status": response.status_code}


def _verify_workspace(client: FMEClient, repository: str, workspace: str) -> bool:
    client.request(
        "GET",
        f"/repositories/{client.encoded(repository)}/items/{client.encoded(workspace)}",
        expected=(200,),
        action="Verify workspace",
    )
    return True


def action_upload_workspace(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "repository")
    repository = str(params["repository"]).strip()
    uploaded = files.get("workspace") or files.get("file")
    if not uploaded:
        raise FMEError("Choose a .fmw workspace file to upload.")
    filename, content = uploaded
    result = _upload_workspace(client, repository, filename, content)
    exists = _verify_workspace(client, repository, filename)
    return {
        "summary": f"Uploaded '{filename}' to '{repository}'.",
        "data": {**result, "verified": exists},
    }


def action_upload_e2e_workspaces(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "repository")
    repository = str(params["repository"]).strip()
    main = files.get("main_workspace")
    receiver = files.get("receiver_workspace")
    if not main or not receiver:
        raise FMEError("Upload both the main workspace and the subscription receiver workspace.")
    main_result = _upload_workspace(client, repository, main[0], main[1])
    receiver_result = _upload_workspace(client, repository, receiver[0], receiver[1])
    return {
        "summary": f"Uploaded '{main[0]}' and '{receiver[0]}' to '{repository}'.",
        "data": {
            "main": {**main_result, "verified": _verify_workspace(client, repository, main[0])},
            "receiver": {**receiver_result, "verified": _verify_workspace(client, repository, receiver[0])},
        },
    }


def action_connections_api(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    response = client.request("GET", "/connections", expected=(200,), action="List connections", params={"limit": 100})
    data = client.json(response, "List connections")
    items = data.get("items", []) if isinstance(data, dict) else data
    connections = [_strip_secrets_from_connection(item) for item in items if isinstance(item, dict)]
    return {
        "summary": f"Connections API is available. {len(connections)} connection(s) visible.",
        "data": {"status": response.status_code, "connections": connections},
    }


def action_list_connections(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    items = client.list_items("/connections")
    connections = [_strip_secrets_from_connection(item) for item in items]
    return {
        "summary": f"Found {len(connections)} connection(s).",
        "data": {"count": len(connections), "connections": connections},
    }


def action_find_web_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "connection_name")
    name = str(params["connection_name"]).strip()
    items = client.list_items("/connections")
    connection = next((item for item in items if item.get("name") == name), None)
    if connection is None:
        raise FMEError(f"Connection '{name}' was not found or is not visible.")
    return {
        "summary": f"Found connection '{name}'.",
        "data": {**_strip_secrets_from_connection(connection), "found": True},
    }


def action_create_web_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "name", "username", "password")
    payload = {
        "name": str(params["name"]).strip(),
        "category": str(params.get("category") or "basic").strip(),
        "type": str(params.get("type") or "FME Server").strip(),
        "authenticationMethod": str(params.get("authentication_method") or "basic").strip(),
        "username": str(params["username"]).strip(),
        "password": str(params["password"]),
    }
    response = client.request(
        "POST",
        "/connections",
        expected=(200, 201),
        action="Create web connection",
        json=payload,
        timeout=60,
    )
    return {
        "summary": f"Created web connection '{payload['name']}'.",
        "data": {
            "name": payload["name"],
            "category": payload["category"],
            "type": payload["type"],
            "http_status": response.status_code,
            "created": True,
        },
    }


def action_delete_repository(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "repository")
    name = str(params["repository"]).strip()
    if str(params.get("confirm", "")).lower() not in {"true", "1", "yes", "on"}:
        raise FMEError("Tick the confirmation box before deleting a repository.")
    response = client.request(
        "DELETE",
        f"/repositories/{client.encoded(name)}",
        expected=(200, 202, 204),
        action="Delete repository",
    )
    return {
        "summary": f"Deleted repository '{name}'.",
        "data": {"repository": name, "status": "DELETED", "http_status": response.status_code},
    }


def _describe_structure(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _describe_structure(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_describe_structure(value[0])] if value else []
    return type(value).__name__


def action_inspect_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "connection_name")
    name = str(params["connection_name"]).strip()
    items = client.list_items("/connections")
    connection = next((item for item in items if item.get("name") == name), None)
    if connection is None:
        raise FMEError(f"Connection '{name}' was not found.")
    return {
        "summary": f"Inspected connection '{name}'. Secret values are hidden.",
        "data": {
            "connection": _strip_secrets_from_connection(connection),
            "field_types": _describe_structure(connection),
        },
    }


def action_inspect_connection_api(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    response = client.request("GET", "/v3/api-docs", expected=(200,), action="Read OpenAPI spec", timeout=60)
    spec = client.json(response, "Read OpenAPI spec")
    paths = spec.get("paths", {}) if isinstance(spec, dict) else {}
    matched = []
    for path, operations in paths.items():
        if "connection" in path.lower() or "webservice" in path.lower():
            methods = [
                method.upper()
                for method in operations
                if method.lower() in ("get", "post", "put", "patch", "delete")
            ]
            matched.append({"path": path, "methods": methods})
    return {
        "summary": f"Found {len(matched)} connection/web-service API path(s).",
        "data": {"paths": matched},
    }


def action_update_web_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "connection_name", "username", "password")
    name = str(params["connection_name"]).strip()
    payload = {
        "category": str(params.get("category") or "token").strip(),
        "authenticationMethod": str(params.get("authentication_method") or "basic").strip(),
        "username": str(params["username"]).strip(),
        "password": str(params["password"]),
    }
    response = client.request(
        "PUT",
        f"/connections/{client.encoded(name)}",
        expected=(200, 204),
        action="Update web connection",
        json=payload,
        timeout=60,
    )
    return {
        "summary": f"Updated web connection '{name}'.",
        "data": {"name": name, "updated": True, "http_status": response.status_code},
    }


def action_verify_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "connection_name")
    name = str(params["connection_name"]).strip()
    expected_username = str(params.get("expected_username") or "").strip()
    response = client.request(
        "GET",
        f"/connections/{client.encoded(name)}",
        expected=(200,),
        action="Read connection",
    )
    data = client.json(response, "Read connection")
    result = {
        "name": data.get("name"),
        "category": data.get("category"),
        "type": data.get("type"),
        "authentication_method": data.get("authenticationMethod"),
        "username_matches": bool(expected_username) and data.get("username") == expected_username,
        "url_field_present": "url" in data or "serverUrl" in data,
    }
    return {
        "summary": f"Verified connection '{name}'.",
        "data": result,
    }


def action_create_token(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    name = str(params.get("name") or f"RF_E2E_TOKEN_{uuid.uuid4().hex[:12]}").strip()
    description = str(params.get("description") or "Created from FME Flow Console").strip()
    seconds = int(params.get("seconds_to_expiry") or 604800)
    payload = {
        "name": name,
        "description": description,
        "enabled": True,
        "customPermissions": False,
        "secondsToExpiry": seconds,
    }
    response = client.request(
        "POST",
        "/tokens",
        expected=(200, 201),
        action="Create API token",
        json=payload,
    )
    data = client.json(response, "Create API token")
    token = data.get("token")
    if not token:
        raise FMEError("FME Flow created the token record but did not return the secret.")
    return {
        "summary": f"Created API token '{name}'. Copy the secret now — it will not be shown again.",
        "data": {
            "name": name,
            "created": True,
            "http_status": response.status_code,
            "expiration_seconds": seconds,
            "token": token,
        },
    }


def action_create_token_connection(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    _require(params, "connection_name", "username", "password")
    token_result = action_create_token(client, {
        "name": params.get("token_name"),
        "description": params.get("token_description") or "Token for web connection",
        "seconds_to_expiry": params.get("seconds_to_expiry"),
    }, files)["data"]
    server_url = str(
        params.get("server_url") or f"{client.host}/fmeserver"
    ).rstrip("/")
    payload = {
        "name": str(params["connection_name"]).strip(),
        "category": "token",
        "type": str(params.get("type") or "FME Server").strip(),
        "accessToken": token_result["token"],
        "parameters": {
            "FME_SERVER_SERVER": server_url,
            "FME_SERVER_AUTHENTICATION_METHOD": "BASIC",
            "FME_SERVER_USERNAME": str(params["username"]).strip(),
            "FME_SERVER_PASSWORD": str(params["password"]),
        },
    }
    response = client.request(
        "POST",
        "/connections",
        expected=(200, 201),
        action="Create token web connection",
        json=payload,
        timeout=60,
    )
    return {
        "summary": f"Created token web connection '{payload['name']}'.",
        "data": {
            "name": payload["name"],
            "category": "token",
            "http_status": response.status_code,
            "created": True,
            "token_name": token_result["name"],
            "token": token_result["token"],
            "server_url": server_url,
        },
    }


def action_inspect_service_fields(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    service_name = str(params.get("service_name") or "FME Flow").strip()
    items = client.list_items("/webservices")
    service = next((item for item in items if item.get("name") == service_name), None)
    if service is None:
        names = [item.get("name") for item in items]
        raise FMEError(f"Web service '{service_name}' was not found. Visible: {names}")
    return {
        "summary": f"Inspected web service '{service_name}'.",
        "data": {
            "name": service_name,
            "id": service.get("id"),
            "type": service.get("type"),
            "field_structure": _describe_structure(service),
            "field_names": sorted(service.keys()),
        },
    }


def action_inspect_fme_services(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    results = {}
    for name in ("FME Flow", "FME Server"):
        response = client.request("GET", f"/webservices/{client.encoded(name)}", action=f"Read {name}")
        info: dict[str, Any] = {"http_status": response.status_code}
        if response.status_code == 200:
            data = client.json(response, f"Read {name}")
            info["fields"] = sorted(data.keys()) if isinstance(data, dict) else []
            for key in ("parameters", "connectionParameters", "authenticationParameters"):
                value = data.get(key) if isinstance(data, dict) else None
                if isinstance(value, dict):
                    info[key] = sorted(value.keys())
                elif isinstance(value, list):
                    info[key] = [sorted(item.keys()) for item in value if isinstance(item, dict)]
        results[name] = info
    return {
        "summary": "Inspected FME Flow and FME Server web service configuration.",
        "data": results,
    }


def action_discover_parameters(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    service_name = str(params.get("service_name") or "FME Server").strip()
    response = client.request(
        "GET",
        f"/webservices/{client.encoded(service_name)}",
        expected=(200,),
        action="Read web service",
    )
    service = client.json(response, "Read web service")
    parameters = []
    for key in ("parameters", "connectionParameters", "authenticationParameters"):
        value = service.get(key) if isinstance(service, dict) else None
        if isinstance(value, dict):
            parameters.extend(sorted(value.keys()))
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    parameters.append(item.get("name") or str(item))
    return {
        "summary": f"Discovered parameters for '{service_name}'.",
        "data": {
            "service": service.get("name") if isinstance(service, dict) else service_name,
            "category": service.get("category") if isinstance(service, dict) else None,
            "parameters": parameters,
            "fields": sorted(service.keys()) if isinstance(service, dict) else [],
        },
    }


def action_diagnose_notifications(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    topic = str(params.get("topic") or "RF_E2E_TOPIC").strip()
    subscription = str(params.get("subscription") or "RF_E2E_SUBSCRIPTION").strip()
    endpoints = {
        "List topics": "/topics",
        "Get topic": f"/topics/{client.encoded(topic)}",
        "List subscriptions": "/subscriptions",
        "Get subscription": f"/subscriptions/{client.encoded(subscription)}",
    }
    results = {}
    for label, path in endpoints.items():
        response = client.request("GET", path, action=label)
        info: dict[str, Any] = {
            "status": response.status_code,
            "content_type": response.headers.get("Content-Type", ""),
        }
        if response.status_code == 200 and label.startswith("List"):
            data = client.json(response, label)
            items = data.get("items", []) if isinstance(data, dict) else data
            info["count"] = len(items) if isinstance(items, list) else 0
            target = topic if label == "List topics" else subscription
            info["target_visible"] = any(
                isinstance(item, dict) and item.get("name") == target
                for item in (items or [])
            )
        results[label] = info
    return {
        "summary": "Checked topic and subscription API access.",
        "data": results,
    }


def action_topic_subscription(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    topic = str(params.get("topic") or "RF_E2E_TOPIC").strip()
    subscription = str(params.get("subscription") or "RF_E2E_SUBSCRIPTION").strip()
    repository = str(params.get("repository") or "RobotFramework_E2E_Test").strip()
    workspace = str(params.get("workspace") or "E2E_SubscriptionReceiver.fmw").strip()
    reader = str(params.get("reader_parameter") or "NOTIFICATION_FILE").strip()
    description = str(params.get("topic_description") or "Created from FME Flow Console").strip()

    topics = client.list_items("/topics")
    if any(item.get("name") == topic for item in topics):
        topic_result = "EXISTS"
    else:
        client.request(
            "POST",
            "/topics",
            expected=(200, 201),
            action="Create topic",
            json={"name": topic, "description": description},
        )
        topic_result = "CREATED"

    client.request("GET", f"/topics/{client.encoded(topic)}", expected=(200,), action="Verify topic")

    subscriptions = client.list_items("/subscriptions")
    if any(item.get("name") == subscription for item in subscriptions):
        subscription_result = "EXISTS"
    else:
        client.request(
            "POST",
            "/subscriptions",
            expected=(200, 201),
            action="Create subscription",
            json={
                "name": subscription,
                "subscriberName": "workspace",
                "topics": [topic],
                "repository": repository,
                "workspace": workspace,
                "publishedReaderOverride": reader,
            },
        )
        subscription_result = "CREATED"

    return {
        "summary": f"Topic '{topic}' {topic_result.lower()}; subscription '{subscription}' {subscription_result.lower()}.",
        "data": {
            "topic": {"name": topic, "result": topic_result},
            "subscription": {
                "name": subscription,
                "result": subscription_result,
                "repository": repository,
                "workspace": workspace,
                "reader_parameter": reader,
            },
        },
    }


def action_inspect_subscription(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    name = str(params.get("subscription") or "RF_E2E_SUBSCRIPTION").strip()
    response = client.request(
        "GET",
        f"/subscriptions/{client.encoded(name)}",
        expected=(200,),
        action="Read subscription",
    )
    data = client.json(response, "Read subscription")
    fields = [
        "name",
        "subscriberName",
        "topics",
        "repository",
        "workspace",
        "publishedReaderOverride",
        "publishedParameters",
        "enabled",
    ]
    result = {field: data.get(field, "<NOT RETURNED>") for field in fields}
    return {
        "summary": f"Loaded subscription '{name}'.",
        "data": result,
    }


def action_publish_notification(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    topic = str(params.get("topic") or "RF_E2E_TOPIC").strip()
    message = str(params.get("message") or "").strip() or _now_id("RF_TEST")
    response = client.request(
        "POST",
        f"/topics/{client.encoded(topic)}/message",
        expected=(200, 201, 202, 204),
        action="Publish notification",
        json={"subscriber_content": message},
    )
    return {
        "summary": f"Published a message to topic '{topic}'.",
        "data": {
            "topic": topic,
            "test_id": message,
            "http_status": response.status_code,
            "published": True,
        },
    }


def _list_jobs(client: FMEClient) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for status in ("queued", "running", "success", "failure"):
        try:
            for job in client.list_items_with_status("/jobs", status):
                job_id = job.get("id")
                if job_id is not None:
                    found[str(job_id)] = job
        except FMEError:
            continue
    return list(found.values())


def action_schedule_execution(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    environment = str(params.get("environment") or "TST").strip()
    repository = str(params.get("repository") or "RobotFramework_E2E_Test").strip()
    main_workspace = str(params.get("main_workspace") or "E2E_HealthCheck.fmw").strip()
    receiver_workspace = str(params.get("receiver_workspace") or "E2E_SubscriptionReceiver.fmw").strip()
    schedule_name = str(params.get("schedule_name") or "RF_E2E_SCHEDULE").strip()
    wait_seconds = int(params.get("wait_seconds") or 240)

    client.request("GET", "/schedules", expected=(200,), action="Check schedules API")
    test_id = _now_id("RF_TEST")
    published = [
        {"name": "TEST_ID", "value": test_id, "useDefaultValue": False},
        {"name": "TEST_ENVIRONMENT", "value": environment, "useDefaultValue": False},
    ]
    payload = {
        "name": schedule_name,
        "description": "One-time console run; not a recurring schedule",
        "enabled": False,
        "recurrence": "none",
        "repository": repository,
        "workspace": main_workspace,
        "skipUntilJobComplete": True,
        "publishedParameters": published,
    }

    schedules = client.list_items("/schedules")
    matches = [item for item in schedules if item.get("name") == schedule_name]
    if len(matches) > 1:
        raise FMEError(f"More than one schedule named '{schedule_name}' exists.")
    if matches:
        schedule_id = str(matches[0].get("id") or "")
        if not schedule_id:
            raise FMEError("Existing schedule is missing its UUID.")
        update_payload = dict(payload)
        update_payload.pop("name", None)
        client.request(
            "PUT",
            f"/schedules/{client.encoded(schedule_id)}",
            expected=(200, 204),
            action="Update schedule",
            json=update_payload,
        )
    else:
        client.request("POST", "/schedules", expected=(200, 201), action="Create schedule", json=payload)
        schedules = client.list_items("/schedules")
        matches = [item for item in schedules if item.get("name") == schedule_name]
        if len(matches) != 1 or not matches[0].get("id"):
            raise FMEError("Could not uniquely locate the created schedule.")
        schedule_id = str(matches[0]["id"])

    trigger_time = datetime.now(timezone.utc).isoformat()
    trigger = client.request(
        "POST",
        f"/schedules/{client.encoded(schedule_id)}/trigger",
        expected=(200, 201, 202, 204),
        action="Trigger schedule",
        json={},
    )
    main_job_id: Optional[str] = None
    try:
        trigger_data = trigger.json()
        if isinstance(trigger_data, dict):
            main_job_id = trigger_data.get("jobId") or trigger_data.get("jobID")
            if main_job_id is None and isinstance(trigger_data.get("job"), dict):
                main_job_id = trigger_data["job"].get("id")
            if main_job_id is not None:
                main_job_id = str(main_job_id)
    except ValueError:
        pass

    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline and main_job_id is None:
        for job in _list_jobs(client):
            job_id = job.get("id")
            if job_id is None:
                continue
            detail_response = client.request("GET", f"/jobs/{client.encoded(str(job_id))}", expected=(200,), action="Read job")
            detail = client.json(detail_response, "Read job")
            if detail.get("repository") != repository or detail.get("workspace") != main_workspace:
                continue
            metadata = str(detail.get("publishedParameters", ""))
            if test_id in metadata:
                main_job_id = str(job_id)
                break
        if main_job_id is None:
            time.sleep(4)

    if main_job_id is None:
        raise FMEError("Schedule was triggered, but no main job with this TEST_ID appeared in time.")

    job, finished = _wait_job(client, main_job_id, max(30, int(deadline - time.monotonic())))
    main_outcome = _describe_job(client, job, main_workspace, repository, finished)
    if not finished:
        return _schedule_result(
            False,
            f"Schedule run did not finish. {_status_phrase(main_outcome)}",
            "Increase Wait for jobs, then run the schedule again.",
            test_id,
            environment,
            schedule_id,
            trigger_time,
            False,
            main_outcome,
            None,
        )

    receiver = _find_receiver_job(
        client,
        repository,
        receiver_workspace,
        test_id,
        main_job_id,
        max(30, int(deadline - time.monotonic())),
    )
    succeeded = _job_succeeded(main_outcome) and _job_succeeded(receiver)
    summary = (
        f"Schedule run finished. {_status_phrase(main_outcome)} {_status_phrase(receiver)}"
    )
    hint = "" if succeeded else "Open the workspace result below for the failure status and log errors."
    return _schedule_result(
        succeeded,
        summary,
        hint,
        test_id,
        environment,
        schedule_id,
        trigger_time,
        True,
        main_outcome,
        receiver,
    )


_ACTIVE_JOB_STATUSES = {"", "queued", "running", "submitted", "pending", "pulled"}
_ERROR_LINE = re.compile(r"\b(ERROR|FATAL)\b|Translation FAILED", re.IGNORECASE)
_WARN_LINE = re.compile(r"\bWARN", re.IGNORECASE)
_SUMMARY_LINE = re.compile(r"Translation (was SUCCESSFUL|FAILED|SUCCEEDED)|FME_END_OF_TRANSLATION", re.IGNORECASE)


def _wait_job(client: FMEClient, job_id: str, timeout_seconds: int) -> tuple[dict[str, Any], bool]:
    deadline = time.monotonic() + max(1, timeout_seconds)
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.request("GET", f"/jobs/{client.encoded(job_id)}", expected=(200,), action="Read job")
        job = client.json(response, "Read job")
        if not isinstance(job, dict):
            raise FMEError(f"Job {job_id} response was not an object.")
        last = job
        status = str(job.get("status", "")).lower()
        if status not in _ACTIVE_JOB_STATUSES:
            return job, True
        time.sleep(4)
    if not last:
        raise FMEError(f"Job {job_id} could not be read before the wait ended.")
    return last, False


def _find_receiver_job(
    client: FMEClient,
    repository: str,
    workspace: str,
    test_id: str,
    main_job_id: str,
    timeout_seconds: int,
) -> dict[str, Any]:
    deadline = time.monotonic() + max(1, timeout_seconds)
    while time.monotonic() < deadline:
        for candidate in _list_jobs(client):
            job_id = candidate.get("id")
            if job_id is None or str(job_id) == main_job_id:
                continue
            if candidate.get("repository") != repository or candidate.get("workspace") != workspace:
                continue
            try:
                log_response = client.request(
                    "GET",
                    f"/jobs/{client.encoded(str(job_id))}/log",
                    expected=(200,),
                    action="Read job log",
                )
                log = log_response.text
            except FMEError:
                continue
            if test_id in log:
                remaining = max(1, int(deadline - time.monotonic()))
                job, finished = _wait_job(client, str(job_id), remaining)
                outcome = _describe_job(client, job, workspace, repository, finished)
                outcome["test_id"] = test_id
                outcome["reader_content_verified"] = finished and str(job.get("status", "")).lower() == "success"
                return outcome
        time.sleep(4)
    return {
        "job_id": None,
        "workspace": workspace,
        "repository": repository,
        "status": "not_found",
        "finished": False,
        "status_message": "Main workspace finished, but no receiver job with this TEST_ID was found before the wait ended.",
        "time_started": None,
        "time_finished": None,
        "errors": [],
        "warnings": [],
        "log_summary": "",
        "test_id": test_id,
        "reader_content_verified": False,
    }


def _describe_job(
    client: FMEClient,
    job: dict[str, Any],
    workspace: str,
    repository: str,
    finished: bool,
) -> dict[str, Any]:
    status = str(job.get("status") or "unknown").lower()
    log = _job_log_excerpt(client, str(job.get("id") or "")) if finished and job.get("id") is not None else {
        "errors": [],
        "warnings": [],
        "summary_line": "",
    }
    message = job.get("statusMessage") or job.get("message") or ""
    return {
        "job_id": None if job.get("id") is None else str(job.get("id")),
        "workspace": job.get("workspace") or workspace,
        "repository": job.get("repository") or repository,
        "status": status,
        "finished": finished,
        "status_message": str(message)[:1000],
        "time_started": job.get("timeStarted") or job.get("timeQueued"),
        "time_finished": job.get("timeFinished") or job.get("timeCompleted"),
        "errors": log["errors"],
        "warnings": log["warnings"],
        "log_summary": log["summary_line"],
    }


def _job_log_excerpt(client: FMEClient, job_id: str) -> dict[str, Any]:
    try:
        response = client.request(
            "GET",
            f"/jobs/{client.encoded(job_id)}/log",
            expected=(200,),
            action="Read job log",
            timeout=60,
        )
        text = response.text or ""
    except FMEError:
        return {"errors": [], "warnings": [], "summary_line": ""}

    errors: list[str] = []
    warnings: list[str] = []
    summary_line = ""
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        if _SUMMARY_LINE.search(line):
            summary_line = line[:500]
        if _ERROR_LINE.search(line):
            errors.append(line[:500])
        elif _WARN_LINE.search(line):
            warnings.append(line[:500])
    return {
        "errors": errors[-40:],
        "warnings": warnings[-20:],
        "summary_line": summary_line,
    }


def _job_succeeded(outcome: dict[str, Any]) -> bool:
    return bool(outcome.get("finished")) and str(outcome.get("status", "")).lower() == "success"


def _status_phrase(outcome: dict[str, Any]) -> str:
    name = str(outcome.get("workspace") or "workspace")
    status = str(outcome.get("status") or "unknown")
    if status == "not_found":
        return f"{name}: not found."
    if not outcome.get("finished"):
        return f"{name}: still {status}."
    errors = outcome.get("errors") or []
    detail = str(outcome.get("log_summary") or outcome.get("status_message") or "").strip()
    error_note = ""
    if errors:
        error_note = f" ({len(errors)} log error{'s' if len(errors) != 1 else ''})"
    if detail and status != "success":
        return f"{name}: {status}{error_note}. {detail}"
    return f"{name}: {status}{error_note}."


def _schedule_result(
    ok: bool,
    summary: str,
    hint: str,
    test_id: str,
    environment: str,
    schedule_id: str,
    trigger_time: str,
    finished: bool,
    main_outcome: dict[str, Any],
    receiver: Optional[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "ok": ok,
        "summary": summary,
        "hint": hint,
        "data": {
            "finished": finished,
            "test_id": test_id,
            "environment": environment,
            "schedule_id": schedule_id,
            "triggered_at": trigger_time,
            "main_job": main_outcome,
            "receiver_job": receiver,
        },
    }


NMA_REPOSITORY = "NMA_SVM"
NMA_AUTOMATION = "NMA_24"
NMA_RESOURCE = "SAPNMA_xlsDir"
NMA_WORKBENCHES = [
    "NMA_check_dubbelingen.fmw",
    "NMA_create_missing_SS7_list_Drijvend.fmw",
    "NMA_create_missing_SS7_list_Vast.fmw",
    "NMA_script_markeringendrijvend_Auto.fmw",
    "NMA_script_markeringen_vast_Auto.fmw",
    "NMA_validatie.fmw",
    "SAPapportageVervangenGisterVandaag.fmw",
    "XMLupdaterNMA_drijvend.fmw",
    "XMLupdaterNMA_vast.fmw",
]
_EXCEL_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
    ".xls": "application/vnd.ms-excel",
}


def _name_list(value: Any, fallback: list[str]) -> list[str]:
    text = str(value or "").strip()
    if not text:
        return list(fallback)
    names = []
    for part in text.replace(",", "\n").splitlines():
        name = part.strip()
        if name and name not in names:
            names.append(name)
    return names or list(fallback)


def _as_int(value: Any, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _item_name(item: dict[str, Any]) -> str:
    return str(item.get("name") or item.get("fileName") or item.get("title") or "").strip()


def action_nma_repositories(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    expected = _name_list(params.get("repositories"), [NMA_REPOSITORY])
    listed = client.list_items("/repositories")
    existing = {_item_name(item) or str(item.get("name") or "") for item in listed}
    rows = [
        {"name": name, "status": "found" if name in existing else "missing"}
        for name in expected
    ]
    missing = [row["name"] for row in rows if row["status"] == "missing"]
    ok = not missing
    summary = (
        "All predefined repositories exist."
        if ok
        else "Missing repositories: " + ", ".join(missing) + "."
    )
    return {"ok": ok, "summary": summary, "data": {"repositories": rows}}


def action_nma_workbenches(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    repository = str(params.get("repository") or NMA_REPOSITORY).strip()
    expected = _name_list(params.get("workbenches"), NMA_WORKBENCHES)
    items = client.list_items(f"/repositories/{client.encoded(repository)}/items")
    by_name = {_item_name(item): item for item in items if _item_name(item)}
    rows = []
    for name in expected:
        item = by_name.get(name)
        rows.append(
            {
                "name": name,
                "status": "found" if item else "missing",
                "type": "" if not item else str(item.get("type") or item.get("itemType") or ""),
                "title": "" if not item else str(item.get("title") or item.get("description") or ""),
            }
        )
    missing = [row["name"] for row in rows if row["status"] == "missing"]
    ok = not missing
    summary = (
        f"All {len(rows)} predefined workbenches are in '{repository}'."
        if ok
        else f"{len(missing)} workbench(es) missing from '{repository}'."
    )
    return {
        "ok": ok,
        "summary": summary,
        "data": {"repository": repository, "workbenches": rows},
    }


def _resource_folder(value: Any) -> str:
    text = str(value or "").strip().replace("\\", "/").strip("/")
    if any(part in {".", ".."} for part in text.split("/") if part):
        raise FMEError("The folder path is not valid.")
    return text


def _resource_api_path(folder: str) -> str:
    return f"/{folder}" if folder else "/"


def _excel_suffix(name: str) -> str:
    return Path(name).suffix.lower()


def _is_excel_name(name: str) -> bool:
    return _excel_suffix(name) in _EXCEL_TYPES


def _copy_excel_name(filename: str) -> str:
    path = Path(filename)
    return f"{path.stem}_copy{path.suffix}"


def _safe_resource_file(value: Any) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text or text.endswith("/"):
        raise FMEError("Choose one Excel file from the list.")
    parts = [part for part in text.split("/") if part]
    if not parts or any(part in {".", ".."} for part in parts):
        raise FMEError("Choose one Excel file from the list.")
    name = parts[-1]
    if not _is_excel_name(name):
        raise FMEError("Choose one Excel file (.xlsx, .xlsm, or .xls).")
    return "/".join(parts)


def _resource_entries(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("contents", "items", "children", "files"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def _entry_kind(item: dict[str, Any]) -> str:
    raw = str(item.get("type") or item.get("itemType") or "").strip().lower()
    if raw in {"directory", "dir", "folder"}:
        return "directory"
    if raw in {"file", "regular"}:
        return "file"
    name = str(item.get("name") or "")
    return "file" if Path(name).suffix else "directory"


def _entry_path(item: dict[str, Any], folder: str) -> str:
    raw = str(item.get("path") or "").strip().replace("\\", "/").strip("/")
    name = str(item.get("name") or "").strip()
    if raw:
        last = raw.split("/")[-1]
        if name and last != name:
            return f"{raw}/{name}"
        return raw
    if folder and name:
        return f"{folder}/{name}"
    return name


def _folder_api_path(folder: str) -> str:
    return f"/{folder}" if folder else "/"


def _response_detail(response: Any) -> str:
    text = str(getattr(response, "text", "") or "").strip()
    try:
        payload = response.json()
    except Exception:
        payload = None
    if isinstance(payload, dict):
        for key in ("message", "error", "detail", "statusMessage"):
            value = payload.get(key)
            if value:
                return str(value)[:300]
    return text[:300]


def _list_resource_folder(client: FMEClient, resource: str, folder: str) -> tuple[str, list[dict[str, Any]]]:
    encoded = client.encoded(resource)
    candidates = [_resource_api_path(folder)]
    if not folder:
        candidates.extend(["", resource, f"/{resource}"])
    seen: set[str] = set()
    last_error: Optional[FMEError] = None
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        try:
            response = client.request(
                "GET",
                f"/resources/connections/{encoded}/info",
                expected=(200,),
                action="List resource files",
                params={"path": candidate},
            )
        except FMEError as exc:
            last_error = exc
            if exc.http_status not in {400, 404}:
                raise
            continue
        payload = client.json(response, "List resource files")
        if not isinstance(payload, (dict, list)):
            continue
        entries = _resource_entries(payload)
        used = folder or candidate.strip("/")
        if used == resource and not folder:
            used = ""
        return used, entries
    if last_error is not None:
        raise FMEError(
            last_error.message,
            http_status=last_error.http_status,
            hint=(
                f"Confirm the resource '{resource}' exists and this account can list it. "
                "The Flow page is /fmeserver/resources/browse?path=SAPNMA_xlsDir&name=SAPNMA_xlsDir."
            ),
        )
    raise FMEError(f"Could not list files in resource '{resource}'.")


def _excel_rows(entries: list[dict[str, Any]], folder: str) -> list[dict[str, Any]]:
    rows = []
    for item in entries:
        name = str(item.get("name") or "").strip()
        if not name or _entry_kind(item) != "file" or not _is_excel_name(name):
            continue
        rows.append(
            {
                "name": name,
                "path": _entry_path(item, folder),
                "size": item.get("size") if item.get("size") is not None else "",
                "modified": str(item.get("date") or item.get("lastModified") or ""),
            }
        )
    rows.sort(key=lambda row: str(row["name"]).lower())
    return rows


def _download_resource_file(client: FMEClient, resource: str, file_path: str) -> bytes:
    encoded = client.encoded(resource)
    clean = file_path.strip().replace("\\", "/").lstrip("/")
    path_forms = []
    for candidate in (clean, f"/{clean}"):
        if candidate and candidate not in path_forms:
            path_forms.append(candidate)
    last_error: Optional[FMEError] = None
    for path_value in path_forms:
        attempts = (
            ("GET", {"path": path_value}, None),
            ("GET", {"path": path_value, "disposition": "attachment"}, None),
            ("POST", None, {"path": path_value}),
        )
        for method, params, body in attempts:
            kwargs: dict[str, Any] = {
                "headers": {"Accept": "application/octet-stream"},
                "timeout": 180,
            }
            if params is not None:
                kwargs["params"] = params
            if body is not None:
                kwargs["json"] = body
            response = client.request(
                method,
                f"/resources/connections/{encoded}/download",
                action="Download Excel resource",
                **kwargs,
            )
            if response.status_code != 200:
                detail = _response_detail(response)
                last_error = FMEError(
                    f"Could not read '{clean}' from '{resource}': HTTP {response.status_code}"
                    + (f" ({detail})" if detail else ""),
                    http_status=response.status_code,
                    hint="The _copy file is written only after the selected Excel file is read.",
                )
                if response.status_code in {400, 404, 405, 406, 409, 415, 422}:
                    continue
                raise last_error
            content = response.content or b""
            content_type = response.headers.get("Content-Type", "")
            if "application/json" in content_type and content[:1] in (b"{", b"["):
                last_error = FMEError("FME Flow returned file details instead of the Excel file.")
                continue
            if content:
                return content
            last_error = FMEError("The Excel file download was empty.")
    if last_error is not None:
        raise last_error
    raise FMEError(f"Could not download '{file_path}' from '{resource}'.")


def _resource_json(
    client: FMEClient,
    method: str,
    path: str,
    action: str,
    expected: tuple[int, ...],
    **kwargs: Any,
) -> Any:
    response = client.request(method, path, action=action, **kwargs)
    if response.status_code not in expected:
        detail = _response_detail(response)
        raise FMEError(
            f"{action}: HTTP {response.status_code}" + (f" ({detail})" if detail else ""),
            http_status=response.status_code,
            hint="The copy is made inside SAPNMA_xlsDir. A 409 here means FME Flow rejected that resource step.",
        )
    if response.status_code == 204 or not response.content:
        return None
    try:
        payload = response.json()
    except ValueError:
        return None
    if response.status_code == 207 and isinstance(payload, dict):
        items = payload.get("items") or payload.get("results") or []
        if isinstance(items, list):
            failed = [
                item
                for item in items
                if isinstance(item, dict)
                and str(item.get("status") or item.get("result") or "").lower() in {"error", "failed", "failure"}
            ]
            if failed:
                raise FMEError(
                    f"{action}: FME Flow reported a failure for one of the copied items.",
                    http_status=207,
                    hint=_response_detail(response),
                )
    return payload


def _folder_path_forms(folder: str) -> list[str]:
    forms = []
    for candidate in (_folder_api_path(folder), folder, "" if not folder else folder):
        if candidate not in forms:
            forms.append(candidate)
    return forms


def _looks_like_excel(content: bytes, filename: str) -> bool:
    suffix = _excel_suffix(filename)
    if suffix in {".xlsx", ".xlsm"}:
        return content.startswith(b"PK")
    if suffix == ".xls":
        return content.startswith(b"\xd0\xcf\x11\xe0")
    return bool(content)


def _copy_excel_on_server(
    client: FMEClient,
    resource: str,
    source_folder: str,
    source_name: str,
    copy_name: str,
) -> None:
    encoded = client.encoded(resource)
    base = f"/resources/connections/{encoded}"
    temp_name = "nmacopy" + uuid.uuid4().hex[:10]
    last_error: Optional[FMEError] = None
    for source_dir in _folder_path_forms(source_folder):
        temp_path = f"{source_dir.rstrip('/')}/{temp_name}" if source_dir not in {"", "/"} else f"/{temp_name}"
        try:
            _resource_json(
                client,
                "POST",
                f"{base}/directory",
                "Create temporary copy folder",
                (200, 201, 204, 409),
                json={"directoryName": temp_name, "path": source_dir or "/"},
            )
            _resource_json(
                client,
                "POST",
                f"{base}/copy",
                "Copy Excel resource",
                (200, 204, 207),
                json={
                    "path": source_dir or "/",
                    "items": [source_name],
                    "destinationPath": temp_path,
                },
            )
            _resource_json(
                client,
                "POST",
                f"{base}/rename",
                "Rename Excel copy",
                (200, 204),
                json={"path": temp_path, "currentName": source_name, "newName": copy_name},
            )
            copy_path = (
                f"{source_dir.rstrip('/')}/{copy_name}"
                if source_dir not in {"", "/"}
                else f"/{copy_name}"
            )
            existing = client.request(
                "GET",
                f"{base}/info",
                action="Check Excel copy",
                params={"path": copy_path},
            )
            if existing.status_code == 200:
                client.request(
                    "DELETE",
                    f"{base}/item",
                    action="Replace existing Excel copy",
                    params={"path": copy_path},
                )
            _resource_json(
                client,
                "POST",
                f"{base}/move",
                "Place Excel copy",
                (200, 204, 207),
                json={
                    "path": temp_path,
                    "items": [copy_name],
                    "destinationPath": source_dir or "/",
                },
            )
            return
        except FMEError as exc:
            last_error = exc
        finally:
            try:
                client.request(
                    "DELETE",
                    f"{base}/item",
                    action="Remove temporary copy folder",
                    params={"path": temp_path},
                )
            except FMEError:
                pass
    raise last_error or FMEError(f"Could not copy '{source_name}' in '{resource}'.")


def _upload_excel_copy(
    client: FMEClient,
    resource: str,
    dest_folder: str,
    copy_name: str,
    content: bytes,
) -> int:
    mime = _EXCEL_TYPES[_excel_suffix(copy_name)]
    upload_paths: list[str] = []
    if dest_folder:
        candidates = (
            f"/{dest_folder}/{copy_name}",
            f"{dest_folder}/{copy_name}",
            f"/{dest_folder}",
            dest_folder,
        )
    else:
        candidates = (f"/{copy_name}", copy_name, "/", "")
    for candidate in candidates:
        if candidate not in upload_paths:
            upload_paths.append(candidate)

    last_error: Optional[FMEError] = None
    for upload_path in upload_paths:
        response = client.request(
            "POST",
            f"/resources/connections/{client.encoded(resource)}/upload",
            action="Write Excel copy",
            params={"overwrite": "true", "path": upload_path},
            files=[("files", (copy_name, content, mime))],
            timeout=180,
        )
        if response.status_code in {200, 201, 202, 204, 207}:
            return response.status_code
        detail = _response_detail(response)
        last_error = FMEError(
            f"Could not write '{copy_name}' to '{resource}': HTTP {response.status_code}"
            + (f" ({detail})" if detail else ""),
            http_status=response.status_code,
            hint="FME Flow rejected this upload path. The console tries the folder and the file path.",
        )
        if response.status_code in {400, 404, 405, 409, 415, 422, 500}:
            continue
        raise last_error
    raise last_error or FMEError(f"Could not write '{copy_name}' to '{resource}'.")


def action_nma_list_excel(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    resource = str(params.get("resource") or NMA_RESOURCE).strip() or NMA_RESOURCE
    folder = _resource_folder(params.get("path"))
    used_folder, entries = _list_resource_folder(client, resource, folder)
    rows = _excel_rows(entries, used_folder)
    where = f"{resource}/{used_folder}" if used_folder else resource
    if rows:
        summary = f"{len(rows)} Excel file(s) in '{where}'."
        ok = True
    else:
        summary = f"No Excel files found in '{where}'."
        ok = False
    return {
        "ok": ok,
        "summary": summary,
        "data": {"resource": resource, "path": used_folder or "/", "files": rows},
    }


def action_nma_upload_excel(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    resource = str(params.get("resource") or NMA_RESOURCE).strip() or NMA_RESOURCE
    folder = _resource_folder(params.get("path"))
    selected = _safe_resource_file(params.get("file"))
    used_folder, entries = _list_resource_folder(client, resource, folder)
    available = {_entry_path(item, used_folder): item for item in entries if _entry_kind(item) == "file"}
    by_name = {str(item.get("name") or ""): item for item in entries if _entry_kind(item) == "file"}
    source = available.get(selected) or available.get(selected.split("/")[-1]) or by_name.get(selected.split("/")[-1])
    if source is None:
        raise FMEError(f"'{selected}' is not in '{resource}'. Refresh the Excel list and choose a file.")
    source_name = str(source.get("name") or selected.split("/")[-1])
    source_path = _entry_path(source, used_folder)
    copy_name = _copy_excel_name(source_name)
    parent = str(Path(source_path).parent).replace("\\", "/")
    if parent in {".", ""}:
        dest_folder = used_folder
    else:
        dest_folder = parent.strip("/")
    where = f"{resource}/{dest_folder}" if dest_folder else resource
    copied_on_server = False
    server_error: Optional[FMEError] = None
    try:
        _copy_excel_on_server(client, resource, dest_folder, source_name, copy_name)
        copied_on_server = True
    except FMEError as exc:
        server_error = exc

    content = b""
    http_status = 200
    if not copied_on_server:
        try:
            try:
                content = _download_resource_file(client, resource, source_path)
            except FMEError:
                if source_path.split("/")[-1] == source_name and source_path != source_name:
                    content = _download_resource_file(client, resource, source_name)
                else:
                    raise
        except FMEError as download_error:
            raise FMEError(
                download_error.message,
                http_status=download_error.http_status,
                hint=(
                    (server_error.message + " ") if server_error else ""
                )
                + "The _copy name is created after the selected file is read. It does not need to exist beforehand.",
            ) from download_error
        if not _looks_like_excel(content, source_name):
            raise FMEError(
                f"FME Flow did not return the Excel file '{source_name}'.",
                hint=(server_error.message if server_error else "The download response was not an Excel workbook."),
            )
        try:
            http_status = _upload_excel_copy(client, resource, dest_folder, copy_name, content)
        except FMEError as upload_error:
            raise FMEError(
                upload_error.message,
                http_status=upload_error.http_status,
                hint=(
                    ((server_error.message + " ") if server_error else "")
                    + (upload_error.hint or "")
                ).strip(),
            ) from upload_error

    _, refreshed = _list_resource_folder(client, resource, dest_folder)
    copied = any(str(item.get("name") or "") == copy_name for item in refreshed)
    if not copied:
        raise FMEError(
            f"Copied '{source_name}', but '{copy_name}' was not found in '{where}'.",
            http_status=http_status,
        )
    return {
        "ok": True,
        "summary": f"Copied '{source_name}' to '{copy_name}' in '{where}'.",
        "hint": "Automation NMA_24 is expected to run about 5 minutes after a new Excel file arrives.",
        "data": {
            "source": source_name,
            "copy": copy_name,
            "resource": resource,
            "path": dest_folder or "/",
            "method": "server-copy" if copied_on_server else "download-upload",
            "http_status": http_status,
            "bytes": len(content),
            "files": _excel_rows(refreshed, dest_folder),
        },
    }


def action_nma_automation(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    name = str(params.get("automation") or NMA_AUTOMATION).strip()
    automations = client.list_items("/automations")
    matches = [item for item in automations if str(item.get("name") or item.get("title") or "").strip() == name]
    if not matches:
        folded = name.lower()
        matches = [
            item
            for item in automations
            if folded in str(item.get("name") or item.get("title") or "").lower()
        ]
    rows = [
        {
            "name": str(item.get("name") or item.get("title") or ""),
            "id": item.get("id"),
            "enabled": item.get("enabled"),
            "description": str(item.get("description") or "")[:300],
        }
        for item in matches
    ]
    exact = [row for row in rows if row["name"] == name]
    ok = len(exact) == 1
    if ok:
        summary = f"Automation '{name}' exists."
    elif exact:
        summary = f"More than one automation is named '{name}'."
    elif rows:
        summary = f"No automation is named exactly '{name}'. Nearby names are listed."
    else:
        summary = f"Automation '{name}' was not found."
    return {"ok": ok, "summary": summary, "data": {"automation": name, "matches": rows}}


def _job_instant(job: dict[str, Any]) -> Optional[datetime]:
    for key in ("timeStarted", "timeQueued", "timeFinished", "timeSubmitted"):
        raw = job.get(key)
        if not raw:
            continue
        text = str(raw).replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    return None


def _is_newer_job(candidate: dict[str, Any], current: dict[str, Any]) -> bool:
    left = _job_instant(candidate)
    right = _job_instant(current)
    if left is None or right is None:
        try:
            return int(candidate.get("id") or 0) >= int(current.get("id") or 0)
        except (TypeError, ValueError):
            return True
    return left >= right


def _recent_jobs(client: FMEClient, limit: int = 100) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for status in ("queued", "running", "success", "failure"):
        try:
            response = client.request(
                "GET",
                "/jobs",
                expected=(200,),
                action=f"List {status} jobs",
                params={"limit": limit, "offset": 0, "status": status},
                timeout=60,
            )
            data = client.json(response, f"List {status} jobs")
        except FMEError:
            continue
        page = data if isinstance(data, list) else data.get("items", []) if isinstance(data, dict) else []
        for job in page:
            if isinstance(job, dict) and job.get("id") is not None:
                found[str(job["id"])] = job
    return list(found.values())


def _jobs_need_detail(jobs: list[dict[str, Any]]) -> bool:
    return bool(jobs) and not any(
        job.get("repository") or job.get("workspace") or job.get("sourceName") for job in jobs
    )


def _hydrate_jobs(client: FMEClient, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = sorted(jobs, key=lambda job: _as_int(job.get("id"), 0), reverse=True)[:30]
    detailed: list[dict[str, Any]] = []
    for job in ranked:
        job_id = job.get("id")
        if job_id is None:
            continue
        try:
            response = client.request(
                "GET",
                f"/jobs/{client.encoded(str(job_id))}",
                expected=(200,),
                action="Read job",
            )
            detail = client.json(response, "Read job")
        except FMEError:
            continue
        if isinstance(detail, dict):
            detailed.append(detail)
    return detailed or jobs


def _select_nma_jobs(
    jobs: list[dict[str, Any]],
    automation: str,
    repository: str,
    workbenches: list[str],
    cutoff: datetime,
) -> list[dict[str, Any]]:
    newest: dict[str, dict[str, Any]] = {}
    for job in jobs:
        workspace = str(job.get("workspace") or "")
        repo = str(job.get("repository") or "")
        source = str(job.get("sourceName") or job.get("source") or "")
        from_automation = source.lower() == automation.lower()
        from_repo = repo == repository and workspace in workbenches
        if not from_automation and not from_repo:
            continue
        instant = _job_instant(job)
        active = str(job.get("status") or "").lower() in _ACTIVE_JOB_STATUSES
        if instant is not None and instant < cutoff and not active:
            continue
        key = workspace or f"automation:{job.get('id')}"
        current = newest.get(key)
        if current is None or _is_newer_job(job, current):
            newest[key] = job
    return list(newest.values())


def action_nma_jobs(client: FMEClient, params: dict[str, Any], files: UploadedFiles) -> dict[str, Any]:
    automation = str(params.get("automation") or NMA_AUTOMATION).strip()
    repository = str(params.get("repository") or NMA_REPOSITORY).strip()
    workbenches = _name_list(params.get("workbenches"), NMA_WORKBENCHES)
    wait_seconds = max(0, _as_int(params.get("wait_seconds"), 300))
    lookback_minutes = max(1, _as_int(params.get("lookback_minutes"), 60))
    deadline = time.monotonic() + wait_seconds
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=lookback_minutes)
    selected: list[dict[str, Any]] = []
    while True:
        listed = _recent_jobs(client)
        if _jobs_need_detail(listed):
            listed = _hydrate_jobs(client, listed)
        selected = _select_nma_jobs(listed, automation, repository, workbenches, cutoff)
        found_names = {str(job.get("workspace") or "") for job in selected}
        missing = [name for name in workbenches if name not in found_names]
        running = [
            job
            for job in selected
            if str(job.get("status") or "").lower() in _ACTIVE_JOB_STATUSES
        ]
        if selected and not missing and not running:
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(10)

    outcomes: list[dict[str, Any]] = []
    seen_workspaces = set()
    for job in selected:
        job_id = str(job.get("id") or "")
        workspace = str(job.get("workspace") or "")
        seen_workspaces.add(workspace)
        status = str(job.get("status") or "").lower()
        if status in _ACTIVE_JOB_STATUSES and job_id:
            remaining = max(1, int(deadline - time.monotonic()))
            full, finished = _wait_job(client, job_id, remaining)
        else:
            full, finished = job, status not in _ACTIVE_JOB_STATUSES
        outcome = _describe_job(client, full, workspace or "workspace", repository, finished and bool(job_id))
        source = str(full.get("sourceName") or full.get("source") or "")
        source_type = str(full.get("sourceType") or "")
        outcome["source_name"] = source
        outcome["source_type"] = source_type
        if automation.lower() not in f"{source} {source_type}".lower():
            note = f"Source is {source or source_type or 'not recorded'}, not {automation}."
            outcome["status_message"] = f"{note} {outcome.get('status_message') or ''}".strip()
        outcomes.append(outcome)

    for name in workbenches:
        if name in seen_workspaces:
            continue
        outcomes.append(
            {
                "job_id": None,
                "workspace": name,
                "repository": repository,
                "status": "not_found",
                "finished": False,
                "status_message": f"No job for this workbench in the last {lookback_minutes} minutes.",
                "time_started": None,
                "time_finished": None,
                "errors": [],
                "warnings": [],
                "log_summary": "",
                "source_name": "",
                "source_type": "",
            }
        )

    failed = [
        item
        for item in outcomes
        if not (item.get("finished") and str(item.get("status") or "").lower() == "success" and not item.get("errors"))
    ]
    succeeded = len(outcomes) - len(failed)
    ok = bool(outcomes) and not failed
    summary = (
        f"Checked {len(outcomes)} workbench results for automation '{automation}'. "
        f"{succeeded} succeeded, {len(failed)} need attention."
    )
    hint = "" if ok else "Open each workbench below for its status and log errors."
    return {
        "ok": ok,
        "summary": summary,
        "hint": hint,
        "data": {
            "automation": automation,
            "repository": repository,
            "finished": all(bool(item.get("finished")) for item in outcomes) if outcomes else False,
            "jobs": outcomes,
        },
    }
