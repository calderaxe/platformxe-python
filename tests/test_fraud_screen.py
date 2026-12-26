# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-25  Initial (1.25.0): require_complete, which never fails open.

"""fraud.screen: require_complete, and what it does when no answer came."""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import PlatformXeClient
from platformxe.exceptions import PlatformXeError


def _resp(status, body):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status
    resp.is_success = 200 <= status < 300
    resp.headers = {"content-type": "application/json"}
    resp.json.return_value = body
    resp.text = json.dumps(body)
    resp.reason_phrase = "OK"
    return resp


ANSWER = {"screenId": "scr_1", "hits": [], "complete": False, "coverage": [{"kind": "pep", "status": "not_checked", "reason": "no_list", "lists": []}]}


def test_require_complete_is_sent_only_when_asked():
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=_resp(200, {"success": True, "data": ANSWER})) as req:
        assert client.fraud.screen("Jane Doe")["complete"] is False
        assert req.call_args.kwargs["json"] == {"name": "Jane Doe"}
        client.fraud.screen("Jane Doe", kinds=["sanctions"], require_complete=True)
        assert req.call_args.kwargs["json"] == {"name": "Jane Doe", "kinds": ["sanctions"], "requireComplete": True}


@pytest.mark.parametrize("lost", [False, True])
def test_require_complete_raises_although_the_client_fails_open(lost):
    client = PlatformXeClient(api_key="test", fail_open=True, retries=0)
    refused = _resp(503, {"success": False, "error": {"code": "SCREENING_INCOMPLETE", "message": "pep (no list is loaded)"}})
    outcome = {"side_effect": httpx.ConnectError("down")} if lost else {"return_value": refused}
    with patch.object(client._client, "request", **outcome):
        with pytest.raises(PlatformXeError):
            client.fraud.screen("Jane Doe", require_complete=True)
