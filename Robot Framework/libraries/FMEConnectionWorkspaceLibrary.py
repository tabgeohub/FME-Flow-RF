import os
from pathlib import Path
from urllib.parse import quote
from robot.api import logger
import requests
from requests.auth import HTTPBasicAuth
from robot.api.deco import keyword


class FMEConnectionWorkspaceLibrary:
    ROBOT_LIBRARY_SCOPE = "SUITE"

    def __init__(self):
        self.session = None
        self.base_url = None

    @keyword("Connect To FME Flow")
    def connect_to_fme_flow(self):
        username = os.environ["FME_USERNAME"]
        password = os.environ["FME_PASSWORD"]

        self.base_url = os.environ.get(
            "FME_URL",
            "https://tst-fmeflow.intranet.rijkswaterstaat.nl"
        ).rstrip("/") + "/fmeapiv4"

        self.session = requests.Session()
        self.session.trust_env = False
        self.session.auth = HTTPBasicAuth(username, password)
        self.session.headers.update({
            "Accept": "application/json"
        })
        self.session.verify = (
            os.environ.get("FME_CA_BUNDLE") or True
        )

        response = self.session.get(
            f"{self.base_url}/repositories",
            timeout=30
        )
        response.raise_for_status()

        return response.status_code

    
    @keyword("Check Target Repository")
    def check_target_repository(self, repository):
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        encoded = quote(repository, safe="")

        response = self.session.get(
            f"{self.base_url}/repositories/{encoded}",
            timeout=30,
            allow_redirects=False
        )

        result = {
            "repository": repository,
            "http_status": response.status_code
        }

        if response.status_code == 200:
            result["status"] = "ACCESSIBLE"
        elif response.status_code == 403:
            result["status"] = "FORBIDDEN_OR_NOT_FOUND"
        elif response.status_code == 404:
            result["status"] = "NOT_FOUND"
        else:
            result["status"] = "UNEXPECTED_RESPONSE"

        return result

    @keyword("Upload FME Workspace")
    def upload_fme_workspace(self, repository, workspace_path):
        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")
        path = Path(workspace_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Workspace not found: {path}")
        if path.suffix.lower() != ".fmw":
            raise ValueError("Expected an FME .fmw workspace")

        repository_encoded = quote(repository, safe="")
        url = f"{self.base_url}/repositories/{repository_encoded}/items/upload"
        with path.open("rb") as workspace_file:
            response = self.session.post(
                url,
                params={"overwrite": "false"},
                files={
                    "files": (
                        path.name,
                        workspace_file,
                        "application/octet-stream",
                    )
                },
                timeout=120,
            )
        if response.status_code not in (200, 201, 204):
            raise AssertionError(
                f"Workspace upload failed: HTTP {response.status_code} "
                f"{response.text[:500]}"
            )
        return {
            "workspace": path.name,
            "repository": repository,
            "status": response.status_code,
        }

    @keyword("Verify FME Workspace Exists")
    def verify_fme_workspace_exists(self, repository, workspace):
        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")
        repo = quote(repository, safe="")
        item = quote(workspace, safe="")
        response = self.session.get(
            f"{self.base_url}/repositories/{repo}/items/{item}", timeout=30
        )
        if response.status_code != 200:
            raise AssertionError(
                f"Workspace verification failed: HTTP {response.status_code}"
            )
        return True

    @keyword("Disconnect From FME Flow")
    def disconnect_from_fme_flow(self):
        if self.session is not None:
            self.session.close()
            self.session = None

    
    @keyword("Inspect FME Web Connections")
    def inspect_fme_web_connections(self, connection_name):
        if self.session is None:
            raise RuntimeError("FME Flow session not initialized")

        connections = []
        offset = 0
        limit = 100

        while True:
            response = self.session.get(
                f"{self.base_url}/connections",
                params={
                    "limit": limit,
                    "offset": offset
                },
                timeout=30,
                allow_redirects=False
            )

            if response.status_code != 200:
                raise AssertionError(
                    f"Connection listing failed: "
                    f"HTTP {response.status_code}"
                )

            data = response.json()

            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                items = data.get("items", [])
            else:
                raise AssertionError(
                    "Unexpected connections API response"
                )

            connections.extend(items)

            if isinstance(data, list):
                break

            offset += len(items)

            if not items or offset >= data.get(
                "totalCount", offset
            ):
                break

        connection = next(
            (
                item for item in connections
                if item.get("name") == connection_name
            ),
            None
        )

        if connection is None:
            raise AssertionError(
                f"Connection '{connection_name}' "
                "not found or not visible"
            )

        # Return limited metadata, never credentials.
        return {
            "name": connection_name,
            "found": True,
            "id": connection.get("id"),
            "category": connection.get("category"),
            "type": connection.get("type")
        }

    
    @keyword("List Available FME Connections")
    def list_available_fme_connections(self):
        if self.session is None:
            raise RuntimeError("FME Flow session not initialized")

        response = self.session.get(
            f"{self.base_url}/connections",
            params={"limit": 100, "offset": 0},
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        items = (
            data.get("items", [])
            if isinstance(data, dict)
            else data
        )

        # Display metadata only. Never log credentials or tokens.
        connections = []

        for item in items:
            connections.append({
                "name": item.get("name"),
                "id": item.get("id"),
                "category": item.get("category"),
                "type": item.get("type")
            })

        return connections

    
    @keyword("Inspect FME Connection Creation Schema")
    def inspect_connection_creation_schema(self):
        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        # OpenAPI document exposed by FME Flow V4
        response = self.session.get(
            self.base_url + "/v3/api-docs",
            timeout=30
        )
        response.raise_for_status()

        spec = response.json()
        paths = spec.get("paths", {})

        operation = paths.get(
            "/connections", {}
        ).get("post")

        if not operation:
            raise AssertionError(
                "POST /connections not found in OpenAPI spec"
            )

        request_body = operation.get(
            "requestBody", {}
        )

        # Resolve a request-body reference if present.
        if "$ref" in request_body:
            ref = request_body["$ref"]
            obj = spec
            for part in ref.lstrip("#/").split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                obj = obj[part]
            request_body = obj

        content = request_body.get("content", {})
        schema = content.get(
            "application/json", {}
        ).get("schema", {})

        # Save schema for inspection.
        import json
        from pathlib import Path

        output = Path("connection_schema.json")
        output.write_text(
            json.dumps({
                "request_schema": schema,
                "component_schemas":
                    spec.get("components", {}).get(
                        "schemas", {}
                    )
            }, indent=2),
            encoding="utf-8"
        )

        print("Connection creation schema saved.")
        print("Request schema:", json.dumps(schema, indent=2))
        print("File:", output.resolve())

        return True

    
    @keyword("Create FME Web Connection From Payload")
    def create_fme_web_connection_from_payload(self, payload):
        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        if not isinstance(payload, dict):
            raise ValueError("Expected a dictionary payload")

        if payload.get("name") != "RF_FME_CONNECTION":
            raise ValueError(
                "Only RF_FME_CONNECTION can be created"
            )

        response = self.session.post(
            f"{self.base_url}/connections",
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        # Do not log response bodies or request payloads:
        # connection data may contain sensitive information.
        if response.status_code not in (200, 201):
            raise AssertionError(
                "Connection creation failed: "
                f"HTTP {response.status_code}"
            )

        return {
            "name": "RF_FME_CONNECTION",
            "http_status": response.status_code,
            "created": True
        }

    
    @keyword("Create FME Flow Web Connection")
    def create_fme_flow_web_connection(self):
        import os

        if self.session is None:
            raise RuntimeError("FME Flow session not initialized")

        name = "RF_FME_CONNECTION"
        connection_type = os.environ.get("FME_WEB_SERVICE_TYPE")

        if not connection_type:
            raise ValueError(
                "FME_WEB_SERVICE_TYPE must contain the exact "
                "FME Flow web service identifier"
            )

        username = os.environ["FME_CONNECTION_USERNAME"]
        password = os.environ["FME_CONNECTION_PASSWORD"]

        payload = {
            "name": name,
            "category": "basic",
            "type": connection_type,
            "authenticationMethod": "basic",
            "username": username,
            "password": password
        }

        response = self.session.post(
            f"{self.base_url}/connections",
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        # Never log the payload or credentials.
        if response.status_code not in (200, 201):
            raise AssertionError(
                f"Connection creation failed: "
                f"HTTP {response.status_code}"
            )

        return {
            "name": name,
            "status": "CREATED",
            "http_status": response.status_code
        }

    
    @keyword("Inspect FME Web Service Types")
    def inspect_fme_web_service_types(self):
        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        response = self.session.get(
            f"{self.base_url}/webservices",
            timeout=30,
            allow_redirects=False
        )

        print("HTTP status:", response.status_code)

        if response.status_code == 404:
            return {
                "status": 404,
                "message": "Endpoint not available"
            }

        response.raise_for_status()
        data = response.json()

        # Limit output to service identifiers and names.
        items = data.get("items", []) if isinstance(data, dict) else data

        return [
            {
                "name": item.get("name"),
                "type": item.get("type"),
                "id": item.get("id")
            }
            for item in items
        ]

    
    @keyword("Create FME Server Connection")
    def create_fme_server_connection(self):
        import os

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        username = os.environ["FME_CONNECTION_USERNAME"]
        password = os.environ["FME_CONNECTION_PASSWORD"]

        payload = {
            "name": "RF_FME_CONNECTION",
            "category": "basic",
            "type": "FME Server",
            "authenticationMethod": "basic",
            "username": username,
            "password": password
        }

        response = self.session.post(
            f"{self.base_url}/connections",
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        if response.status_code not in (200, 201):
            raise AssertionError(
                f"Connection creation returned HTTP "
                f"{response.status_code}"
            )

        return {
            "name": "RF_FME_CONNECTION",
            "http_status": response.status_code,
            "created": True
        }

    
    @keyword("Inspect Saved FME Connection")
    def inspect_saved_fme_connection(self):
        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        response = self.session.get(
            f"{self.base_url}/connections",
            params={"limit": 100},
            timeout=30
        )
        response.raise_for_status()

        data = response.json()
        items = data.get("items", [])

        connection = next(
            (item for item in items
             if item.get("name") == "RF_FME_CONNECTION"),
            None
        )

        if connection is None:
            raise AssertionError("Connection not found")

        # Display keys and types, never secret values.
        def describe(value):
            if isinstance(value, dict):
                return {key: describe(val)
                        for key, val in value.items()}
            if isinstance(value, list):
                return "list"
            return type(value).__name__

        result = describe(connection)
        print("Connection response structure:", result)
        return result

    
    
    @keyword("Update FME Flow Web Connection")
    def update_fme_flow_web_connection(self):
        import os
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("FME Flow session not initialized")

        name = "RF_FME_CONNECTION"

        username = os.environ["FME_CONNECTION_USERNAME"]
        password = os.environ["FME_CONNECTION_PASSWORD"]

        payload = {
            "category": "token",
            "authenticationMethod": "basic",
            "username": username,
            "password": password
        }

        url = (
            f"{self.base_url}/connections/"
            f"{quote(name, safe='')}"
        )

        response = self.session.put(
            url,
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        if response.status_code not in (200, 204):
            raise AssertionError(
                f"Connection update failed: "
                f"HTTP {response.status_code}"
            )

        return {
            "name": name,
            "updated": True,
            "http_status": response.status_code
        }


    
    @keyword("Inspect Connection API Definitions")
    def inspect_connection_api_definitions(self):
        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        response = self.session.get(
            f"{self.base_url}/v3/api-docs",
            timeout=30
        )
        response.raise_for_status()

        spec = response.json()

        for path, operations in spec.get("paths", {}).items():
            if (
                "connection" in path.lower()
                or "webservice" in path.lower()
            ):
                methods = [
                    method.upper()
                    for method in operations
                    if method.lower() in (
                        "get", "post", "put",
                        "patch", "delete"
                    )
                ]
                print(path, ":", ", ".join(methods))

        return True

    
    @keyword("Inspect Connection API Definitions")
    def inspect_connection_api_definitions(self):
        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        response = self.session.get(
            f"{self.base_url}/v3/api-docs",
            timeout=30
        )
        response.raise_for_status()

        spec = response.json()

        for path, operations in spec.get("paths", {}).items():
            if (
                "connection" in path.lower()
                or "webservice" in path.lower()
            ):
                methods = [
                    method.upper()
                    for method in operations
                    if method.lower() in (
                        "get", "post", "put",
                        "patch", "delete"
                    )
                ]
                logger.console(
                    f"{path}: {', '.join(methods)}"
                )

        return True

    
    @keyword("Verify Saved FME Connection Configuration")
    def verify_saved_connection_configuration(self):
        import os
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Not connected")

        name = "RF_FME_CONNECTION"

        response = self.session.get(
            f"{self.base_url}/connections/{quote(name, safe='')}",
            timeout=30
        )
        response.raise_for_status()

        data = response.json()

        expected_username = os.environ.get(
            "FME_CONNECTION_USERNAME"
        )

        result = {
            "name": data.get("name"),
            "category": data.get("category"),
            "type": data.get("type"),
            "authentication_method": data.get(
                "authenticationMethod"
            ),
            "username_matches": (
                bool(expected_username)
                and data.get("username") == expected_username
            ),
            "url_field_present": (
                "url" in data or "serverUrl" in data
            )
        }

        return result


    
    @keyword("Create FME Token Connection")
    def create_fme_token_connection(self):
        import os

        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        token = os.environ["FME_CONNECTION_TOKEN"]

        payload = {
            "name": "RF_FME_CONNECTION",
            "category": "token",
            "type": "FME Flow",
            "accessToken": token,
            "parameters": {}
        }

        response = self.session.post(
            f"{self.base_url}/connections",
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        if response.status_code not in (200, 201):
            raise AssertionError(
                f"Connection creation failed: HTTP {response.status_code}"
            )

        return {
            "name": payload["name"],
            "category": payload["category"],
            "http_status": response.status_code
        }


    
    
    @keyword("Create FME Flow API Token")
    def create_fme_flow_api_token(self):
        from uuid import uuid4

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        # Unique name for every test execution
        token_name = (
            f"RF_E2E_TOKEN_{uuid4().hex[:12]}"
        )

        payload = {
            "name": token_name,
            "description": "Robot Framework E2E testing",
            "enabled": True,
            "customPermissions": False,
            "secondsToExpiry": 604800
        }

        response = self.session.post(
            f"{self.base_url}/tokens",
            json=payload,
            timeout=30,
            allow_redirects=False
        )

        if response.status_code not in (200, 201):
            raise AssertionError(
                f"Token creation failed: "
                f"HTTP {response.status_code}"
            )

        data = response.json()
        token = data.get("token")

        if not token:
            raise AssertionError(
                "API returned no token secret"
            )

        # Secret only remains inside the Python library
        self.connection_token = token
        self.created_token_name = token_name

        return {
            "name": token_name,
            "created": True,
            "http_status": response.status_code
        }

    
    
    @keyword("Create FME Token Web Connection")
    def create_fme_token_web_connection(self):
        import os

        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        token = getattr(self, "connection_token", None)

        if not token:
            raise RuntimeError(
                "No API token found. Generate a token first."
            )

        username = os.environ["FME_CONNECTION_USERNAME"]
        password = os.environ["FME_CONNECTION_PASSWORD"]

        server_url = os.environ.get(
            "FME_CONNECTION_SERVER_URL",
            "https://tst-fmeflow.intranet.rijkswaterstaat.nl/fmeserver"
        ).rstrip("/")

        name = "RF_FME_CONNECTION"

        payload = {
            "name": name,
            "category": "token",
            "type": "FME Server",
            "accessToken": token,
            "parameters": {
                "FME_SERVER_SERVER": server_url,
                "FME_SERVER_AUTHENTICATION_METHOD": "BASIC",
                "FME_SERVER_USERNAME": username,
                "FME_SERVER_PASSWORD": password
            }
        }

        # Never print payload, response body, or token.
        response = self.session.post(
            f"{self.base_url}/connections",
            json=payload,
            timeout=60,
            allow_redirects=False
        )

        if response.status_code not in (200, 201):
            raise AssertionError(
                "Connection creation failed: "
                f"HTTP {response.status_code}"
            )

        return {
            "name": name,
            "category": "token",
            "http_status": response.status_code,
            "created": True
        }


    @keyword("Inspect FME Flow Service Fields")
    def inspect_fme_flow_service_fields(self):
        if self.session is None:
            raise RuntimeError("Not connected")

        response = self.session.get(
            f"{self.base_url}/webservices",
            timeout=30
        )
        response.raise_for_status()

        data = response.json()
        items = (
            data.get("items", [])
            if isinstance(data, dict) else data
        )

        service = next(
            (
                item for item in items
                if item.get("name") == "FME Flow"
            ),
            None
        )

        if service is None:
            raise AssertionError(
                "FME Flow web service not found"
            )

        def structure(value):
            if isinstance(value, dict):
                return {
                    key: structure(val)
                    for key, val in value.items()
                }
            if isinstance(value, list):
                return [structure(value[0])] if value else []
            return type(value).__name__

        return structure(service)

    
    @keyword("Inspect FME Service Configuration")
    def inspect_fme_service_configuration(self):
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        results = {}

        for name in ("FME Flow", "FME Server"):
            response = self.session.get(
                f"{self.base_url}/webservices/"
                f"{quote(name, safe='')}",
                timeout=30,
                allow_redirects=False
            )

            info = {
                "http_status": response.status_code
            }

            if response.status_code == 200:
                data = response.json()

                # Only output field names, not their values.
                info["fields"] = sorted(data.keys())

                for key in (
                    "parameters",
                    "connectionParameters",
                    "authenticationParameters"
                ):
                    value = data.get(key)

                    if isinstance(value, dict):
                        info[key] = sorted(value.keys())
                    elif isinstance(value, list):
                        info[key] = [
                            sorted(v.keys())
                            for v in value
                            if isinstance(v, dict)
                        ]

            results[name] = info

        return results

    
    @keyword("Discover FME Server Connection Parameters")
    def discover_fme_server_connection_parameters(self):
        if self.session is None:
            raise RuntimeError("Not connected to FME Flow")

        response = self.session.get(
            f"{self.base_url}/webservices/FME%20Server",
            timeout=30
        )
        response.raise_for_status()

        service = response.json()
        parameters = service.get("parameters", [])

        results = []

        for parameter in parameters:
            # Only safe configuration metadata.
            info = {
                "name": parameter.get("name"),
                "prompt": parameter.get("prompt"),
                "required": parameter.get("required"),
                "type": parameter.get("type"),
                "valueType": parameter.get("valueType"),
                "visibility": parameter.get("visibility"),
            }

            choice_settings = parameter.get(
                "choiceSettings", {}
            )

            if isinstance(choice_settings, dict):
                # Only report whether choices are defined.
                info["hasChoices"] = bool(choice_settings)

            results.append(info)

        return {
            "service": service.get("name"),
            "category": service.get("category"),
            "parameters": results
        }
