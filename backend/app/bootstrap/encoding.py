"""HTTP content coding negotiation shared by static and live responses."""


def prefers_gzip(header: str) -> bool:
    weights = {}
    for entry in header.lower().split(","):
        coding, _, parameters = entry.strip().partition(";")
        try:
            quality = float(parameters.strip().removeprefix("q=")) if parameters else 1
        except ValueError:
            continue
        if 0 <= quality <= 1:
            weights[coding.strip()] = quality
    gzip = weights.get("gzip", weights.get("*", 0))
    return gzip > 0 and gzip >= weights.get("identity", 0)
