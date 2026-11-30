import contextlib
import pathlib
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from typing import Any, TypeVar

import pytest
import requests

AGENT_BASE_URL = "http://modama-agent-1:3003"
SMBDROP_BASE_URL = "http://smbdrop:5051"
SMBDROP_TOKEN_BASE_URL = "https://smbdrop:5053"
MGMT_API_BASE_URL = "http://mgmtinterface-api:8000/mgmt-api"

# The agents of test-env and their local APIs, by agent name; agent-untrusted is anonymous
AGENT_URLS = {
    "agent1": "http://modama-agent-1:3003",
    "agent2": "http://modama-agent-2:3003",
    "agent-untrusted": "http://modama-agent-untrusted:3003",
}
RESOURCE = "testresource"

AGENT_HEADERS = {"X-API-Version": "1.0.0"}
MGMT_API_HEADERS = {"X-Modama-API-Version": "1"}

# The Samba host and workgroup of the ingest shares
SMB_HOST = "smbdrop"
SMB_DOMAIN = "ER-C-INGEST"

# Users made by run.sh, with their uids; all have the password 1234
UIDS = {"weber": 2001, "clausen": 2002}
PASSWORD = "1234"

Share = dict[str, Any]  # pyright: ignore[reportExplicitAny]
T = TypeVar("T")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "leak_check: checks the state the other tests leave behind; run.sh runs these on "
        "their own, after all other tests",
    )


def wait_for_url(
    url: str,
    service_name: str,
    timeout: float = 60.0,
    interval: float = 1.0,
    expected_status_codes: tuple[int, ...] = (200,),
    request_kwargs: dict[Any, Any] | None = None,  # pyright: ignore[reportExplicitAny]
) -> str:
    if request_kwargs is None:
        request_kwargs = {}
    deadline = time.time() + timeout
    e = None
    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=5, **request_kwargs)
            if response.status_code in expected_status_codes:
                return url
            response.raise_for_status()
        except requests.RequestException as exc:
            e = exc
            print(f"exc while wait_for_url: {e}, trying again")
        time.sleep(interval)
    raise RuntimeError(
        f"{service_name} did not become available under {url} within {timeout}s (last error: {e})"
    )


def wait_until(
    what: str,
    done: Callable[[], T | None],
    timeout: float = 60.0,
    interval: float = 0.5,
) -> T:
    """
    Call `done` until it returns something other than None or False, and return that; fail
    after `timeout` seconds, naming `what` and the last value
    """
    deadline = time.time() + timeout
    while True:
        value = done()
        if value is not None and value is not False:
            return value
        if time.time() > deadline:
            raise AssertionError(
                f"timeout after {timeout}s waiting for {what} (last value: {value!r})"
            )
        time.sleep(interval)


def smbdrop_shares() -> dict[str, Share]:
    """smbdrop's ingest shares, by share ID"""
    response = requests.get(f"{SMBDROP_BASE_URL}/share/", timeout=10)
    response.raise_for_status()
    return response.json()


def delete_smbdrop_share(share_id: str) -> requests.Response:
    return requests.delete(f"{SMBDROP_BASE_URL}/share/{share_id}/", timeout=35)


