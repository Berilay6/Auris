"""Errors shared by the stores and the API layer.

A missing record is not a bad request. Bad ids raise InvalidIdError and
model checks raise pydantic's ValidationError, both ValueError subclasses
(HTTP 400 at the API). NotFoundError is a LookupError instead, so the API can
tell the two apart and answer HTTP 404.
"""

from __future__ import annotations


class NotFoundError(LookupError):
    """A record with a valid id does not exist (HTTP 404 at the API).

    ``kind`` names the record, for example "scenario", "job" or
    "intervention"; ``item_id`` is the id that was asked for.
    """

    def __init__(self, kind: str, item_id: str) -> None:
        super().__init__(f"{kind} not found: {item_id}")
        self.kind = kind
        self.item_id = item_id
