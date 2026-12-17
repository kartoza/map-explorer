"""Read-only access to a bucket's Portolan catalog.

A Portolan catalog is a STAC catalog.json at the bucket root. It links to
one collection.json per published layer folder, and to sub-catalogs (a
GeoPackage's group of layers) that link to their own layer folders. This
module only reads: nothing here writes to the bucket.
"""

import json
import logging
import posixpath
from collections.abc import Iterator
from typing import Any, cast

from botocore.exceptions import ClientError
from django.core.cache import cache

logger = logging.getLogger(__name__)

CATALOG_KEY = "catalog.json"
# Portolan's point cloud media type.
COPC_MEDIA_TYPE = "application/vnd.laszip+copc"
# How deep to follow sub-catalogs before giving up (guards against link loops).
MAX_CATALOG_DEPTH = 4
# Parsed layers are cached per catalog.json ETag: every publish or delete
# rewrites catalog.json, so a changed layer always means a new ETag.
CACHE_TTL = 300


class Bucket:
    """One bucket of one S3 connection, with the few reads the catalogue needs."""

    def __init__(self, client, name: str):
        self.client = client
        self.name = name

    def get_object(self, key: str) -> bytes:
        return cast(bytes, self.client.get_object(Bucket=self.name, Key=key)["Body"].read())

    def head(self, key: str) -> dict[str, Any]:
        return cast(dict[str, Any], self.client.head_object(Bucket=self.name, Key=key))

    def list_objects(self) -> Iterator[dict[str, Any]]:
        """Every object in the bucket, following continuation tokens."""
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.name):
            yield from page.get("Contents", [])


def load_json(bucket: Bucket, key: str) -> dict | None:
    try:
        return cast(dict, json.loads(bucket.get_object(key)))
    except Exception:
        return None


def catalog_collections(bucket: Bucket) -> list[dict[str, str]] | None:
    """[{'folder', 'title', 'catalog', 'catalog_title'}, ...] for every layer collection.

    Follows child links from the root catalog.json into sub-catalogs.
    `folder` is relative to the bucket root. `catalog` is the folder of the
    catalog that links it: "" for the root, or its sub-catalog's. None if
    the bucket has no readable root catalog.json.
    """
    root = load_json(bucket, CATALOG_KEY)
    if root is None:
        return None
    found: list[dict[str, str]] = []
    seen = {""}

    def walk(catalog: dict, catalog_folder: str, depth: int) -> None:
        prefix = f"{catalog_folder}/" if catalog_folder else ""
        catalog_title = catalog.get("title") or catalog_folder
        for link in catalog.get("links", []):
            if link.get("rel") != "child":
                continue
            path = posixpath.normpath(prefix + str(link.get("href", "")).removeprefix("./"))
            if path.endswith("/collection.json"):
                folder = path.removesuffix("/collection.json")
                found.append(
                    {
                        "folder": folder,
                        "title": link.get("title") or folder,
                        "catalog": catalog_folder,
                        "catalog_title": catalog_title if catalog_folder else "",
                    }
                )
            elif path.endswith(f"/{CATALOG_KEY}") and depth < MAX_CATALOG_DEPTH:
                sub_folder = path.removesuffix(f"/{CATALOG_KEY}")
                sub_catalog = load_json(bucket, path) if sub_folder not in seen else None
                seen.add(sub_folder)
                if sub_catalog:
                    walk(sub_catalog, sub_folder, depth + 1)

    walk(root, "", 0)
    return found


def list_layers(bucket: Bucket, conn_id: str) -> list[dict[str, Any]] | None:
    """[{'folder', 'collection', 'catalog', 'catalog_title'}, ...] for each layer in the catalog.

    None when the bucket has no catalog, which tells the caller to scan the
    bucket for map-ready files instead.
    """
    try:
        etag = bucket.head(CATALOG_KEY)["ETag"]
    except ClientError:
        return None
    cache_key = f"catalogue:portolan:{conn_id}:{etag}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cast(list[dict[str, Any]], cached)

    refs = catalog_collections(bucket)
    if refs is None:
        logger.warning("Unreadable catalog.json in connection %s", conn_id)
        return None
    layers = []
    for ref in refs:
        collection = load_json(bucket, f"{ref['folder']}/collection.json")
        if collection is None:
            continue
        layers.append(
            {
                "folder": ref["folder"],
                "collection": collection,
                # The sub-catalog (GeoPackage layer group) holding it; "" for the root.
                "catalog": ref["catalog"],
                "catalog_title": ref["catalog_title"],
            }
        )
    cache.set(cache_key, layers, CACHE_TTL)
    return layers
