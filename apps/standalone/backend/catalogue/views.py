import logging
import posixpath
import re

from botocore.exceptions import ClientError
from django.http import HttpResponse, StreamingHttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from connections.s3 import client_for

from . import layer_groups

logger = logging.getLogger(__name__)

SHORT_CACHE = "public, max-age=60"
LONG_CACHE = "public, max-age=3600"
PRESIGN_EXPIRY = 3600

# A Portolan thumbnail is "thumbnail.png" in the layer folder, and a
# GeoPackage's layers may carry "<name>_thumbnail.png".
_THUMBNAIL = re.compile(r"^(.*_)?thumbnail\.(png|jpe?g|webp)$", re.IGNORECASE)
_STYLE = re.compile(r"(^|/)styles/.+\.json$", re.IGNORECASE)
_BYTE_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
# Returned by byte_range() for a well-formed range that starts past the end.
UNSATISFIABLE = "unsatisfiable"


def is_thumbnail(key: str) -> bool:
    return bool(_THUMBNAIL.match(posixpath.basename(key))) and not _unsafe(key)


def _unsafe(key: str) -> bool:
    return (
        key.startswith("/")
        or ".." in key.split("/")
        or bool(layer_groups.SOURCE_ARTIFACT.search(key))
    )


def cache_policy(key: str) -> str | None:
    """The Cache-Control a proxied key gets, or None when it is not served at all.

    Only what Map Explorer reads is allowed: map-ready files, saved styles
    and thumbnails. Tiles are immutable per key in practice, but a style is
    edited in place, so styles get a short lifetime.
    """
    if not key or _unsafe(key):
        return None
    if layer_groups.map_ready_format(key):
        return LONG_CACHE
    if _STYLE.search(key):
        return SHORT_CACHE
    if is_thumbnail(key):
        return LONG_CACHE
    return None


def byte_range(header: str, size: int) -> tuple[int, int] | str | None:
    """The (first, last) byte a single-range Range header asks for.

    None for no header, a malformed one or several ranges: the whole object
    is sent then, as HTTP allows. UNSATISFIABLE when the range starts past
    the end of the object (a 416).
    """
    match = _BYTE_RANGE.match(header.strip())
    if not match or not size:
        return None
    first, last = match.groups()
    if first == "":
        if last == "":
            return None
        if int(last) == 0:
            return UNSATISFIABLE
        return max(size - int(last), 0), size - 1  # the last N bytes
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start >= size:
        return UNSATISFIABLE
    return (start, end) if start <= end else None


def cached(response, policy: str):
    response["Cache-Control"] = policy
    return response


def not_found():
    # The same answer for an unknown key, an unknown connection and a private
    # one, so the response never says which connections exist.
    return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)


class PublicView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]


class CatalogueView(PublicView):
    def get(self, _request):
        return cached(Response(layer_groups.catalogue()), SHORT_CACHE)


class LayerSearchView(PublicView):
    def get(self, _request):
        return cached(Response(layer_groups.layer_search()), SHORT_CACHE)


class CollectionListView(PublicView):
    def get(self, _request):
        groups = layer_groups.list_groups()
        return cached(
            Response([{k: v for k, v in group.items() if k != "items"} for group in groups]),
            SHORT_CACHE,
        )


class CollectionDetailView(PublicView):
    def get(self, _request, collection_id):
        group = layer_groups.get_group(collection_id)
        if group is None:
            return not_found()
        return cached(Response(group), SHORT_CACHE)


class ProxyView(PublicView):
    """Streams a public connection's object, honouring a single byte Range.

    Range support matters for cloud-native formats read in pieces: PMTiles
    tiles, COG tiles and a COPC's octree nodes. HEAD is answered from the
    object's metadata alone.
    """

    def get(self, request, conn_id, key):
        policy = cache_policy(key)
        conn = layer_groups.public_connections().filter(id=conn_id).first()
        if policy is None or conn is None:
            return not_found()
        client = client_for(conn)
        try:
            info = client.head_object(Bucket=conn.bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return not_found()
            logger.warning("Proxy could not read %s from %s", key, conn.id, exc_info=True)
            return Response({"error": "Storage unavailable"}, status=status.HTTP_502_BAD_GATEWAY)

        size = int(info["ContentLength"])
        content_type = info.get("ContentType", "application/octet-stream")
        requested = byte_range(request.headers.get("Range", ""), size)
        if requested == UNSATISFIABLE:
            response = HttpResponse(status=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE)
            response["Content-Range"] = f"bytes */{size}"
            response["Accept-Ranges"] = "bytes"
            return response
        assert not isinstance(requested, str)

        if request.method == "HEAD":
            body = iter(())
        else:
            try:
                s3_range = f"bytes={requested[0]}-{requested[1]}" if requested else None
                kwargs = {"Range": s3_range} if s3_range else {}
                body = client.get_object(Bucket=conn.bucket, Key=key, **kwargs)[
                    "Body"
                ].iter_chunks()
            except ClientError:
                logger.warning("Proxy could not read %s from %s", key, conn.id, exc_info=True)
                return Response(
                    {"error": "Storage unavailable"}, status=status.HTTP_502_BAD_GATEWAY
                )

        response = StreamingHttpResponse(
            body,
            content_type=content_type,
            status=status.HTTP_206_PARTIAL_CONTENT if requested else status.HTTP_200_OK,
        )
        response["Accept-Ranges"] = "bytes"
        if requested:
            response["Content-Range"] = f"bytes {requested[0]}-{requested[1]}/{size}"
            response["Content-Length"] = requested[1] - requested[0] + 1
        else:
            response["Content-Length"] = size
        response["Content-Disposition"] = f'inline; filename="{posixpath.basename(key)}"'
        return cached(response, policy)


class PresignedURLView(PublicView):
    """A presigned GET URL for a thumbnail, so an <img> tag can load it directly.

    Anonymous and read-only, so there is nothing for CSRF to protect: DRF
    views without session authentication are exempt.
    """

    def post(self, _request, conn_id, key):
        conn = layer_groups.public_connections().filter(id=conn_id).first()
        if conn is None or not is_thumbnail(key):
            return not_found()
        url = client_for(conn).generate_presigned_url(
            "get_object",
            Params={"Bucket": conn.bucket, "Key": key},
            ExpiresIn=PRESIGN_EXPIRY,
        )
        return Response({"url": url})
