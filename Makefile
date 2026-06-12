.PHONY: run test docker clean

run:
	uvicorn server.main:app --host 127.0.0.1 --port 8000 --reload

test:
	pytest tests/ -v

docker:
	docker build -t albon-pbr-mvp .

docker-run:
	docker run -p 8000:8000 albon-pbr-mvp

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache
