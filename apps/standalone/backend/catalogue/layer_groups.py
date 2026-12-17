"""The public catalogue and layer groups, read from each bucket's catalog.

A GeoPackage is published as a Portolan sub-catalog holding a folder per
layer; each such sub-catalog is a layer group and its child collections the
group's layers. Groups are read from the catalog rather than kept in the
database, so they always match the bucket and deleting or replacing layers
needs no separate upkeep.

Only connections marked public are ever read.
"""

import logging
import posixpath
import re
from collections.abc import Iterator
from typing import Any

from django.core.exceptions import ValidationError

from connections.models import S3Connection
from connections.s3 import client_for

from . import portolan
from .portolan import Bucket

logger = logging.getLogger(__name__)

# "<connection id>:<sub-catalog folder>", with the folder's "/" written as
# "~" so the id is one URL path segment.
_ID_SEPARATOR = ":"
_FOLDER_SEPARATOR = "~"

# A job's staged upload ("<parent>/sources/<uuid>/<file>"), not a layer.
SOURCE_ARTIFACT = re.compile(
    r"(^|/)sources/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/", re.IGNORECASE
)
# maplibre-cog-protocol only renders Web Mercator COGs. The converter writes
# one ("_3857") next to the original-CRS file, and only that one is offered.
_COG_3857 = re.compile(r"_3857\.tiff?$")


def public_connections():
    return S3Connection.objects.filter(is_public=True)


def bucket_for(conn: S3Connection) -> Bucket:
    return Bucket(client_for(conn), conn.bucket)


def group_id(connection_id: str, folder: str) -> str:
    return f"{connection_id}{_ID_SEPARATOR}{folder.replace('/', _FOLDER_SEPARATOR)}"


def parse_group_id(value: str) -> tuple[str, str] | None:
    connection_id, sep, folder = value.partition(_ID_SEPARATOR)
    if not sep or not folder:
        return None
    return connection_id, folder.replace(_FOLDER_SEPARATOR, "/")


def map_ready_format(key: str) -> str | None:
    """How Map Explorer draws `key`, or None when it is not a map-ready file."""
    lower = key.lower()
    if SOURCE_ARTIFACT.search(key):
        return None
    if lower.endswith(".pmtiles"):
        return "pmtiles"
    if _COG_3857.search(lower):
        return "cog"
    if lower.endswith(".copc.laz"):
        return "copc"
    return None


def _renderable(collection: dict[str, Any]) -> dict[str, Any] | None:
    """The asset or link Map Explorer draws for a layer.

    A vector layer's PMTiles (its rel=pmtiles link, or a "visual" asset in
    older layers), a raster's EPSG:3857 COG ("visual" asset), else its data,
    which for a point cloud is the COPC.
    """
    assets = collection.get("assets", {})
    pmtiles = next(
        (link for link in collection.get("links", []) if link.get("rel") == "pmtiles"), None
    )
    target: dict[str, Any] | None = pmtiles or assets.get("visual") or assets.get("data")
    return target


def _format_of(key: str, target: dict[str, Any]) -> str:
    lower = key.lower()
    if lower.endswith(".pmtiles"):
        return "pmtiles"
    if target.get("type") == portolan.COPC_MEDIA_TYPE or lower.endswith(".copc.laz"):
        return "copc"
    return "cog"


def _layer_item(layer: dict[str, Any]) -> dict[str, str] | None:
    """A layer as a group item: its renderable file."""
    collection = layer["collection"]
    target = _renderable(collection)
    if not target or not target.get("href"):
        return None
    key = posixpath.normpath(posixpath.join(layer["folder"], target["href"]))
    return {
        "name": collection.get("title") or posixpath.basename(layer["folder"]),
        "key": key,
        "format": _format_of(key, target),
    }


