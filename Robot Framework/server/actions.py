from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fme_client import FMEClient, FMEError, sanitize


UploadedFiles = dict[str, tuple[str, bytes]]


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

    job = _wait_job(client, main_job_id, max(30, int(deadline - time.monotonic())))
    receiver = _find_receiver_job(
        client,
        repository,
        receiver_workspace,
        test_id,
        main_job_id,
        max(30, int(deadline - time.monotonic())),
    )
    return {
        "summary": f"Schedule run finished. Test ID {test_id}.",
        "data": {
            "test_id": test_id,
            "environment": environment,
            "schedule_id": schedule_id,
            "triggered_at": trigger_time,
            "main_job": {"job_id": main_job_id, "status": job.get("status")},
            "receiver_job": receiver,
        },
    }


def _wait_job(client: FMEClient, job_id: str, timeout_seconds: int) -> dict[str, Any]:
    deadline = time.monotonic() + max(1, timeout_seconds)
    while time.monotonic() < deadline:
        response = client.request("GET", f"/jobs/{client.encoded(job_id)}", expected=(200,), action="Read job")
        job = client.json(response, "Read job")
        status = str(job.get("status", "")).lower()
        if status == "success":
            return job
        if status in ("failure", "failed", "cancelled", "canceled"):
            raise FMEError(f"Job {job_id} ended with {status}")
        time.sleep(4)
    raise FMEError(f"Job {job_id} did not finish in time.")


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
                job = _wait_job(client, str(job_id), remaining)
                return {
                    "job_id": str(job_id),
                    "status": job.get("status"),
                    "test_id": test_id,
                    "reader_content_verified": True,
                }
        time.sleep(4)
    return {
        "job_id": None,
        "status": "not_found",
        "test_id": test_id,
        "reader_content_verified": False,
        "note": "Main job completed, but no receiver job with this TEST_ID was found in time.",
    }