def agent_session(user: str, agent_url: str = AGENT_BASE_URL) -> requests.Session:
    """A client of the agent at `agent_url`, signed in as `user`"""
    session = requests.Session()
    session.headers.update(AGENT_HEADERS)
    response = session.post(
        f"{agent_url}/api/login/",
        json={"username": user, "password": PASSWORD},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return session


def mgmt_session(user: str) -> requests.Session:
    """A client of the management API, signed in as `user`, as the web interface is"""
    session = requests.Session()
    session.headers.update(MGMT_API_HEADERS)
    response = session.post(
        f"{MGMT_API_BASE_URL}/auth/login",
        json={"username": user, "password": PASSWORD},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return session


def foreground(agent_api: str = AGENT_BASE_URL) -> dict[str, Any]:  # pyright: ignore[reportExplicitAny]
    """
    The foreground ingest as agent1 reports it to this test runner: the runner has uid 1000,
    as does session-1's session helper, so `Mounted` means that helper has mounted it
    """
    response = requests.get(
        f"{agent_api}/api/shares/foreground/", headers=AGENT_HEADERS, timeout=30
    )
    response.raise_for_status()
    return response.json()


def wait_for_session(name: str, agent_api: str = AGENT_BASE_URL) -> None:
    """Wait until session-1's session helper has mounted the foreground ingest of session `name`"""
    _ = wait_until(
        f"the foreground ingest of session {name} to be mounted",
        lambda: (
            (fg := foreground(agent_api))["type"] == "Mounted" and fg["session"] == name
        ),
        timeout=30,
        interval=0.3,
    )


@contextlib.contextmanager
def smb_auth_file(share: Share) -> Iterator[str]:
    """An authentication file for smbclient and rpcclient with the ingest share's credentials"""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as auth_file:
        _ = auth_file.write(f"username = {share['username']}\n")
        _ = auth_file.write(f"password = {share['password']}\n")
        _ = auth_file.write(f"domain = {SMB_DOMAIN}\n")
        auth_file.flush()
        yield auth_file.name


def smbclient(
    share: Share, command: str, cwd: pathlib.Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run smbclient's `command` on the ingest share, with its credentials"""
    with smb_auth_file(share) as auth_file:
        return subprocess.run(
            [
                "smbclient",
                f"//{SMB_HOST}/{share['share_name']}",
                "-A",
                auth_file,
                "-c",
                command,
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=15.0,
            cwd=cwd,
        )


def smb_output(result: subprocess.CompletedProcess[str]) -> str:
    return f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"


def samba_user(share: Share) -> str | None:
    """
    The account Samba signs the ingest share's credentials in to, or None if signing in fails,
    as it does once the temporary account is removed (Samba then maps the credentials to its
    guest account, which rpcclient's signed connection refuses)
    """
    with smb_auth_file(share) as auth_file:
        result = subprocess.run(
            ["rpcclient", SMB_HOST, "-A", auth_file, "-c", "getusername"],
            capture_output=True,
            check=False,
            text=True,
            timeout=15.0,
        )
    # "Account Name: <user>, Authority Name: <domain>"
    for line in result.stdout.splitlines():
        if line.startswith("Account Name:"):
            return line.removeprefix("Account Name:").split(",")[0].strip()
    return None


class ShareCleanup:
    """The ingest shares a test started, to be stopped when it ends"""

    def __init__(self) -> None:
        self.share_ids: list[str] = []

    def add(self, share_id: str) -> str:
        self.share_ids.append(share_id)
        return share_id


@pytest.fixture
def shares() -> Iterator[ShareCleanup]:
    """
    Stops, at smbdrop, every ingest share the test registers, whether it passed or not, so
    that the next test finds the resource without them. A share the test stopped already is
    fine.
    """
    cleanup = ShareCleanup()
    yield cleanup
    failures: list[str] = []
    for share_id in cleanup.share_ids:
        response = delete_smbdrop_share(share_id)
        if response.status_code not in (200, 404):
            failures.append(f"{share_id}: {response.status_code} {response.text}")
    assert not failures, f"could not stop ingest shares: {failures}"


@pytest.fixture
def agent_api() -> str:
    return wait_for_url(
        AGENT_BASE_URL,
        service_name="modama-agent-1 local API",
        expected_status_codes=(200, 401),
    )


@pytest.fixture
def agent(agent_api: str) -> requests.Session:
    """
    A client of modama-agent-1 signed in as `clausen`: the agent keeps the sign-in in a
    cookie, which the session sends along
    """
    return agent_session("clausen", agent_api)


@pytest.fixture
def smbdrop_api() -> str:
    _ = wait_for_url(SMBDROP_BASE_URL + "/health/", service_name="smbdrop API")
    return SMBDROP_BASE_URL


@pytest.fixture
def smbdrop_token_api(ca_cert: pathlib.Path) -> str:
    _ = wait_for_url(
        url=SMBDROP_TOKEN_BASE_URL + "/verify/",
        service_name="smbdrop token API",
        request_kwargs={"verify": ca_cert},
        expected_status_codes=(200, 405),  # method not allowed for GET...
    )
    return SMBDROP_TOKEN_BASE_URL


@pytest.fixture
def ca_cert() -> pathlib.Path:
    return pathlib.Path(__file__).parent / "certs" / "ca" / "pub" / "ca.cert.pem"