def _source_asset_key(layers: list[dict[str, Any]]) -> str | None:
    """The key of the group's original upload, from a layer's `source` asset."""
    for layer in layers:
        source = layer["collection"].get("assets", {}).get("source")
        if source and source.get("href"):
            return posixpath.normpath(posixpath.join(layer["folder"], source["href"]))
    return None


def _source_name(layers: list[dict[str, Any]], fallback: str) -> str:
    key = _source_asset_key(layers)
    return posixpath.basename(key) if key else fallback


def _connection_groups(conn: S3Connection, bucket: Bucket) -> list[dict[str, Any]]:
    layers = portolan.list_layers(bucket, str(conn.id)) or []
    by_catalog: dict[str, list[dict[str, Any]]] = {}
    for layer in layers:
        if layer.get("catalog"):
            by_catalog.setdefault(layer["catalog"], []).append(layer)
    groups = []
    for folder, members in by_catalog.items():
        items = [item for item in (_layer_item(layer) for layer in members) if item]
        if not items:
            continue
        name = members[0].get("catalog_title") or posixpath.basename(folder)
        groups.append(
            {
                "id": group_id(str(conn.id), folder),
                "connectionId": str(conn.id),
                "bucket": conn.bucket,
                "name": name,
                "sourceName": _source_name(members, name),
                "itemCount": len(items),
                "createdAt": max(
                    (layer["collection"].get("updated") or "" for layer in members), default=""
                ),
                "items": items,
            }
        )
    return groups


def list_groups() -> list[dict[str, Any]]:
    """Every layer group across the public connections, newest first."""
    groups: list[dict[str, Any]] = []
    for conn in public_connections():
        try:
            groups.extend(_connection_groups(conn, bucket_for(conn)))
        except Exception:
            # One unreachable bucket should not hide every other connection's groups.
            logger.warning("Could not read layer groups for connection %s", conn.id, exc_info=True)
    groups.sort(key=lambda group: group["createdAt"], reverse=True)
    return groups


def get_group(value: str) -> dict[str, Any] | None:
    """One layer group with its items. None if unknown or its connection is not public."""
    parsed = parse_group_id(value)
    if parsed is None:
        return None
    connection_id, _folder = parsed
    try:
        conn = public_connections().filter(id=connection_id).first()
    except ValidationError:  # not a UUID
        return None
    if conn is None:
        return None
    try:
        groups = _connection_groups(conn, bucket_for(conn))
    except Exception:
        logger.warning("Could not read layer groups for connection %s", conn.id, exc_info=True)
        return None
    return next((group for group in groups if group["id"] == value), None)


# -- The catalogue ------------------------------------------------------------


def _layer_entry(layer: dict[str, Any]) -> dict[str, Any] | None:
    """A published layer as a catalogue card: its renderable file, thumbnail, size."""
    item = _layer_item(layer)
    if item is None:
        return None
    collection = layer["collection"]
    folder = layer["folder"]
    thumbnail = collection.get("assets", {}).get("thumbnail")
    renderable = _renderable(collection) or {}
    return {
        "kind": "layer",
        **item,
        "folder": folder,
        "thumbnailKey": (
            posixpath.normpath(posixpath.join(folder, thumbnail["href"]))
            if thumbnail and thumbnail.get("href")
            else None
        ),
        "size": renderable.get("file:size"),
        "updated": collection.get("updated"),
    }


