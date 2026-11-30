"""
An ingest from start to stop, through the APIs, and what each party does about it: smbdrop
exports the ingest share with a temporary account, session-1's session helper mounts it, data
written to it lands in the session folder as the user who started it, and stopping it removes
the ingest share, its mount and its temporary account, but keeps the data. The GUI's end-to-end
tests (`modama-agent-gui/tests/e2e_*.rs`) do the same through the GUI.
"""

import pathlib
import uuid
from collections.abc import Callable

import pytest
import requests
from conftest import (
    AGENT_BASE_URL,
    AGENT_URLS,
    MGMT_API_BASE_URL,
    RESOURCE,
    UIDS,
    Share,
    ShareCleanup,
    agent_session,
    delete_smbdrop_share,
    foreground,
    mgmt_session,
    samba_user,
    smb_output,
    smbclient,
    smbdrop_shares,
    wait_for_session,
    wait_for_url,
    wait_until,
)

PROJECT = "testproject"


def new_session(agent: requests.Session, purpose: str) -> str:
    """Create a session in the test project that no earlier run used"""
    name = f"{purpose}-{uuid.uuid4().hex[:8]}"
    response = agent.post(
        f"{AGENT_BASE_URL}/api/projects/{PROJECT}/sessions/",
        json={"session": name},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return name


def start_ingest(agent: requests.Session, session: str, shares: ShareCleanup) -> Share:
    """Start an ingest through agent1 and return its ingest share as smbdrop has it"""
    response = agent.post(
        f"{AGENT_BASE_URL}/api/projects/{PROJECT}/sessions/{session}/start-ingest/",
        timeout=35,
    )
    assert response.status_code == 200, response.text
    share_id = shares.add(response.json()["share_id"])
    return smbdrop_shares()[share_id]


@pytest.mark.parametrize(
    ("agent_name", "identity"),
    [
        ("agent1", {"type": "AgentId", "agent_name": "agent1"}),
        ("agent2", {"type": "AgentId", "agent_name": "agent2"}),
        ("agent-untrusted", {"type": "Anonymous"}),
    ],
)
def test_agent_is_connected_and_knows_who_it_is(
    agent_name: str, identity: dict[str, str]
) -> None:
    """
    Each agent of test-env is connected to smbdrop (its health says so only then), and reports
    the identity it was configured with: the enrolled ones their name and resource
    """
    url = AGENT_URLS[agent_name]
    _ = wait_for_url(
        f"{url}/api/health/",
        service_name=f"{agent_name}'s connection to smbdrop",
        request_kwargs={"headers": {"X-API-Version": "1.0.0"}},
    )
    response = requests.get(
        f"{url}/api/identity/", headers={"X-API-Version": "1.0.0"}, timeout=10
    )
    assert response.status_code == 200, response.text
    reported = response.json()
    assert {key: reported.get(key) for key in identity} == identity, reported
    if identity["type"] == "AgentId":
        assert reported["resource_name"] == RESOURCE, reported


def stop_through_agent(share_id: str) -> None:
    response = agent_session("clausen").delete(
        f"{AGENT_BASE_URL}/api/shares/{share_id}/", timeout=35
    )
    assert response.status_code == 204, response.text


def stop_through_management_api(share_id: str) -> None:
    response = mgmt_session("clausen").delete(
        f"{MGMT_API_BASE_URL}/ingest-shares/{share_id}", timeout=35
    )
    assert response.status_code == 204, response.text


def stop_at_smbdrop(share_id: str) -> None:
    response = delete_smbdrop_share(share_id)
    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    "stop",
    [stop_through_agent, stop_through_management_api, stop_at_smbdrop],
    ids=["agent", "management-api", "smbdrop"],
)
def test_ingest_from_start_to_stop(
    stop: Callable[[str], None], shares: ShareCleanup, tmp_path: pathlib.Path
) -> None:
    """
    An ingest started through agent1 and stopped in one of three ways: through the agent (as
    the GUI does), through the management API (as the web interface does), and at smbdrop (as
    an administrator would). Each stop has the same effects.
    """
    agent = agent_session("clausen")
    session = new_session(agent, "lifecycle")
    share = start_ingest(agent, session, shares)
    share_id = share["share_id"]

    # smbdrop exports it at the resource, for the user who started it, with a temporary account
    assert share["resource"] == RESOURCE
    assert share["uid"] == UIDS["clausen"]
    assert share["created_by"] == "clausen"
    assert samba_user(share) == share["username"]

    # session-1's session helper mounts it
    wait_for_session(session)

    # what is written to it lands in the session folder, as the user who started the ingest
    content = f"written into {session} by the lifecycle test\n"
    _ = (tmp_path / "lifecycle.txt").write_text(content, encoding="utf-8")
    result = smbclient(share, "cd raw; put lifecycle.txt", cwd=tmp_path)
    assert result.returncode == 0, smb_output(result)
    written = pathlib.Path(share["dest_path"]) / "raw" / "lifecycle.txt"
    assert written.stat().st_uid == UIDS["clausen"]
    assert written.stat().st_size == len(content.encode())
    result = smbclient(share, "cd raw; get lifecycle.txt read-back.txt", cwd=tmp_path)
    assert result.returncode == 0, smb_output(result)
    assert (tmp_path / "read-back.txt").read_text(encoding="utf-8") == content

    stop(share_id)

    # the ingest share, its mount and its temporary account go away
    _ = wait_until(
        "smbdrop to remove the ingest share",
        lambda: share_id not in smbdrop_shares(),
        timeout=30,
    )
    _ = wait_until(
        "the foreground ingest to change",
        lambda: foreground().get("share_id") != share_id,
        timeout=30,
    )
    result = smbclient(share, "ls")
    assert result.returncode != 0, smb_output(result)
    assert "BAD_NETWORK_NAME" in smb_output(result), smb_output(result)
    other_shares = [
        s["share_name"] for s in smbdrop_shares().values() if s["uid"] == share["uid"]
    ]
    assert not other_shares, (
        f"clausen has other ingest shares, which keep the account: {other_shares}"
    )
    _ = wait_until(
        "the temporary account to be removed",
        lambda: samba_user(share) != share["username"],
        timeout=30,
    )

    # the data stays, as it was
    assert written.stat().st_uid == UIDS["clausen"]
    assert written.stat().st_size == len(content.encode())


def test_only_the_user_who_started_an_ingest_can_stop_it(
    shares: ShareCleanup,
) -> None:
    """weber can't stop clausen's ingest, neither through the agent nor the management API"""
    clausen = agent_session("clausen")
    share = start_ingest(clausen, new_session(clausen, "not-yours"), shares)
    share_id = share["share_id"]

    response = agent_session("weber").delete(
        f"{AGENT_BASE_URL}/api/shares/{share_id}/", timeout=35
    )
    assert response.status_code == 403, response.text
    response = mgmt_session("weber").delete(
        f"{MGMT_API_BASE_URL}/ingest-shares/{share_id}", timeout=35
    )
    assert response.status_code == 403, response.text
    assert response.json()["code"] == "not_your_share", response.text

    assert share_id in smbdrop_shares()
    assert samba_user(share) == share["username"]
