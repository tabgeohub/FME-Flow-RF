"""Repeatable FME Flow V4 schedule -> notifier -> receiver Robot Framework test.

Uses HTTP Basic against /fmeapiv4. Never logs passwords or complete job logs.
Receiver evidence: three logged attributes from the Text File reader.
"""
import os
import re
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from requests.auth import HTTPBasicAuth
from robot.api.deco import keyword


class FMEScheduleExecutionLibrary:
    ROBOT_LIBRARY_SCOPE = "SUITE"

    def __init__(self):
        self.session = None
        self.base_url = None
        self.test_id = None
        self.environment = None
        self.schedule_id = None
        self.trigger_time = None
        self.main_job_id = None
        self.receiver_job_id = None
        self.repository = os.getenv("FME_E2E_REPOSITORY", "RobotFramework_E2E_Test")
        self.main_workspace = "E2E_HealthCheck.fmw"
        self.receiver_workspace = "E2E_SubscriptionReceiver.fmw"
        self.schedule_name = "RF_E2E_SCHEDULE"

    def _request(self, method, path, **kwargs):
        if self.session is None:
            raise AssertionError("Connect To FME Flow For Execution first")
        return self.session.request(method, self.base_url + path, timeout=30,
                                    allow_redirects=False, **kwargs)

    @staticmethod
    def _expect(response, allowed, action):
        if response.status_code not in allowed:
            # Deliberately omit response body; APIs may echo confidential values.
            raise AssertionError(f"{action}: HTTP {response.status_code}; expected {allowed}")

    @staticmethod
    def _json(response, action):
        try:
            return response.json()
        except ValueError:
            raise AssertionError(f"{action}: expected JSON response")

    def _list_page(self, path, status=None):
        """Read all pages; FME V4 disallows certain mixed status combinations."""
        output = []
        offset = 0
        page_size = 100
        while True:
            params = {"limit": page_size, "offset": offset}
            if status is not None:
                params["status"] = status
            response = self._request("GET", path, params=params)
            self._expect(response, (200,), f"List {path}" + (f" status={status}" if status else ""))
            data = self._json(response, f"List {path}")
            if isinstance(data, list):
                return data
            if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                raise AssertionError(f"Unexpected list response structure for {path}")
            page = data["items"]
            output.extend(page)
            offset += len(page)
            if not page:
                return output
            total = data.get("totalCount")
            if total is not None and offset >= int(total):
                return output
            if len(page) < page_size:
                return output

    def _jobs(self):
        # Avoid RUNNING+QUEUED+SUCCESS in one query: installed server returns HTTP 422.
        # Each single status is queried independently; if 'failure' is unsupported,
        # fail clearly instead of silently ignoring possible failed receiver jobs.
        found = {}
        for status in ("queued", "running", "success", "failure"):
            for job in self._list_page("/jobs", status=status):
                jid = job.get("id")
                if jid is not None:
                    found[str(jid)] = job
        return list(found.values())

    def _job(self, job_id):
        response = self._request("GET", "/jobs/" + quote(str(job_id), safe=""))
        self._expect(response, (200,), f"Read job {job_id}")
        data = self._json(response, f"Read job {job_id}")
        if not isinstance(data, dict):
            raise AssertionError("Unexpected job response")
        return data

    def _job_log(self, job_id):
        response = self._request("GET", "/jobs/" + quote(str(job_id), safe="") + "/log")
        self._expect(response, (200,), f"Read job {job_id} log")
        return response.text

    def _wait_job(self, job_id, timeout_seconds=300):
        deadline = time.monotonic() + int(timeout_seconds)
        while time.monotonic() < deadline:
            job = self._job(job_id)
            status = str(job.get("status", "")).lower()
            if status == "success":
                return job
            if status in ("failure", "failed", "cancelled", "canceled"):
                raise AssertionError(f"Job {job_id} ended with {status}")
            time.sleep(4)
        raise AssertionError(f"Job {job_id} did not finish in {timeout_seconds}s")

    @staticmethod
    def _has_read_attribute(log, attribute, test_id):
        # Use the EXACT receiver log format observed in job 21751. Match single
        # attribute-value pairs rather than searching for the ID anywhere.
        pattern = rf"`{re.escape(attribute)}' has value `{re.escape(test_id)}'"
        return re.search(pattern, log) is not None

    @keyword("Connect To FME Flow For Execution")
    def connect(self):
        user = os.environ["FME_USERNAME"]
        password = os.environ["FME_PASSWORD"]
        host = os.getenv("FME_URL", "https://tst-fmeflow.intranet.rijkswaterstaat.nl").rstrip("/")
        # FME_URL may point at the UI (/fmeserver); normalize it.
        if host.endswith("/fmeserver"):
            host = host[:-len("/fmeserver")]
        if host.endswith("/fmeapiv4"):
            host = host[:-len("/fmeapiv4")]
        self.base_url = host + "/fmeapiv4"
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.verify = os.getenv("FME_CA_BUNDLE") or True
        self.session.auth = HTTPBasicAuth(user, password)
        self.session.headers.update({"Accept": "application/json"})
        response = self._request("GET", "/schedules")
        self._expect(response, (200,), "Check schedules API")

    @keyword("Disconnect FME Execution Session")
    def disconnect(self):
        if self.session is not None:
            self.session.close()
            self.session = None

    @keyword("Prepare Unique E2E Run")
    def prepare_run(self, environment="TST"):
        if self.test_id is not None:
            raise AssertionError("This suite already prepared a run")
        self.environment = environment
        self.test_id = ("RF_TEST_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_")
                        + uuid.uuid4().hex[:10])
        # No /jobs snapshot needed. Actual correlation happens with test_id.
        return self.test_id

    @keyword("Create Or Configure One Time E2E Schedule")
    def configure_schedule(self):
        if self.test_id is None:
            raise AssertionError("Prepare Unique E2E Run first")
        params = [
            {"name": "TEST_ID", "value": self.test_id, "useDefaultValue": False},
            {"name": "TEST_ENVIRONMENT", "value": self.environment, "useDefaultValue": False},
        ]
        payload = {
            "name": self.schedule_name,
            "description": "Robot E2E manual test; never automatically recurrent",
            "enabled": False,
            "recurrence": "none",
            "repository": self.repository,
            "workspace": self.main_workspace,
            "skipUntilJobComplete": True,
            "publishedParameters": params,
        }
        candidates = [s for s in self._list_page("/schedules") if s.get("name") == self.schedule_name]
        if len(candidates) > 1:
            raise AssertionError("More than one schedule with the test name exists")
        if candidates:
            sid = str(candidates[0].get("id", ""))
            if not sid:
                raise AssertionError("Schedule list did not include its UUID")
            response = self._request("GET", "/schedules/" + quote(sid, safe=""))
            self._expect(response, (200,), "Read existing schedule")
            existing = self._json(response, "Read schedule")
            if (existing.get("repository") != self.repository or
                    existing.get("workspace") != self.main_workspace):
                raise AssertionError("Existing RF_E2E_SCHEDULE has unexpected target; refusing update")
            payload.pop("name")
            response = self._request("PUT", "/schedules/" + quote(sid, safe=""), json=payload)
            self._expect(response, (200, 204), "Update schedule")
        else:
            response = self._request("POST", "/schedules", json=payload)
            self._expect(response, (200, 201), "Create schedule")
        matches = [s for s in self._list_page("/schedules") if s.get("name") == self.schedule_name]
        if len(matches) != 1 or not matches[0].get("id"):
            raise AssertionError("Cannot uniquely locate created schedule")
        self.schedule_id = str(matches[0]["id"])
        response = self._request("GET", "/schedules/" + quote(self.schedule_id, safe=""))
        self._expect(response, (200,), "Read back schedule")
        saved = self._json(response, "Read back schedule")
        for field, value in (("repository", self.repository), ("workspace", self.main_workspace),
                             ("enabled", False), ("recurrence", "none")):
            if saved.get(field) != value:
                raise AssertionError(f"Schedule {field} readback does not match")
        saved_params = saved.get("publishedParameters")
        if not isinstance(saved_params, list):
            raise AssertionError("Schedule did not return publishedParameters list")
        actual = {p.get("name"): p.get("value") for p in saved_params if isinstance(p, dict)}
        if actual.get("TEST_ID") != self.test_id or actual.get("TEST_ENVIRONMENT") != self.environment:
            raise AssertionError("Schedule did not save the expected published parameter values")
        return self.schedule_id

    @keyword("Trigger E2E Schedule")
    def trigger_schedule(self):
        if self.schedule_id is None:
            raise AssertionError("Configure E2E schedule first")
        if self.trigger_time is not None:
            raise AssertionError("Schedule already triggered in this run; refusing duplicate")
        self.trigger_time = datetime.now(timezone.utc).isoformat()
        response = self._request("POST", "/schedules/" + quote(self.schedule_id, safe="") + "/trigger", json={})
        self._expect(response, (200, 201, 202, 204), "Trigger schedule")
        try:
            data = response.json()
        except ValueError:
            data = {}
        if isinstance(data, dict):
            job_id = data.get("jobId") or data.get("jobID")
            if job_id is None and isinstance(data.get("job"), dict):
                job_id = data["job"].get("id")
            if job_id is not None:
                self.main_job_id = str(job_id)
        return {"schedule_id": self.schedule_id, "triggered_at": self.trigger_time,
                "http_status": response.status_code, "main_job_id": self.main_job_id}

    @keyword("Find And Verify Main Job")
    def find_main_job(self, timeout_seconds=180):
        if self.trigger_time is None:
            raise AssertionError("Trigger E2E Schedule first")
        deadline = time.monotonic() + int(timeout_seconds)
        while time.monotonic() < deadline:
            if self.main_job_id is not None:
                candidates = [self._job(self.main_job_id)]
            else:
                candidates = [j for j in self._jobs()
                              if j.get("repository") == self.repository and
                              j.get("workspace") == self.main_workspace]
            matches = []
            for item in candidates:
                job_id = item.get("id")
                if job_id is None:
                    continue
                detail = self._job(job_id)
                if detail.get("repository") != self.repository or detail.get("workspace") != self.main_workspace:
                    continue
                # Published parameters or log content must contain exact run ID.
                metadata = str(detail.get("publishedParameters", ""))
                if self.test_id in metadata:
                    matches.append(str(job_id))
                    continue
                try:
                    if self.test_id in self._job_log(job_id):
                        matches.append(str(job_id))
                except AssertionError:
                    # Log can be unavailable while job is starting; retry.
                    pass
            if len(matches) > 1:
                raise AssertionError("More than one main job contains this TEST_ID")
            if matches:
                self.main_job_id = matches[0]
                return self.main_job_id
            time.sleep(4)
        raise AssertionError("No main job confirmed with the generated TEST_ID")

    @keyword("Validate E2E Main Job")
    def validate_main(self, timeout_seconds=300):
        if not self.main_job_id:
            raise AssertionError("Find And Verify Main Job first")
        job = self._wait_job(self.main_job_id, timeout_seconds)
        log = self._job_log(self.main_job_id)
        if self.test_id not in log and self.test_id not in str(job.get("publishedParameters", "")):
            raise AssertionError("Main job has no evidence for this TEST_ID")
        # Optional STRICT branch assertion: set to a marker emitted only by notifier success.
        # Without it, the receiver validation is the positive delivery proof instead.
        marker = os.getenv("FME_MAIN_NOTIFIER_SUCCESS_MARKER", "").strip()
        if marker and marker not in log:
            raise AssertionError("Main job missing configured notifier success marker")
        return {"job_id": self.main_job_id, "status": "success",
                "test_id": self.test_id, "notifier_branch_verified": bool(marker)}

    @keyword("Find And Validate E2E Receiver Job")
    def validate_receiver(self, timeout_seconds=300):
        if not self.main_job_id:
            raise AssertionError("Validate main job before receiver")
        deadline = time.monotonic() + int(timeout_seconds)
        while time.monotonic() < deadline:
            matches = []
            for candidate in self._jobs():
                job_id = candidate.get("id")
                if job_id is None or str(job_id) == self.main_job_id:
                    continue
                if candidate.get("repository") != self.repository or candidate.get("workspace") != self.receiver_workspace:
                    continue
                detail = self._job(job_id)
                if detail.get("repository") != self.repository or detail.get("workspace") != self.receiver_workspace:
                    continue
                try:
                    log = self._job_log(job_id)
                except AssertionError:
                    continue
                if all(self._has_read_attribute(log, attr, self.test_id)
                       for attr in ("notification_content", "test_id", "text_line_data")):
                    matches.append(str(job_id))
            if len(matches) > 1:
                raise AssertionError("Multiple receiver jobs processed the same TEST_ID")
            if matches:
                self.receiver_job_id = matches[0]
                remaining = max(1, int(deadline - time.monotonic()))
                self._wait_job(self.receiver_job_id, remaining)
                return {"job_id": self.receiver_job_id, "status": "success", "test_id": self.test_id,
                        "reader_content_verified": True}
            time.sleep(4)
        raise AssertionError("No successful receiver read all three matching TEST_ID attributes")
