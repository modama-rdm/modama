import requests
from conftest import ShareCleanup


def test_create_share_for_testresource(smbdrop_api: str, shares: ShareCleanup) -> None:
    payload = {
        "dest_path": "/data/adhoc/testproject/session1",
        "uid": 1001,
        "gid": 1001,
        "resource": "testresource",
    }

    create_response = requests.post(f"{smbdrop_api}/share/", json=payload, timeout=35.0)
    assert create_response.status_code == 200, create_response.text

    body = create_response.json()
    assert body["status"] == "ok"
    share = body["share"]
    _ = shares.add(share["share_id"])
    assert share["resource"] == "testresource"
    assert isinstance(share["share_id"], str) and share["share_id"]
    assert isinstance(share["share_name"], str) and share["share_name"]

    list_response = requests.get(f"{smbdrop_api}/share/", timeout=5.0)
    assert list_response.status_code == 200, list_response.text

    at_resource = [
        item
        for (key, item) in list_response.json().items()
        if item.get("resource") == "testresource"
    ]
    assert at_resource, "expected at least one share for resource 'testresource'"
