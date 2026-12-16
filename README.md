# FME Flow REST API Testing with Robot Framework

This project uses **Robot Framework**, **Python**, and **VS Code** to test an internal FME Flow environment through REST API V4 using a username and password.

## 1. Environment

| Setting | Value |
|---|---|
| Workspace | `D:\Data\IVP` |
| OS / terminal | Windows / PowerShell in VS Code |
| Python | 3.9.4 (via `py`) |
| Virtual environment | `.venv` |
| FME API base URL | `https://tst-fmeflow.intranet.rijkswaterstaat.nl/fmeapiv4` |
| Authentication | HTTP Basic Auth, over HTTPS |

**Important:** The working API endpoint is `/fmeapiv4/repositories`, **not** `/fmeserver/fmeapiv4/repositories`. A previous request to the former returned HTTP 200 with `{"totalCount":0,"limit":100,"offset":0,"items":[]}`. Zero repositories may reflect permissions or an empty list; a 200 alone does not conclusively prove credentials were required.

## 2. Set up Python in VS Code

Check Python:

```powershell
py --version
```

Create and activate a virtual environment in your workspace:

```powershell
cd D:\Data\IVP
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Use **Ctrl+Shift+P → Python: Select Interpreter** and select `D:\Data\IVP\.venv\Scripts\python.exe`.

If activation is blocked, use `.\.venv\Scripts\python.exe` directly in the commands below.

## 3. Install dependencies

The initial Python 3.9.4 installation could not resolve the `truststore` package. Install the packages without it:

```powershell
python -m pip install "robotframework==7.1.1" "robotframework-requests==0.9.7" requests "pandas<2.1"
python -m robot --version
```

The correct module command is `python -m robot`, **not** `python -m robotframework`.

### Package downloads via corporate proxy

Only if your network needs it, set the proxy for the **current terminal** (use the actual proxy provided by IT):

```powershell
$env:HTTP_PROXY = "http://YOUR_PROXY_HOST:PORT"
$env:HTTPS_PROXY = "http://YOUR_PROXY_HOST:PORT"
python -m pip install "robotframework==7.1.1" "robotframework-requests==0.9.7" requests "pandas<2.1"
```

Inspect the current settings:

```powershell
Get-ChildItem Env:*proxy*
netsh winhttp show proxy
```

Do not embed proxy passwords in source files or pip config.

## 4. Project structure

```text
D:\Data\IVP\
├── .venv\
├── libraries\
│   └── FMEFlowLibrary.py
├── tests\
│   └── 01_connection.robot
├── results\
├── test_connection.py
└── README.md
```

## 5. Understand the proxy error

An initial Robot Framework execution failed with:

```text
ProxyError: Unable to connect to proxy
SSLEOFError: EOF occurred in violation of protocol
```

This suggests Python tried to access the internal FME host through a proxy that could not complete the connection. **First test direct access; do not disable TLS certificate verification.**

For a host-specific bypass in the current PowerShell terminal:

```powershell
$env:NO_PROXY = "tst-fmeflow.intranet.rijkswaterstaat.nl"
```

This keeps proxies available for other hosts. Alternatively, `session.trust_env = False` ignores environment proxy settings for that Requests session (and also ignores some other environment settings, so configure certificates explicitly if needed).

## 6. Test direct connection in Python

Create `test_connection.py`:

```python
import getpass
import os
import requests
from requests.auth import HTTPBasicAuth

URL = "https://tst-fmeflow.intranet.rijkswaterstaat.nl/fmeapiv4/repositories"
username = input("FME username: ")
password = getpass.getpass("FME password: ")

with requests.Session() as session:
    session.trust_env = False  # Direct internal connection, no inherited proxy
    session.auth = HTTPBasicAuth(username, password)
    session.headers.update({"Accept": "application/json"})

    # If necessary, specify an IT-provided PEM bundle with FME_CA_BUNDLE.
    verify = os.environ.get("FME_CA_BUNDLE") or True
    try:
        response = session.get(URL, timeout=30, verify=verify, allow_redirects=False)
        print("HTTP status:", response.status_code)
        print("Content type:", response.headers.get("Content-Type"))
        print("Response preview:", response.text[:500])
    except requests.exceptions.RequestException as exc:
        print("Connection failed:", type(exc).__name__, str(exc))
