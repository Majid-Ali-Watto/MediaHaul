# Shortcuts for Linux and macOS. On Windows, use the commands in the README's "Commands" table.

PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin
DEV    := $(VENV)/.dev-installed

.PHONY: help install dev run check test lint format update shortcut uninstall-shortcut uninstall package clean

help:
	@echo "Using MediaHaul:"
	@echo "  make install             install it and add it to your applications menu"
	@echo "  make run                 start it"
	@echo "  make check               check that everything it needs is installed"
	@echo "  make update              update yt-dlp and the other packages (fixes most site breakages)"
	@echo "  make shortcut            add it to the applications menu again"
	@echo "  make uninstall-shortcut  remove it from the applications menu"
	@echo "  make uninstall           remove the shortcut and .venv (keeps settings and downloads)"
	@echo ""
	@echo "Developing it:"
	@echo "  make dev                 install with the development tools"
	@echo "  make test                run the tests"
	@echo "  make lint                check the code style"
	@echo "  make format              fix the code style"
	@echo "  make package             build the .deb installer into dist/ (Linux)"
	@echo "  make clean               remove .venv and build files"

install:
	$(PYTHON) scripts/install.py

$(DEV): pyproject.toml
	$(PYTHON) scripts/install.py --dev --no-shortcut
	@touch $@

dev: $(DEV)

run: $(DEV)
	$(BIN)/mediahaul

check: $(DEV)
	$(BIN)/mediahaul --check

test: $(DEV)
	$(BIN)/python -m unittest discover -s tests -v

lint: $(DEV)
	$(BIN)/ruff check src tests scripts

format: $(DEV)
	$(BIN)/ruff check --fix src tests scripts
	$(BIN)/ruff format src tests scripts

update:
	$(PYTHON) scripts/install.py --upgrade --no-shortcut

shortcut: $(DEV)
	$(BIN)/mediahaul --install-shortcut

uninstall-shortcut: $(DEV)
	$(BIN)/mediahaul --uninstall-shortcut

uninstall:
	$(PYTHON) scripts/install.py --uninstall

package: $(DEV)
	$(BIN)/python -m pip install --quiet -e ".[package]"
	$(BIN)/python scripts/build_package.py

clean:
	rm -rf $(VENV) build dist src/*.egg-info .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
