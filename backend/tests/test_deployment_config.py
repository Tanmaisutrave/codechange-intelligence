"""Regression guards for Phase 8.14 Stage 1 deployment fixes (C1-C3).

These tests inspect the Docker/compose configuration files statically so that
the backend container keeps importing all storage modules, keeps the data root
writable for repository onboarding, and ships the JS/TS OXC parser runtime.
"""

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def test_dockerfile_copies_full_storage_package() -> None:
    """C1: the image must ship the entire storage package, not only history_store."""
    dockerfile = _read("backend/Dockerfile")
    assert "COPY storage/ ./storage/" in dockerfile
    # The two previously-missing registry modules must be importable from the image.
    for module in ("repository_registry", "experimental_registry"):
        assert (BACKEND_ROOT / "storage" / f"{module}.py").is_file()


def test_dockerfile_provisions_js_ts_parser_runtime() -> None:
    """C3: the image must install Node (with libatomic1) and the pinned rolldown parser module."""
    dockerfile = _read("backend/Dockerfile")
    assert "libatomic1" in dockerfile
    purge_lines = [line for line in dockerfile.splitlines() if "purge" in line]
    assert all("libatomic1" not in line for line in purge_lines)
    assert "nodejs.org/dist/" in dockerfile
    assert "node --version" in dockerfile
    assert "npm --version" in dockerfile
    assert "npm install --prefix /opt/ts-parser" in dockerfile
    assert "rolldown@${ROLLDOWN_VERSION}" in dockerfile
    assert "test -f /opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs" in dockerfile
    assert "TS_PARSER_MODULE_PATH=/opt/ts-parser/node_modules/rolldown/dist/parse-ast-index.mjs" in dockerfile
    # Writable onboarding data directories exist in the image.
    assert "/app/data/repositories" in dockerfile


def test_compose_data_root_is_writable_with_readonly_baseline() -> None:
    """C2: data root is RW; baseline/evaluation datasets stay read-only."""
    compose = _read("docker-compose.yml")
    # Writable root mount (no ':ro' suffix on the parent).
    assert "- ./backend/data:/app/data\n" in compose
    # Baseline and evaluation dataset subtrees remain protected.
    for sub in ("raw", "processed", "evaluation", "manifests"):
        assert f"- ./backend/data/{sub}:/app/data/{sub}:ro" in compose
    # No read-only mount of the whole data root may regress.
    assert "- ./backend/data:/app/data:ro" not in compose
    # Artifacts stay read-only; storage persists in a named volume.
    assert "- ./backend/artifacts:/app/artifacts:ro" in compose
    assert "backend_storage:/app/storage" in compose


def _nginx_blocks() -> dict[str, str]:
    """Split frontend/nginx.conf into location-block name -> body chunks."""
    text = _read("frontend/nginx.conf")
    blocks: dict[str, str] = {}
    current: str | None = None
    body: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("location ") and stripped.endswith("{"):
            if current is not None:
                blocks[current] = "\n".join(body)
            current = " ".join(stripped.split())[:-1].strip()
            body = []
        elif current is not None:
            if stripped == "}":
                blocks[current] = "\n".join(body)
                current = None
                body = []
            else:
                body.append(stripped)
    return blocks


def test_nginx_security_headers_in_all_static_locations() -> None:
    """H3: /assets/ and / location blocks must carry the security headers themselves.

    NGINX drops server-level add_header inheritance in any location that
    declares its own add_header, so both static locations must repeat
    X-Content-Type-Options, X-Frame-Options, and Referrer-Policy with `always`
    (covering error responses too).
    """
    blocks = _nginx_blocks()
    for name in ("location /assets/", "location /"):
        assert name in blocks, f"missing {name!r} in nginx.conf"
        body = blocks[name]
        for header in (
            "X-Content-Type-Options",
            "X-Frame-Options",
            "Referrer-Policy",
        ):
            assert f'add_header {header} ' in body, f"{header} missing in {name}"
            # The `always` parameter is required so error responses keep headers.
            header_lines = [ln for ln in body.splitlines() if f"add_header {header}" in ln]
            assert all(ln.rstrip().endswith("always;") for ln in header_lines), (
                f"{header} must use 'always' in {name}"
            )


def test_nginx_server_block_baseline_headers_present() -> None:
    conf = _read("frontend/nginx.conf")
    assert 'add_header X-Content-Type-Options "nosniff" always;' in conf
    assert 'add_header X-Frame-Options "DENIED" always;' in conf
    assert 'add_header Referrer-Policy "no-referrer" always;' in conf
    # Caching and SPA routing behavior must be preserved.
    assert "try_files $uri $uri/ /index.html;" in conf
    assert 'expires 30d;' in conf
    assert 'add_header Cache-Control "public, immutable" always;' in conf
    assert 'add_header Cache-Control "no-cache" always;' in conf
    assert "proxy_pass http://backend:8000/api/;" in conf
