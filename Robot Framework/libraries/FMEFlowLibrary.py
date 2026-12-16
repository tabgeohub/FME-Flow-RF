
import os
import requests
from requests.auth import HTTPBasicAuth
from robot.api.deco import keyword
from urllib.parse import quote
from robot.api.deco import keyword

class FMEFlowLibrary:

    ROBOT_LIBRARY_SCOPE = "SUITE"

    def __init__(self):
        self.session = None
        self.base_url = None

    @keyword("Check FME Flow Connection")
    def check_connection(self):
        url = os.environ.get(
            "FME_URL",
            "https://tst-fmeflow.intranet.rijkswaterstaat.nl"
        ).rstrip("/")

        username = os.environ.get("FME_USERNAME")
        password = os.environ.get("FME_PASSWORD")

        if not username or not password:
            raise AssertionError(
                "FME_USERNAME or FME_PASSWORD is missing"
            )

        # Use a corporate CA bundle if required.
        ca_bundle = os.environ.get("FME_CA_BUNDLE")
        verify = ca_bundle if ca_bundle else True

        with requests.Session() as session:
            # Avoid corporate proxy for internal FME Flow
            session.trust_env = False

            session.auth = HTTPBasicAuth(
                username, password
            )
            session.headers.update({
                "Accept": "application/json"
            })

            response = session.get(
                f"{url}/fmeapiv4/repositories",
                timeout=30,
                verify=verify,
                allow_redirects=False
            )

            if response.status_code != 200:
                raise AssertionError(
                    f"FME Flow API returned HTTP "
                    f"{response.status_code}"
                )

            if "application/json" not in response.headers.get(
                "Content-Type", ""
            ):
                raise AssertionError(
                    "Expected JSON from FME Flow API"
                )

            data = response.json()
            if not isinstance(data, dict) or "items" not in data:
                raise AssertionError(
                    "Unexpected repositories response structure"
                )

            return {
                "status": response.status_code,
                "repository_count": data.get("totalCount", 0)
            }
    
    @keyword("Create FME Repository Directly")
    def create_fme_repository_directly(
        self,
        name,
        description="Robot Framework test repository"
    ):
        if self.session is None:
            raise RuntimeError(
                "Not connected to FME Flow"
            )

        payload = {
            "name": name,
            "description": description
        }

        response = self.session.post(
            f"{self.base_url}/repositories",
            json=payload,
            timeout=30,
            allow_redirects=False
        )

        status = response.status_code

        if status in (200, 201):
            result = "CREATED"

        elif status == 409:
            result = "ALREADY_EXISTS"

        elif status == 403:
            raise AssertionError(
                "Repository creation denied (403). "
                "Check Repositories > Create permission."
            )

        elif status == 401:
            raise AssertionError(
                "Authentication rejected (401)."
            )

        else:
            raise AssertionError(
                f"Repository creation failed: HTTP {status}. "
                f"Response: {response.text[:300]}"
            )

        return {
            "name": name,
            "status": result,
            "http_status": status
        }
    
    @keyword("Verify FME Repository Exists")
    def verify_fme_repository_exists(self, name):
        url = os.environ.get(
            "FME_URL",
            "https://tst-fmeflow.intranet.rijkswaterstaat.nl"
        ).rstrip("/")

        username = os.environ.get("FME_USERNAME")
        password = os.environ.get("FME_PASSWORD")
        verify = os.environ.get("FME_CA_BUNDLE") or True

        if not username or not password:
            raise AssertionError("Missing FME credentials")

        with requests.Session() as session:
            session.trust_env = False
            session.auth = HTTPBasicAuth(username, password)

            response = session.get(
                f"{url}/fmeapiv4/repositories/"
                f"{quote(name, safe='')}",
                timeout=30,
                verify=verify
            )

            if response.status_code != 200:
                raise AssertionError(
                    f"Repository '{name}' not accessible. "
                    f"HTTP {response.status_code}"
                )

            return True
    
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

    @keyword("Get FME Repository Status")
    def get_fme_repository_status(self, name):
        from urllib.parse import quote

        response = self.session.get(
            f"{self.base_url}/repositories/{quote(name, safe='')}",
            timeout=30
        )
        return response.status_code

    @keyword("Disconnect From FME Flow")
    def disconnect_from_fme_flow(self):
        if hasattr(self, "session"):
            self.session.close()
    
    @keyword("Check Repository API Permissions")
    def check_repository_api_permissions(self, name):
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        endpoints = {
            "List repositories": "/repositories",
            "Get repository": (
                "/repositories/" + quote(name, safe="")
            )
        }

        results = {}

        for label, path in endpoints.items():
            response = self.session.get(
                self.base_url + path,
                timeout=30,
                allow_redirects=False
            )

            results[label] = {
                "status": response.status_code,
                "content_type": response.headers.get(
                    "Content-Type", ""
                ),
                "error": response.text[:300]
                    if response.status_code >= 400 else ""
            }

        return results

    
    @keyword("Upload FME Workspace")
    def upload_fme_workspace(self, repository, workspace_path):
        from pathlib import Path
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        path = Path(workspace_path).resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"Workspace not found: {path}"
            )

        if path.suffix.lower() != ".fmw":
            raise ValueError("Expected an FME .fmw workspace")

        repository_encoded = quote(repository, safe="")
        url = (
            f"{self.base_url}/repositories/"
            f"{repository_encoded}/items/upload"
        )

        # Default to no overwrite for safe repeated tests
        with path.open("rb") as workspace_file:
            response = self.session.post(
                url,
                params={"overwrite": "false"},
                files={
                    "files": (
                        path.name,
                        workspace_file,
                        "application/octet-stream"
                    )
                },
                timeout=120
            )

        if response.status_code not in (200, 201, 204):
            raise AssertionError(
                f"Workspace upload failed: "
                f"HTTP {response.status_code} "
                f"{response.text[:500]}"
            )

        return {
            "workspace": path.name,
            "repository": repository,
            "status": response.status_code
        }

    @keyword("Verify FME Workspace Exists")
    def verify_fme_workspace_exists(self, repository, workspace):
        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        repository_encoded = quote(repository, safe="")
        workspace_encoded = quote(workspace, safe="")

        response = self.session.get(
            f"{self.base_url}/repositories/"
            f"{repository_encoded}/items/{workspace_encoded}",
            timeout=30
        )

        if response.status_code != 200:
            raise AssertionError(
                f"Workspace verification failed: "
                f"HTTP {response.status_code}"
            )

        return True
    
    @keyword("Delete FME Repository")
    def delete_fme_repository(self, name, confirm=False):

        from urllib.parse import quote

        if self.session is None:
            raise RuntimeError("Connect to FME Flow first")

        # Prevent deleting other repositories
        allowed_repository = "RobotFramework_E2E_Test"

        if name != allowed_repository:
            raise ValueError(
                f"Deletion is only allowed for {allowed_repository}"
            )

        if str(confirm).lower() != "true":
            raise ValueError(
                "Deletion requires confirm=True"
            )

        url = (
            f"{self.base_url}/repositories/"
            f"{quote(name, safe='')}"
        )

        response = self.session.delete(
            url,
            timeout=30,
            allow_redirects=False
        )

        if response.status_code not in (200, 202, 204):
            raise AssertionError(
                f"Repository deletion failed: "
                f"HTTP {response.status_code} "
                f"{response.text[:300]}"
            )

        return {
            "repository": name,
            "status": "DELETED",
            "http_status": response.status_code
        }
