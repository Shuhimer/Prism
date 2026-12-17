"""S3 transport for registered connections."""

from contextlib import closing

import boto3
from botocore.awsrequest import (
    AWSHTTPConnection,
    AWSHTTPConnectionPool,
    AWSHTTPSConnection,
    AWSHTTPSConnectionPool,
)
from botocore.config import Config

from .connector_proxy import connector_proxy
from .features.connections.repository import aws_credentials
from .net_safety import _FreshConnectionPool, _PinnedHTTP, _PinnedHTTPS, validate_endpoint


class _PinnedAWSHTTPConnection(_PinnedHTTP, AWSHTTPConnection):
    pass


class _PinnedAWSHTTPSConnection(_PinnedHTTPS, AWSHTTPSConnection):
    pass


class _PinnedAWSHTTPPool(_FreshConnectionPool, AWSHTTPConnectionPool):
    ConnectionCls = _PinnedAWSHTTPConnection


class _PinnedAWSHTTPSPool(_FreshConnectionPool, AWSHTTPSConnectionPool):
    ConnectionCls = _PinnedAWSHTTPSConnection


def s3_client(entry, timeout, *, max_attempts, addressing_style=None):
    endpoint = entry.get('endpoint_url') or None
    proxy = connector_proxy()
    if endpoint:
        validate_endpoint(endpoint)
    client = boto3.client(
        's3', endpoint_url=endpoint, region_name=entry.get('region') or None,
        **aws_credentials(entry),
        config=Config(
            connect_timeout=timeout, read_timeout=timeout,
            retries={'max_attempts': max_attempts},
            s3={'addressing_style': addressing_style} if addressing_style else None,
            proxies={},
        ),
    )
    if endpoint or proxy:
        # Keep botocore's verified TLS context, streaming, retries and signing.
        # The pool host is the actual authority selected by the endpoint rules.
        try:
            session = client._endpoint.http_session
            session._manager.pool_classes_by_scheme = {
                'https': _PinnedAWSHTTPSPool,
                'http': _PinnedAWSHTTPPool,
            }
        except Exception:
            client.close()
            raise
    return closing(client)
