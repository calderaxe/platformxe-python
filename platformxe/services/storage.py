# =============================================================================
# (c) 2026 Caldera Technologies Ltd.
# Proprietary and confidential.
# Unauthorized copying or distribution is prohibited.
# =============================================================================

"""Storage service — media file uploads and management.

CHANGELOG:
2026-11-20  (1.13.0, pending)  Fidelity register fix: reorder_files sends
  PATCH (it sent POST, which /api/v1/storage/media/files/reorder does not
  take: every call was a 405). The async client matches.
2026-12-27  (1.27.0, pending)  platformxe#86: upload_file, batch_upload,
  sign_upload, register_url and list_files send what their routes read. Every
  call of the five was a 400. The bodies are built below, for the async client
  too. Breaking: upload_file, batch_upload and list_files need module and
  entity_id, and register_url needs file_size and content_type. An upload and
  a register wait at least 65 s (a batch 305 s), and an upload is not sent
  again after no answer unless it has an idempotency_key.
"""

from __future__ import annotations
import base64
import mimetypes
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, TYPE_CHECKING, Union

from .call_options import slow_call_timeout, slow_once, with_given
from .identity import idempotency_headers
from .paths import fill_path

if TYPE_CHECKING:
    from ..client import PlatformXeClient

UPLOAD_PATH = "/api/v1/storage/media/upload"
BATCH_UPLOAD_PATH = "/api/v1/storage/media/upload/batch"
SIGN_UPLOAD_PATH = "/api/v1/storage/media/sign-upload"
REGISTER_PATH = "/api/v1/storage/media/register"
FILES_PATH = "/api/v1/storage/media/files"
FILE_BY_ID_PATH = "/api/v1/storage/media/files/{id}"

# A batch is stored one file after another, for up to 300 s.
BATCH_UPLOAD_SECONDS = 305.0

# Types that mimetypes does not know on every system and Python version.
_MORE_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".webp": "image/webp",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


# --- shared builders (sync and async) -------------------------------------

def file_entry(file_path: Union[str, Path], content_type: Optional[str] = None) -> Dict[str, Any]:
    """A file as the upload routes read it: its name, type and base64 content."""
    path = Path(file_path)
    return {
        "filename": path.name,
        "mimeType": content_type
        or _MORE_TYPES.get(path.suffix.lower())
        or mimetypes.guess_type(path.name)[0]
        or "application/octet-stream",
        "content": base64.b64encode(path.read_bytes()).decode("ascii"),
    }


