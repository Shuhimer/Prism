"""Bounded parsed metadata reuse; authorization and database reads remain live."""
from functools import lru_cache
import json
import pickle


def table_dimensions(profile):
    return {'rows': profile.get('rows'), 'columns': [
        {key: column[key] for key in ('name', 'dtype', 'missing', 'unique', 'unique_approximate') if key in column}
        for column in (profile.get('columns') or [])
    ]}


@lru_cache(maxsize=16)
def _parsed(encoded, dimensions_only):
    # Only pickle JSON primitives created here; never load pickled database,
    # file or network bytes. A fresh decoded object isolates each caller.
    profile = json.loads(encoded)
    return pickle.dumps(table_dimensions(profile) if dimensions_only else profile, protocol=5)


def profile_copy(encoded, *, dimensions_only=False):
    # Key by the actual persisted value, so updates from other workers invalidate
    # immediately. Never share mutable profiles with callers or retain huge blobs.
    if len(encoded) > 262144:
        profile = json.loads(encoded)
        return table_dimensions(profile) if dimensions_only else profile
    return pickle.loads(_parsed(encoded, dimensions_only))
