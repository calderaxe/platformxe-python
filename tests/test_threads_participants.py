# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================
#
# CHANGELOG:
# 2026-12-27  (1.27.0, pending)  platformxe#31: created.
# 2026-12-29  (version not set yet)  platformxe#15: list_attachments.
# =============================================================================

"""add_participant sends rejoin only when asked to. Sync and async send the same."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from platformxe.services.async_services import AsyncThreadsService
from platformxe.services.threads import ThreadsService

PERSON = {"role": "AGENT", "external_id": "agt-1", "display_name": "Ada"}
BODY = {"role": "AGENT", "externalId": "agt-1", "displayName": "Ada"}


@pytest.mark.asyncio
@pytest.mark.parametrize("given, sent", [({}, {}), ({"rejoin": False}, {}), ({"rejoin": True}, {"rejoin": True})])
async def test_add_participant_rejoin(given, sent):
    client = MagicMock()
    ThreadsService(client).add_participant("th-1", **PERSON, **given)
    client.post.assert_called_once_with("/api/v1/threads/th-1/participants", json={**BODY, **sent})

    client = MagicMock(post=AsyncMock())
    await AsyncThreadsService(client).add_participant("th-1", **PERSON, **given)
    client.post.assert_called_once_with("/api/v1/threads/th-1/participants", json={**BODY, **sent})


@pytest.mark.asyncio
async def test_list_attachments():
    path = "/api/v1/threads/th-1/attachments"
    client = MagicMock()
    ThreadsService(client).list_attachments("th-1")
    client.get.assert_called_once_with(path, params={"page": 1, "limit": 20})

    client = MagicMock(get=AsyncMock())
    await AsyncThreadsService(client).list_attachments("th-1", page=2, limit=50)
    client.get.assert_called_once_with(path, params={"page": 2, "limit": 50})
