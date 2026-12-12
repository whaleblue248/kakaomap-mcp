# make check = 시험 + 비밀값 검사. PY 로 파이썬을 고른다(기본 .venv).
PY ?= .venv/bin/python
FAKE_KEY = 0123456789abcdef0123456789abcdef

.PHONY: check test secrets
check: test secrets
	@echo "make check: 모두 통과"

test:
	HOME=$$(mktemp -d) $(PY) -m pytest -q -p no:cacheprovider

# 올라갈 파일만 본다(.gitignore 로 뺀 CLAUDE.md·.env 는 검사 밖).
# gitleaks 가 있으면 그것으로, 없으면 카카오 키 꼴(16진수 32자) 간단 검사. 시험용 가짜 키는 뺀다.
secrets:
	@if command -v gitleaks >/dev/null 2>&1; then gitleaks detect --no-banner --redact --source . ; \
	else echo "gitleaks 없음: 간단 검사로 대신"; \
	  hits=$$(git grep -nIE --untracked "(^|[^/0-9a-fA-F])[0-9a-fA-F]{32}([^0-9a-fA-F]|$$)" | grep -v "$(FAKE_KEY)" || true); \
	  if [ -n "$$hits" ]; then echo "$$hits" | cut -c1-120; echo "키처럼 보이는 값이 있습니다"; exit 1; fi; echo "secrets: 0건"; fi
