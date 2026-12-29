#!/bin/sh
# Put the API, the benchmark crawler and their packages in build/api, ready for Lambda.
set -e
cd "$(dirname "$0")"
rm -rf build
mkdir -p build/api

# lambda already includes boto3
uv export -q --project ../api --no-dev --no-emit-project --prune boto3 -o build/requirements.txt
uv pip install -q --target build/api --python-version 3.13 --python-platform aarch64-manylinux2014 \
  --only-binary :all: -r build/requirements.txt
cp -r ../api/app ../api/benchmark build/api
find build/api -name __pycache__ -type d -prune -exec rm -r {} +