def upload_body(
    file_path: Union[str, Path],
    module: str,
    entity_id: str,
    category: Optional[str] = None,
    content_type: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    body = {"module": module, "entityId": entity_id, **file_entry(file_path, content_type)}
    return with_given(body, {"category": category, "metadata": metadata})


def batch_upload_body(
    file_paths: Sequence[Union[str, Path]], module: str, entity_id: str, category: Optional[str] = None,
) -> Dict[str, Any]:
    files = [with_given(file_entry(path), {"category": category}) for path in file_paths]
    return {"module": module, "entityId": entity_id, "files": files}


def sign_upload_body(
    filename: str, content_type: str, module: Optional[str] = None, entity_id: Optional[str] = None,
) -> Dict[str, Any]:
    return with_given({"filename": filename, "mimeType": content_type}, {"module": module, "entityId": entity_id})


def register_body(
    url: str,
    filename: str,
    file_size: int,
    content_type: str,
    storage_path: Optional[str] = None,
    module: Optional[str] = None,
    entity_id: Optional[str] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    duration: Optional[float] = None,
    format: Optional[str] = None,
    source_probed: Optional[bool] = None,
) -> Dict[str, Any]:
    return with_given(
        {"url": url, "originalFilename": filename, "fileSize": file_size, "mimeType": content_type},
        {
            "storagePath": storage_path, "module": module, "entityId": entity_id, "width": width, "height": height,
            "duration": duration, "format": format, "sourceProbed": source_probed,
        },
    )


def upload_call_options(client: Any, idempotency_key: Optional[str]) -> Dict[str, Any]:
    call = slow_once(client)
    if idempotency_key:
        # Sent again, it answers what the first one stored.
        del call["retries"]
        call["headers"] = idempotency_headers(idempotency_key)
    return call


def register_call_options(client: Any) -> Dict[str, Any]:
    """The route checks a video, and converts a HEIC image. Registering again adds nothing, so it may be sent again."""
    return {"timeout": slow_call_timeout(client), "fail_open": False}


class StorageService:
    def __init__(self, client: PlatformXeClient):
        self._client = client

    # Media — direct uploads

    def upload_file(
        self,
        file_path: Union[str, Path],
        *,
        module: str,
        entity_id: str,
        category: Optional[str] = None,
        content_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Upload one file (POST /api/v1/storage/media/upload).

        ``module`` and ``entity_id`` name the record it belongs to. ``content_type`` is read from the file's name when
        left out. The file travels as base64 in a body of at most about 4.5 MB, so about 3.3 MB of file: use
        ``sign_upload`` for a larger one. Answers the stored file: ``id``, ``url``, ``fileSize`` and so on.

        Give ``idempotency_key`` (new for each file) to have the client send the upload again after no answer: the API then
        stores the file once. Without one it is sent once, as the file may have been stored. No answer raises, whatever
        ``fail_open`` says.
        """
        body = upload_body(file_path, module, entity_id, category, content_type, metadata)
        return self._client.post(UPLOAD_PATH, json=body, **upload_call_options(self._client, idempotency_key))

    def batch_upload(
        self,
        file_paths: Sequence[Union[str, Path]],
        *,
        module: str,
        entity_id: str,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Upload 1 to 20 files of one record (POST /api/v1/storage/media/upload/batch).

        They share the body limit of ``upload_file``. Answers ``{totalUploaded, uploaded, errors}``: read ``errors``, as
        one file that fails does not stop the others.

        It waits at least 305 seconds, and is sent once. No answer raises, whatever ``fail_open`` says: look at
        ``list_files`` before you send it again.
        """
        body = batch_upload_body(file_paths, module, entity_id, category)
        return self._client.post(BATCH_UPLOAD_PATH, json=body, **slow_once(self._client, BATCH_UPLOAD_SECONDS))

    # Media — signed upload flow

    def sign_upload(
        self,
        filename: str,
        content_type: str,
        *,
        module: Optional[str] = None,
        entity_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """A URL to send the file to yourself (POST /api/v1/storage/media/sign-upload).

        Answers ``{signedUrl, path, publicUrl, bucket, provider}``, with ``token`` or ``requiredHeaders`` by provider. PUT
        the file to ``signedUrl`` with every header in ``requiredHeaders``, then ``register_url(publicUrl, ...)``.
        """
        return self._client.post(SIGN_UPLOAD_PATH, json=sign_upload_body(filename, content_type, module, entity_id))

    def register_url(
        self,
        url: str,
        filename: str,
        file_size: int,
        content_type: str,
        *,
        storage_path: Optional[str] = None,
        module: Optional[str] = None,
        entity_id: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        duration: Optional[float] = None,
        format: Optional[str] = None,
        source_probed: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Record a file you sent to a signed URL (POST /api/v1/storage/media/register).

        ``url`` is the ``publicUrl`` that ``sign_upload`` answered: a file hosted elsewhere is refused. ``file_size`` is in
        bytes. ``source_probed=True`` skips the check of a video that ``media.probe`` has passed.

        Answers the record. Registering the same file again answers it with ``alreadyRegistered`` true and adds nothing.
        ``REGISTER_CONFLICT`` (409): the path is recorded with another type or size. No answer raises, whatever
        ``fail_open`` says.
        """
        return self._client.post(REGISTER_PATH, json=register_body(
            url, filename, file_size, content_type, storage_path, module, entity_id, width, height, duration, format,
            source_probed,
        ), **register_call_options(self._client))

    def list_files(self, module: str, entity_id: str) -> Dict[str, Any]:
        """One record's files, in display order (GET /api/v1/storage/media/files): ``{files}``."""
        return self._client.get(FILES_PATH, params={"module": module, "entityId": entity_id})

    def get_file(self, file_id: str) -> Dict[str, Any]:
        return self._client.get(fill_path(FILE_BY_ID_PATH, id=file_id))

    def delete_file(self, file_id: str) -> Dict[str, Any]:
        return self._client.delete(fill_path(FILE_BY_ID_PATH, id=file_id))

    def reorder_files(self, file_ids: List[str]) -> Dict[str, Any]:
        """PATCH /api/v1/storage/media/files/reorder (the route takes PATCH only)."""
        return self._client.patch("/api/v1/storage/media/files/reorder", json={"fileIds": file_ids})

    def get_processor(self) -> Dict[str, Any]:
        """Get the storage processor configuration."""
        return self._client.get("/api/v1/storage/processor")

    def update_processor(self, enabled: Optional[bool] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update the storage processor configuration."""
        body: Dict[str, Any] = {}
        if enabled is not None:
            body["enabled"] = enabled
        if config is not None:
            body["config"] = config
        return self._client.put("/api/v1/storage/processor", json=body)