def _catalog_entries(conn: S3Connection, layers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Top-level layers and GeoPackage groups, in the catalog's order."""
    entries: list[dict[str, Any]] = []
    groups: dict[str, dict[str, Any]] = {}
    for layer in layers:
        entry = _layer_entry(layer)
        if entry is None:
            continue
        folder = layer.get("catalog")
        if not folder:
            entries.append(entry)
            continue
        if folder not in groups:
            groups[folder] = {
                "kind": "group",
                "id": group_id(str(conn.id), folder),
                "name": layer.get("catalog_title") or posixpath.basename(folder),
                "folder": folder,
                "layers": [],
                "_members": [],
            }
            entries.append(groups[folder])
        groups[folder]["layers"].append(entry)
        groups[folder]["_members"].append(layer)
    for group in groups.values():
        members = group.pop("_members")
        group["sourceName"] = _source_name(members, group["name"])
        group["sourceKey"] = _source_asset_key(members)
        group["itemCount"] = len(group["layers"])
        group["thumbnailKey"] = next(
            (entry["thumbnailKey"] for entry in group["layers"] if entry["thumbnailKey"]), None
        )
        group["updated"] = max((entry["updated"] or "" for entry in group["layers"]), default="")
    return entries


def _stem(key: str) -> str:
    """A file's name without its extension ("autzen" for "autzen.copc.laz")."""
    name = posixpath.basename(key)
    if name.lower().endswith(".copc.laz"):
        return name[: -len(".copc.laz")]
    return posixpath.splitext(name)[0]


def _iso(value: Any) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else value


def scan_map_ready(bucket: Bucket) -> Iterator[dict[str, Any]]:
    """Every map-ready object in the bucket: {'key', 'format', 'size', 'lastModified'}."""
    for obj in bucket.list_objects():
        fmt = map_ready_format(obj["Key"])
        if fmt:
            yield {
                "key": obj["Key"],
                "format": fmt,
                "size": obj.get("Size"),
                "lastModified": _iso(obj.get("LastModified")),
            }


def _scanned_entries(bucket: Bucket) -> list[dict[str, Any]]:
    """For a bucket without a catalog: its map-ready files as standalone layers.

    A sibling thumbnail.png is used when there is one.
    """
    keys = set()
    found = []
    for obj in bucket.list_objects():
        keys.add(obj["Key"])
        fmt = map_ready_format(obj["Key"])
        if fmt:
            found.append((obj, fmt))
    entries = []
    for obj, fmt in found:
        key = obj["Key"]
        folder = posixpath.dirname(key)
        thumbnail = f"{folder}/thumbnail.png" if folder else "thumbnail.png"
        entries.append(
            {
                "kind": "layer",
                "name": _stem(key),
                "key": key,
                "format": fmt,
                "folder": folder,
                "thumbnailKey": thumbnail if thumbnail in keys else None,
                "size": obj.get("Size"),
                "updated": _iso(obj.get("LastModified")),
            }
        )
    return entries


def catalogue() -> list[dict[str, Any]]:
    """Every public connection's layers for the catalogue page.

    Per connection: its catalog's top-level layers and GeoPackage groups in
    catalog order, or, for a bucket without a catalog, its map-ready files.
    Connections with nothing to show are left out.
    """
    sections = []
    for conn in public_connections():
        try:
            bucket = bucket_for(conn)
            layers = portolan.list_layers(bucket, str(conn.id))
            from_catalog = layers is not None
            entries = (
                _catalog_entries(conn, layers) if layers is not None else _scanned_entries(bucket)
            )
        except Exception:
            logger.warning("Could not read the catalogue of connection %s", conn.id, exc_info=True)
            continue
        if entries:
            sections.append(
                {
                    "connectionId": str(conn.id),
                    "connectionName": conn.name,
                    "bucket": conn.bucket,
                    "fromCatalog": from_catalog,
                    "entries": entries,
                }
            )
    return sections


def layer_search() -> dict[str, Any]:
    """Every map-ready file of every public connection, for the map's search box."""
    entries = []
    connections = list(public_connections())
    for conn in connections:
        try:
            for obj in scan_map_ready(bucket_for(conn)):
                entries.append(
                    {
                        "connectionId": str(conn.id),
                        "connectionName": conn.name,
                        "bucketName": conn.bucket,
                        "key": obj["key"],
                        "format": obj["format"],
                    }
                )
        except Exception:
            logger.warning("Could not list layers of connection %s", conn.id, exc_info=True)
    return {"hasConnections": bool(connections), "entries": entries}
