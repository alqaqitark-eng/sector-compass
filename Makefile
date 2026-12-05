.PHONY: build test serve
build:  ## fetch Coingecko data and write docs/data/*
	python3 -m compass.build
test:   ## offline unit tests
	python3 -m unittest discover -s tests -t . -v
serve:  ## open http://localhost:8080
	python3 -m http.server -d docs 8080
