#!/bin/bash
# Generate Python code from Protobuf definitions

mkdir -p cdwl_suite/api/generated

python -m grpc_tools.protoc \
    -I proto \
    --python_out=cdwl_suite/api/generated \
    --grpc_python_out=cdwl_suite/api/generated \
    proto/api/v1/*.proto

echo "Protobuf files generated in cdwl_suite/api/generated/"

