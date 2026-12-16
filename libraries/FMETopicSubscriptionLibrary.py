"""Robot Framework keywords for FME Flow V4 topics and workspace subscriptions.

Authentication uses existing FME_USERNAME / FME_PASSWORD environment variables.
Internal URL bypasses proxy; optional FME_CA_BUNDLE provides corporate CA trust.
"""
import os
from urllib.parse import quote

import requests
from requests.auth import HTTPBasicAuth
from robot.api.deco import keyword


class FMETopicSubscriptionLibrary:
    ROBOT_LIBRARY_SCOPE = "SUITE"

    def __init__(self):
        self.session = None
        self.base_url = None

    @keyword("Connect To FME Flow Notifications")
    def connect(self):
        username = os.environ.get("FME_USERNAME")
        password = os.environ.get("FME_PASSWORD")
        if not username or not password:
            raise AssertionError("FME_USERNAME and FME_PASSWORD are required")
        host = os.environ.get(
            "FME_URL", "https://tst-fmeflow.intranet.rijkswaterstaat.nl"
        ).rstrip("/")
        self.base_url = host + "/fmeapiv4"
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.auth = HTTPBasicAuth(username, password)
        self.session.headers.update({"Accept": "application/json"})
        self.session.verify = os.environ.get("FME_CA_BUNDLE") or True
        response = self.session.get(self.base_url + "/topics", timeout=30)
        self._require(response, (200,), "List topics")

    @keyword("Disconnect From FME Flow Notifications")
    def disconnect(self):
        if self.session is not None:
            self.session.close()
            self.session = None

    def _request(self, method, path, **kwargs):
        if self.session is None:
            raise AssertionError("Run Connect To FME Flow Notifications first")
        return self.session.request(method, self.base_url + path,
                                    timeout=45, allow_redirects=False, **kwargs)

    
    
    
    def _list_items(self, path):
        items = []
        offset = 0
        limit = 100

        while True:
            response = self._request(
                "GET",
                path,
                params={"limit": limit, "offset": offset}
            )
            self._require(response, (200,), f"List {path}")

            data = response.json()

            if isinstance(data, list):
                items.extend(data)
                break

            page = data.get("items", [])
            items.extend(page)

            if not page or len(items) >= data.get(
                "totalCount", len(items)
            ):
                break

            offset += len(page)

        return items

    @staticmethod
    def _require(response, expected, action):
        if response.status_code not in expected:
            # Deliberately do not log request/response bodies, which may contain secrets.
            raise AssertionError(f"{action}: HTTP {response.status_code}; expected {expected}")

    @staticmethod
    def _encoded(name):
        return quote(name, safe="")

   
    @keyword("Ensure E2E Topic Exists")
    def ensure_topic(self, name="RF_E2E_TOPIC"):
        if name != "RF_E2E_TOPIC":
            raise AssertionError("Unexpected topic name")

        topics = self._list_items("/topics")

        if any(t.get("name") == name for t in topics):
            return {"name": name, "result": "EXISTS"}

        response = self._request(
            "POST",
            "/topics",
            json={
                "name": name,
                "description": "Robot Framework E2E topic"
            }
        )

        self._require(
            response, (200, 201), "Create topic"
        )

        return {"name": name, "result": "CREATED"}


    @keyword("Verify E2E Topic")
    def verify_topic(self, name="RF_E2E_TOPIC"):
        r = self._request("GET", "/topics/" + self._encoded(name))
        self._require(r, (200,), "Read topic")
        data = r.json()
        if data.get("name") != name:
            raise AssertionError("Topic name mismatch")
        return {"name": name, "verified": True}

    
    @keyword("Ensure E2E Workspace Subscription Exists")
    def ensure_workspace_subscription(
        self,
        name="RF_E2E_SUBSCRIPTION",
        topic="RF_E2E_TOPIC",
        repository="RobotFramework_E2E_Test",
        workspace="E2E_SubscriptionReceiver.fmw",
        reader_parameter="NOTIFICATION_FILE"
    ):
        if name != "RF_E2E_SUBSCRIPTION":
            raise AssertionError("Unexpected subscription name")

        if topic != "RF_E2E_TOPIC":
            raise AssertionError("Unexpected topic name")

        # Check topic before configuring subscription
        topics = self._list_items("/topics")

        if not any(t.get("name") == topic for t in topics):
            raise AssertionError(
                f"Required topic {topic} is not visible"
            )

        subscriptions = self._list_items("/subscriptions")

        if any(s.get("name") == name for s in subscriptions):
            return {"name": name, "result": "EXISTS"}

        payload = {
            "name": name,
            "subscriberName": "workspace",
            "topics": [topic],
            "repository": repository,
            "workspace": workspace,
            "publishedReaderOverride": reader_parameter
        }

        response = self._request(
            "POST",
            "/subscriptions",
            json=payload
        )

        self._require(
            response,
            (200, 201),
            "Create workspace subscription"
        )

        return {"name": name, "result": "CREATED"}

    
    
    @keyword("Verify E2E Subscription Configuration")
    def verify_subscription_configuration(self):
        from urllib.parse import quote

        name = "RF_E2E_SUBSCRIPTION"

        response = self._request(
            "GET",
            f"/subscriptions/{quote(name, safe='')}"
        )

        self._require(
            response,
            (200,),
            "Read subscription"
        )

        data = response.json()

        expected = {
            "name": "RF_E2E_SUBSCRIPTION",
            "subscriberName": "workspace",
            "repository": "RobotFramework_E2E_Test",
            "workspace": "E2E_SubscriptionReceiver.fmw",
            "publishedReaderOverride": "NOTIFICATION_FILE"
        }

        for field, value in expected.items():
            if data.get(field) != value:
                raise AssertionError(
                    f"Subscription mismatch in '{field}': "
                    f"expected {value!r}, got {data.get(field)!r}"
                )

        if "RF_E2E_TOPIC" not in data.get("topics", []):
            raise AssertionError(
                "Subscription is not linked to RF_E2E_TOPIC"
            )

        # Enabled state is not present in this API response.
        enabled = data.get("enabled", None)

        if enabled is False:
            raise AssertionError(
                "Subscription is explicitly disabled"
            )

        return {
            "name": name,
            "verified": True,
            "enabled": enabled,
            "enabled_verified": enabled is not None
        }



    
    @keyword("Diagnose Topic Subscription Permissions")
    def diagnose_permissions(self):
        results = {}

        endpoints = {
            "List topics": "/topics",
            "Get topic": "/topics/RF_E2E_TOPIC",
            "List subscriptions": "/subscriptions",
            "Get subscription": (
                "/subscriptions/RF_E2E_SUBSCRIPTION"
            )
        }

        for label, path in endpoints.items():
            response = self._request("GET", path)

            info = {
                "status": response.status_code,
                "content_type": response.headers.get(
                    "Content-Type", ""
                )
            }

            if response.status_code == 200 and label.startswith("List"):
                data = response.json()
                items = (
                    data.get("items", [])
                    if isinstance(data, dict) else data
                )

                info["count"] = len(items)
                info["target_visible"] = any(
                    item.get("name") == (
                        "RF_E2E_TOPIC"
                        if label == "List topics"
                        else "RF_E2E_SUBSCRIPTION"
                    )
                    for item in items
                    if isinstance(item, dict)
                )

            results[label] = info

        return results

    
    @keyword("Inspect E2E Subscription Details")
    def inspect_subscription_details(self):
        from urllib.parse import quote

        name = "RF_E2E_SUBSCRIPTION"

        # Read detailed subscription configuration
        response = self._request(
            "GET",
            f"/subscriptions/{quote(name, safe='')}"
        )

        if response.status_code != 200:
            raise AssertionError(
                f"Subscription detail request returned "
                f"HTTP {response.status_code}"
            )

        data = response.json()

        # Only expose non-secret configuration fields
        fields = [
            "name",
            "subscriberName",
            "topics",
            "repository",
            "workspace",
            "publishedReaderOverride",
            "publishedParameters",
            "enabled"
        ]

        result = {
            field: data.get(field, "<NOT RETURNED>")
            for field in fields
        }

        return result

    
    @keyword("Publish E2E Test ID")
    def publish_e2e_test_id(self):
        from uuid import uuid4
        from datetime import datetime, timezone
        from urllib.parse import quote

        test_id = (
            "RF_TEST_"
            + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            + "_"
            + uuid4().hex[:8]
        )

        topic = "RF_E2E_TOPIC"

        # subscriber_content carries the plain-text Test ID.
        payload = {
            "subscriber_content": test_id
        }

        response = self._request(
            "POST",
            f"/topics/{quote(topic, safe='')}/message",
            json=payload
        )

        if response.status_code not in (200, 201, 202, 204):
            raise AssertionError(
                f"Notification publishing failed: "
                f"HTTP {response.status_code} "
                f"{response.text[:300]}"
            )

        return {
            "topic": topic,
            "test_id": test_id,
            "http_status": response.status_code,
            "published": True
        }
