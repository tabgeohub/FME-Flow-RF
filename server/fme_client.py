from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests
from requests.auth import HTTPBasicAuth


SECRET_KEYS = {
    "password",
    "token",
    "accessToken",
    "accesstoken",
    "authorization",
    "secret",
    "apiKey",
    "apikey",
}


def normalize_host(url: str) -> str:
    host = (url or "").strip().rstrip("/")
    if host.endswith("/fmeserver"):
        host = host[: -len("/fmeserver")]
    if host.endswith("/fmeapiv4"):
        host = host[: -len("/fmeapiv4")]
    return host


def sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in {k.lower() for k in SECRET_KEYS}:
                cleaned[key] = "***"
            else:
                cleaned[key] = sanitize(item)
        return cleaned
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value


class FMEError(Exception):
    def __init__(self, message: str, http_status: Optional[int] = None, hint: str = ""):
        super().__init__(message)
        self.message = message
        self.http_status = http_status
        self.hint = hint


def hint_for_status(status: int) -> str:
    if status == 401:
        return "Check the username, password, and that the API path is /fmeapiv4 (not /fmeserver/fmeapiv4)."
    if status == 403:
        return "The account reached FME Flow, but is missing permission for this action. Ask an administrator to review access."
    if status == 404:
        return "The named item was not found, or this FME Flow version does not expose that endpoint."
    if status == 409:
        return "An item with this name already exists. Open it, or choose a different name."
    if status >= 500:
        return "FME Flow returned a server error. Retry in a moment, or inspect the FME Flow logs."
    return ""


DEFAULT_HTTP_PROXY = "http://webproxy.rws.nl:8080"
DEFAULT_HTTPS_PROXY = "http://webproxy.rws.nl:8080"


class FMEClient:
    def __init__(
        self,
        url: str,
        username: str,
        password: str,
        ca_bundle: Optional[str] = None,
        use_proxy: bool = False,
        http_proxy: Optional[str] = None,
        https_proxy: Optional[str] = None,
        bypass_proxy: bool = False,
    ):
        if not username or not password:
            raise FMEError("Username and password are required.")
        host = normalize_host(url or "https://tst-fmeflow.intranet.rijkswaterstaat.nl")
        self.host = host
        self.base_url = host + "/fmeapiv4"
        self.session = requests.Session()
        # Ignore inherited env proxies; only the values from the console are used.
        self.session.trust_env = False
        self.session.auth = HTTPBasicAuth(username, password)
        self.session.headers.update({"Accept": "application/json"})
        self.session.verify = ca_bundle or True
        self.using_proxy = bool(use_proxy) and not bool(bypass_proxy)
        self._proxy_config = {
            "http": (http_proxy or DEFAULT_HTTP_PROXY).strip(),
            "https": (https_proxy or DEFAULT_HTTPS_PROXY).strip(),
        }
        if self.using_proxy:
            self.session.proxies.update({key: value for key, value in self._proxy_config.items() if value})

    def close(self) -> None:
        self.session.close()

    def _disable_proxy(self) -> None:
        self.using_proxy = False
        self.session.proxies.clear()

    def _send(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        return self.session.request(method, self.base_url + path, **kwargs)

    def request(
        self,
        method: str,
        path: str,
        expected: Optional[Tuple[int, ...]] = None,
        action: str = "FME request",
        **kwargs: Any,
    ) -> requests.Response:
        kwargs.setdefault("timeout", 45)
        kwargs.setdefault("allow_redirects", False)
        try:
            response = self._send(method, path, **kwargs)
        except requests.exceptions.SSLError as exc:
            raise FMEError(
                f"TLS verification failed: {exc}",
                hint="Ask IT for the corporate CA PEM bundle and paste its path in Connection settings.",
            ) from exc
        except (requests.exceptions.ProxyError, requests.exceptions.ConnectionError) as exc:
            if self.using_proxy:
                self._disable_proxy()
                try:
                    response = self._send(method, path, **kwargs)
                except requests.exceptions.RequestException as retry_exc:
                    raise FMEError(
                        f"Could not reach FME Flow via proxy or directly: {retry_exc}",
                        hint=(
                            "webproxy.rws.nl could not be used, and a direct connection also failed. "
                            "Tick Bypass proxy for this FME host if FME is on the intranet, "
                            "and check VPN or DNS."
                        ),
                    ) from retry_exc
            else:
                raise FMEError(
                    f"Could not reach FME Flow: {exc}",
                    hint="Confirm the FME URL, VPN, and whether the RWS proxy should be enabled.",
                ) from exc
        except OSError as exc:
            raise FMEError(
                f"Could not reach FME Flow: {exc}",
                hint="Check the CA bundle path and that Python can open outbound HTTPS connections.",
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise FMEError(f"Could not reach FME Flow: {exc}") from exc

        if expected is not None and response.status_code not in expected:
            raise FMEError(
                f"{action}: HTTP {response.status_code}",
                http_status=response.status_code,
                hint=hint_for_status(response.status_code),
            )
        return response

    def json(self, response: requests.Response, action: str = "FME request") -> Any:
        try:
            return response.json()
        except ValueError as exc:
            raise FMEError(f"{action}: FME Flow did not return JSON") from exc

    def list_items(self, path: str, timeout: int = 45) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        offset = 0
        limit = 100
        while True:
            response = self.request(
                "GET",
                path,
                expected=(200,),
                action=f"List {path}",
                params={"limit": limit, "offset": offset},
                timeout=timeout,
            )
            data = self.json(response, f"List {path}")
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
            if not isinstance(data, dict):
                raise FMEError(f"Unexpected list response for {path}")
            page = data.get("items", [])
            if not isinstance(page, list):
                raise FMEError(f"Unexpected items payload for {path}")
            items.extend(item for item in page if isinstance(item, dict))
            offset += len(page)
            total = data.get("totalCount")
            if not page or (total is not None and offset >= int(total)) or len(page) < limit:
                return items

    def list_items_with_status(self, path: str, status: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        offset = 0
        limit = 100
        while True:
            response = self.request(
                "GET",
                path,
                expected=(200,),
                action=f"List {path} status={status}",
                params={"limit": limit, "offset": offset, "status": status},
            )
            data = self.json(response, f"List {path}")
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
            page = data.get("items", []) if isinstance(data, dict) else []
            items.extend(item for item in page if isinstance(item, dict))
            offset += len(page)
            total = data.get("totalCount") if isinstance(data, dict) else None
            if not page or (total is not None and offset >= int(total)) or len(page) < limit:
                return items

    @staticmethod
    def encoded(name: str) -> str:
        return quote(name, safe="")
