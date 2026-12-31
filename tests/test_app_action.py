# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-30  (1.32.0, pending)  platformxe#37: verify_app_action, and the shared bundle examples.
# =============================================================================

"""verify_app_action and put_bundle, over the examples that every PlatformXe SDK and the server share."""

import hashlib
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from platformxe import AppActionError, PlatformXeClient, verify_app_action

HERE = Path(__file__).parent
# The same files, byte for byte, are in the TypeScript and Go SDKs. The PlatformXe server's tests check them too.
SHA256 = {
    "app-action-vectors.json": "ce4f34ab50c35e15264b9e9b9d54d0edd4c256398e0dca0c6aaaaf624182e724",
    "bundle-vectors.json": "60384fc977f1c9da803d21bae1d30b2b6005554686fb9c533d67d468da5b538c",
}
SIGNED = json.loads((HERE / "app-action-vectors.json").read_text(encoding="utf-8"))
BUNDLES = [v for v in json.loads((HERE / "bundle-vectors.json").read_text(encoding="utf-8")) if v["valid"]]


@pytest.mark.parametrize("name,digest", SHA256.items())
def test_the_examples_are_the_shared_files(name, digest):
    assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("vector", SIGNED["vectors"], ids=lambda v: v["name"])
@pytest.mark.parametrize("as_bytes", [True, False], ids=["bytes", "text"])
def test_verify_app_action(vector, as_bytes):
    body = vector["body"].encode("utf-8") if as_bytes else vector["body"]
    with patch("platformxe.app_action.time.time", return_value=SIGNED["nowSec"] + 0.9):
        if "code" in vector["expect"]:
            with pytest.raises(AppActionError) as refused:
                verify_app_action(body, vector["headers"], vector["secrets"])
            assert refused.value.code == vector["expect"]["code"]
        else:
            request = verify_app_action(body, vector["headers"], vector["secrets"])
            assert request == json.loads(vector["body"])
            assert request["deliveryId"] == vector["expect"]["deliveryId"]


def test_one_secret_as_text_and_a_header_that_is_there_but_empty():
    good = SIGNED["vectors"][0]
    with patch("platformxe.app_action.time.time", return_value=SIGNED["nowSec"]):
        assert verify_app_action(good["body"], good["headers"], good["secrets"][0])["action"] == "notify-desk"
        for name in ("X-Caldera-Signature", "X-Caldera-Timestamp"):
            with pytest.raises(AppActionError) as refused:
                verify_app_action(good["body"], {**good["headers"], name: ""}, good["secrets"])
            assert refused.value.code == "MISSING"


@pytest.mark.parametrize("secret", ["", [], [""], None])
def test_no_secret_is_a_mistake_of_the_caller_never_a_pass(secret):
    good = SIGNED["vectors"][0]
    with pytest.raises(ValueError, match="secret is empty"):
        verify_app_action(good["body"], good["headers"], secret)


@pytest.mark.parametrize("vector", BUNDLES, ids=lambda v: v["name"])
def test_put_bundle_sends_every_shared_bundle_as_it_is(vector):
    bundle = vector["bundle"]
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.is_success = True
    resp.headers = {"content-type": "application/json"}
    resp.json.return_value = {"success": True, "data": {}}
    client = PlatformXeClient(api_key="test")
    with patch.object(client._client, "request", return_value=resp) as req:
        client.workflows.put_bundle(bundle["revision"], bundle["rules"], customer_ref=bundle.get("customerRef"))
    assert req.call_args[0] == ("PUT", "/api/v1/workflows/bundle")
    assert req.call_args[1]["json"] == bundle
    client.close()
