"""Límites del servidor: tamaño del pedido, frecuencia, host y tiempo de cálculo."""

import time

import pytest
from fastapi.testclient import TestClient

from cota.api import create_app, limits


def _cliente(**env):
    return TestClient(create_app(), raise_server_exceptions=False, **env)


def test_pedido_demasiado_grande():
    r = _cliente().post("/api/metrology/type-a", content=b" " * (limits.MAX_BODY + 1),
                        headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_pedido_grande_sin_content_length():
    trozos = (b" " * 1_000_000 for _ in range(limits.MAX_BODY // 1_000_000 + 2))
    r = _cliente().post("/api/metrology/type-a", content=trozos, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_host_ajeno_rechazado():
    c = _cliente()
    assert c.get("/api/health", headers={"host": "evil.example"}).status_code == 400
    for host in ("localhost:8000", "127.0.0.1:8000", "[::1]:8000"):
        assert c.get("/api/health", headers={"host": host}).status_code == 200


def test_limite_de_frecuencia(monkeypatch):
    monkeypatch.setenv("COTA_RATE_LIMIT", "3")
    c = _cliente()
    assert [c.get("/api/health").status_code for _ in range(4)] == [200, 200, 200, 429]
    assert c.get("/").status_code == 200  # los estáticos no cuentan


def _dormir(segundos):
    time.sleep(segundos)
    return segundos


def _fallar():
    raise ValueError("falla controlada")


def test_calculo_con_tiempo_maximo():
    inicio = time.monotonic()
    with pytest.raises(ValueError, match="tiempo máximo"):
        limits.run_limited(_dormir, 60, timeout=1)
    assert time.monotonic() - inicio < 30
    assert limits.run_limited(_dormir, 0, timeout=5) == 0  # el trabajador se repone
    with pytest.raises(ValueError, match="falla controlada"):
        limits.run_limited(_fallar, timeout=5)


def test_formula_lenta_se_corta(monkeypatch):
    monkeypatch.setenv("COTA_TIMEOUT_S", "3")
    r = _cliente().post("/api/propagation/analytical", json={
        "expression": "sin((x-sin(exp(999999999))))*abs(x-sin(e**999999999))",
        "variables": {"x": {"value": 1.0, "uncertainty": 0.1}}})
    assert r.status_code == 400
