"""The UI behind the proxy at a sub-path: it has to write its own links with that prefix.

The proxy takes the prefix off the request path and names it in ``X-Forwarded-Prefix``.
"""

import os
from urllib.parse import parse_qs, urlparse

import flask

BASE_DIR = os.path.join(
    os.path.normpath(os.path.dirname(__file__)),
    "..",
)

os.environ["MGMTINTERFACE_CONFIG"] = "default_config.py"
os.environ["MGMTINTERFACE_SECRET"] = os.path.join(BASE_DIR, "tests/secrets_for_test.py")

from mgmtinterface import app, browse_permalink

PREFIX = {"X-Forwarded-Prefix": "/old"}


def test_redirect_carries_the_prefix():
    response = app.test_client().get("/", headers=PREFIX)

    assert response.status_code == 302
    assert urlparse(response.headers["Location"]).path == "/old/project/"


def test_login_redirect_leads_back_under_the_prefix():
    response = app.test_client().get("/project/", headers=PREFIX)

    assert response.status_code == 302
    location = urlparse(response.headers["Location"])
    assert location.path == "/old/login/"
    assert parse_qs(location.query)["next"] == ["http://localhost/old/project/"]


def test_login_page_links_its_assets_and_form_under_the_prefix():
    html = app.test_client().get("/login/", headers=PREFIX).get_data(as_text=True)

    assert 'href="/old/static/mui-0.10.3/css/mui.min.css"' in html
    assert 'href="/static/' not in html
    assert 'src="/static/' not in html


def test_without_the_header_paths_stay_at_the_root():
    response = app.test_client().get("/")

    assert urlparse(response.headers["Location"]).path == "/project/"


def test_copied_folder_address_stays_at_the_root():
    # Behind the proxy the app runs with the prefix as its script root. The address
    # that people paste into ELN entries must not carry it.
    with app.test_request_context("/browse/", base_url="http://localhost/old/"):
        assert flask.url_for("browse") == "/old/browse/"
        assert (
            browse_permalink("/data/prime'ä")
            == "http://localhost/browse/?path=/data/prime'%C3%A4"
        )


def test_copied_folder_address_is_as_before_without_a_prefix():
    with app.test_request_context("/browse/"):
        assert browse_permalink("/data/x") == (
            flask.url_for("browse", _external=True) + "?path=/data/x"
        )
