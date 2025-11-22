.PHONY: install test proto clean

install:
	pip install -r requirements.txt
	cd ui && npm install

test:
	pytest tests/ -v

proto:
	python -m grpc_tools.protoc -I proto --python_out=cdwl_suite/api/generated --grpc_python_out=cdwl_suite/api/generated proto/api/v1/*.proto

clean:
	find . -type d -name __pycache__ -exec rm -r {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name "*.egg-info" -exec rm -r {} +
	rm -rf ui/node_modules ui/dist

run:
	python -m cdwl_suite.main

ui:
	cd ui && npm run dev