```

Run:

```powershell
python test_connection.py
```

Expected successful result: HTTP `200`, `application/json`. If you get a certificate verification error, ask IT for the corporate CA PEM bundle and set:

```powershell
$env:FME_CA_BUNDLE = "C:\certificates\rws-ca-bundle.pem"
```

**Do not use `verify=False` for username/password calls.**

## 7. Reusable Robot Framework Python library

Create `libraries/FMEFlowLibrary.py`:

```python
import os
import requests
from requests.auth import HTTPBasicAuth
from robot.api.deco import keyword


class FMEFlowLibrary:
    @keyword("Check FME Flow Connection")
    def check_connection(self):
        host = os.environ.get(
            "FME_URL", "https://tst-fmeflow.intranet.rijkswaterstaat.nl"
        ).rstrip("/")
        username = os.environ.get("FME_USERNAME")
        password = os.environ.get("FME_PASSWORD")
        if not username or not password:
            raise AssertionError("FME_USERNAME or FME_PASSWORD is missing")

        verify = os.environ.get("FME_CA_BUNDLE") or True
        with requests.Session() as session:
            session.trust_env = False
            session.auth = HTTPBasicAuth(username, password)
            session.headers.update({"Accept": "application/json"})
            response = session.get(
                f"{host}/fmeapiv4/repositories",
                timeout=30,
                verify=verify,
                allow_redirects=False,
            )
            if response.status_code != 200:
                raise AssertionError(f"FME Flow API returned HTTP {response.status_code}")
            if "application/json" not in response.headers.get("Content-Type", ""):
                raise AssertionError("FME Flow did not return JSON")
            payload = response.json()
            if not isinstance(payload, dict) or "items" not in payload:
                raise AssertionError("Unexpected API response structure")
            return {
                "status": response.status_code,
                "repository_count": payload.get("totalCount", 0),
            }
```

Create `tests/01_connection.robot`:

```robotframework
*** Settings ***
Documentation    FME Flow connection tests
Library    ../libraries/FMEFlowLibrary.py

*** Test Cases ***
TC01 - Connect To FME Flow
    [Documentation]    Verify access to FME Flow REST API V4
    ${result}=    Check FME Flow Connection
    Should Be Equal As Integers    ${result}[status]    200
    Log    FME Flow API connection successful
    Log    Visible repositories: ${result}[repository_count]
```

## 8. Set credentials and run the test

Set the username and enter the password without echoing it:

```powershell
$env:FME_USERNAME = "YOUR_USERNAME"
$securePassword = Read-Host "FME password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:FME_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}
```

Environment variables remain available to child processes for this terminal session; they are not a secrets vault. Avoid shared terminals and clear them when finished.

Run:

```powershell
python -m robot -d results tests/01_connection.robot
```

View `results/report.html` and `results/log.html`.

## 9. Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| `python` not recognized | Python not on PATH | Use `py` to create `.venv`, activate it, or call `.venv\Scripts\python.exe` |
| `No module named robot` | Dependencies not installed into active interpreter | Install with `python -m pip`; check selected interpreter |
| `ProxyError` / `SSLEOFError` | Requests using an unsuitable proxy | Set `NO_PROXY` for internal host or set `session.trust_env = False` |
| `SSLCertVerificationError` | Corporate CA not trusted | Use approved CA bundle via `FME_CA_BUNDLE` |
| `401` with HTML | Wrong path or authentication handling | Confirm `/fmeapiv4`, not `/fmeserver/fmeapiv4` |
| `401` with correct API path | Authentication rejected | Check Basic Auth support, identity provider and permissions |
| `403` | Authorization issue | Ask administrator to review permissions |
| `200` with `totalCount: 0` | No visible repositories or possibly anonymous access | Verify account permissions and compare with authorized UI access |

## 10. Security checklist

- Always use HTTPS with certificate verification enabled.
- Never commit passwords, credentials, certificates containing private keys, or internal test reports to Git.
- Add `.venv/`, `results/`, `.env`, and `__pycache__/` to `.gitignore`.
- Use a dedicated least-privilege test account where possible.
- Keep proxy setup for package downloads separate from FME API access.
- Avoid logging request Authorization headers or passwords in Robot Framework reports.

## 11. Next tests

After `TC01` passes:

1. Validate authenticated repository visibility and access.
2. Check and create a dedicated test repository.
3. Upload and discover a test workspace.
4. Create and use a connection.
5. Create a topic and subscription, and verify message delivery.
6. Create and trigger a schedule.
7. Confirm job creation and successful completion.
8. Generate an end-to-end PASS/FAIL report.
