import boto3
from botocore.config import Config

from .models import S3Connection


def client_for(connection: S3Connection):
    """Build a boto3 S3 client for one connection."""
    return boto3.client(
        "s3",
        endpoint_url=connection.endpoint,
        region_name=connection.region or "us-east-1",
        aws_access_key_id=connection.access_key,
        aws_secret_access_key=connection.secret_key,
        use_ssl=connection.use_ssl,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if connection.path_style else "virtual"},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 2},
        ),
    )
