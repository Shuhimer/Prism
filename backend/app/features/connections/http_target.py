"""Build the same HTTPS targets for probes and imports before DNS checks."""

from urllib.parse import unquote, urlsplit

from fastapi import HTTPException


def valid_resource(path):
    if not isinstance(path, str) or not path.startswith("/"):
        return False
    decoded = unquote(path)
    return (
        not decoded.startswith("//")
        and ".." not in decoded.split("/")
        and not any(part in decoded for part in ("?", "#", "://", "\\"))
        and not any(ord(char) < 32 for char in decoded)
    )


def https_base(entry):
    base = entry.get("base_url")
    try:
        url = urlsplit(base if isinstance(base, str) else "")
        if (url.scheme == "https" and url.hostname and url.username is None
                and url.password is None and not url.query and not url.fragment
                and url.port != 0 and "?" not in base and "#" not in base):
            return base.rstrip("/")
    except ValueError:
        pass
    raise HTTPException(503, "HTTPS 연결 설정을 확인해 주세요.")


def rest_request(entry, table, token):
    path = entry.get("resources", {}).get(table)
    if not valid_resource(path):
        raise HTTPException(503, "REST 리소스 경로를 확인해 주세요.")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    return https_base(entry) + path, headers
