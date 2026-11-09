import pathlib
import shutil
from typing import Any

import requests
from conftest import ShareCleanup, smb_output, smbclient


def create_share(
    smbdrop_api: str, dest_path: pathlib.Path, resource: str, shares: ShareCleanup
) -> dict[str, Any]:
    response = requests.post(
        f"{smbdrop_api}/share/",
        json={
            "canonical_path": str(dest_path.relative_to("/data")),
            "uid": 1001,
            "gid": 1001,
            "resource": resource,
        },
        timeout=35.0,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ok"
    _ = shares.add(body["share"]["share_id"])
    return body["share"]


def test_stale_share_recovers_after_source_recreation(
    smbdrop_api: str, shares: ShareCleanup
) -> None:
    stale_path = pathlib.Path("/data/adhoc/testproject/repro-stale-share")
    healthy_path = pathlib.Path("/data/adhoc/testproject/repro-healthy-share")
    recovery_trigger_path = pathlib.Path(
        "/data/adhoc/testproject/repro-recovery-trigger-share"
    )
    for path in (stale_path, healthy_path, recovery_trigger_path):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)

    stale_share = create_share(smbdrop_api, stale_path, "repro-stale-share", shares)
    initial_connection = smbclient(stale_share, "ls")
    assert initial_connection.returncode == 0, smb_output(initial_connection)

    shutil.rmtree(stale_path)

    # Creating another share reconciles every persisted bind mount and rewrites
    # Samba's dynamic share configuration.
    healthy_share = create_share(
        smbdrop_api, healthy_path, "repro-healthy-share", shares
    )

    list_response = requests.get(f"{smbdrop_api}/share/", timeout=5.0)
    assert list_response.status_code == 200, list_response.text
    listed_shares = list_response.json()
    assert stale_share["share_id"] in listed_shares
    assert healthy_share["share_id"] in listed_shares

    print(
        "reproduction state: "
        f"stale_path={stale_path}, stale_share_id={stale_share['share_id']}, "
        f"stale_share_name={stale_share['share_name']}, "
        f"healthy_path={healthy_path}, healthy_share_id={healthy_share['share_id']}, "
        f"healthy_share_name={healthy_share['share_name']}"
    )

    healthy_connection = smbclient(healthy_share, "ls")
    assert healthy_connection.returncode == 0, smb_output(healthy_connection)

    stale_connection = smbclient(stale_share, "ls")
    output = smb_output(stale_connection)
    assert stale_connection.returncode != 0, output
    assert "STATUS_BAD_NETWORK_NAME" in output, output

    stale_path.mkdir(parents=True)
    create_share(
        smbdrop_api,
        recovery_trigger_path,
        "repro-recovery-trigger-share",
        shares,
    )

    recovered_connection = smbclient(stale_share, "ls")
    assert recovered_connection.returncode == 0, smb_output(recovered_connection)
