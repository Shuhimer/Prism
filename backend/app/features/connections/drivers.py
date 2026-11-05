"""Shared driver-specific connection options for probes and extraction."""

def connection_args(kind,timeout):
    return {'mysql':{'connect_timeout':timeout,'read_timeout':timeout,'write_timeout':timeout},'mariadb':{'connect_timeout':timeout,'read_timeout':timeout,'write_timeout':timeout},'oracle':{'tcp_connect_timeout':timeout},'sqlserver':{'timeout':timeout},'trino':{'request_timeout':timeout},'snowflake':{'login_timeout':timeout,'network_timeout':timeout},'duckdb':{'read_only':True,'config':{'enable_external_access':'false','autoinstall_known_extensions':'false','autoload_known_extensions':'false'}},'sqlite':{'timeout':timeout}}.get(kind,{})
