"""Run the API with an in-memory DynamoDB. The cache is empty again after each restart."""

import os

import boto3
import uvicorn
from moto.server import ThreadedMotoServer

TABLE = "github-wrapped"


def create_table() -> None:
    boto3.client("dynamodb").create_table(
        TableName=TABLE,
        KeySchema=[{"AttributeName": "key", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "key", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


if __name__ == "__main__":
    os.environ |= {
        "TABLE_NAME": TABLE,
        "AWS_ENDPOINT_URL_DYNAMODB": "http://127.0.0.1:5001",
        "AWS_DEFAULT_REGION": "us-east-1",
        "AWS_ACCESS_KEY_ID": "local",
        "AWS_SECRET_ACCESS_KEY": "local",
    }
    ThreadedMotoServer(ip_address="127.0.0.1", port=5001, verbose=False).start()
    create_table()
    uvicorn.run("app.main:app", port=8000, reload=True, reload_dirs=["app"])
