"""Bounded parsed metadata reuse; authorization and database reads remain live."""
from functools import lru_cache
import json
import pickle


@lru_cache(maxsize=16)
def _parsed(encoded):
    # Only pickle JSON primitives created here; never load pickled database,
    # file or network bytes. A fresh decoded object isolates each caller.
    return pickle.dumps(json.loads(encoded), protocol=5)


def profile_copy(encoded):
    # Key by the actual persisted value, so updates from other workers invalidate
    # immediately. Never share mutable profiles with callers or retain huge blobs.
    if len(encoded) > 262144:
        return json.loads(encoded)
    return pickle.loads(_parsed(encoded))
