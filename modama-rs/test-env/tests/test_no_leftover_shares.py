import json

import pytest
from conftest import smbdrop_shares


@pytest.mark.leak_check
def test_no_ingest_share_left_over() -> None:
    """
    Every test stops the ingest shares it started, so that the next one finds the resource
    without them, and checks of a temporary account's removal can pass: smbdrop removes it with
    the user's last ingest share. run.sh runs this after all other tests (pytest's and the GUI's).
    """
    leftovers = {
        share_id: {
            key: share.get(key)
            for key in ("share_name", "dest_path", "resource", "uid", "created_by")
        }
        for share_id, share in smbdrop_shares().items()
    }
    assert not leftovers, "ingest shares left over by the tests:\n" + json.dumps(
        leftovers, indent=2
    )
