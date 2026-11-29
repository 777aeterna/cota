"""Entradas hostiles o fuera de dominio: respuesta clara, sin colgarse ni inventar resultados."""

import pytest
from fastapi.testclient import TestClient

from cota.api import create_app
from cota.core.units import are_compatible

cliente = TestClient(create_app(), raise_server_exceptions=False)
VAR = {"x": {"value": 1.0, "uncertainty": 0.1}}


@pytest.mark.parametrize("unidad", ["m**9**9**9", "m^9^9^9", "9**9**9", "m**2**2**2**2**2**2", "m**(9**9**9)",
                                    "9⁹⁹⁹⁹⁹⁹⁹⁹⁹", "m**1000", "2*m"])
def test_unidad_hostil_se_rechaza(unidad):
    with pytest.raises(ValueError):
        are_compatible(unidad, "m")


@pytest.mark.parametrize("unidad", ["m", "kg*m/s^2", "kg m s**-2", "m²", "s⁻¹", "1/s", "m**(1/2)", "Hz**0.5",
                                    "µm", "%", "degC", "mmHg", "inHg", "(m/s)**2"])
def test_unidad_legitima_se_acepta(unidad):
    are_compatible(unidad, "m")


def _val(v):
    return {"x": {"value": v, "uncertainty": 0.1}}


@pytest.mark.parametrize("ruta,cuerpo", [
    ("propagation/analytical", {"expression": "x/0", "variables": VAR}),
    ("propagation/analytical", {"expression": "log(x)", "variables": _val(0)}),
    ("propagation/analytical", {"expression": "sqrt(x)", "variables": _val(-1)}),
    ("propagation/analytical", {"expression": "1/x", "variables": _val(0)}),
    ("propagation/monte-carlo", {"expression": "x/0", "variables": VAR, "n_samples": 1000}),
    ("propagation/monte-carlo", {"expression": "log(0)*x", "variables": VAR, "n_samples": 1000}),
    ("propagation/monte-carlo", {"expression": "sqrt(-1)*x", "variables": VAR, "n_samples": 1000}),
    ("metrology/format", {"value": 1, "uncertainty": 5e-324}),
    ("metrology/combine", {"value": 1, "components": [{"uncertainty": 1e200, "dof": 1}]}),
    ("metrology/type-a", {"values": [1e308, -1e308, 1e308]}),
    ("fitting/linear", {"x": [1, 2, 3], "y": [1, 2, 3], "dy": [1e-320] * 3}),
    ("fitting/linear", {"x": [1e200, 2e200, 3e200], "y": [1, 2, 3], "dy": [1] * 3}),
    ("fitting/nonlinear", {"x": [0, 1, 2], "y": [1, 2, 3], "model": "custom", "custom_expression": "x", "param_names": ["x"]}),
    ("fitting/nonlinear", {"x": [0, 1, 2, 3], "y": [1, 2, 3, 4], "model": "custom", "custom_expression": "a*x", "param_names": ["a", "a"]}),
    ("data/parse-csv", {"text": '"' + "a" * 200_000}),
])
def test_entrada_fuera_de_dominio_da_400(ruta, cuerpo):
    r = cliente.post(f"/api/{ruta}", json=cuerpo)
    assert r.status_code == 400, r.text[:200]
    assert r.json()["detail"]


def test_monte_carlo_descarta_muestras_complejas():
    r = cliente.post("/api/propagation/monte-carlo", json={
        "expression": "(-1)**x", "variables": {"x": {"value": 0.5, "uncertainty": 0.0}}, "n_samples": 1000})
    assert r.status_code == 400


@pytest.mark.parametrize("ruta,cuerpo", [
    ("propagation/analytical", {"expression": "x", "variables": {"x" * 101: VAR["x"]}}),
    ("fitting/nonlinear", {"x": [1, 2, 3], "y": [1, 2, 3], "model": "z" * 1000}),
    ("data/export-latex", {"caption": "a" * 100_000, "columns": [{"name": "a", "values": [1]}]}),
    ("data/export-latex", {"columns": [{"name": "a" * 1000, "values": [1]}]}),
])
def test_textos_acotados(ruta, cuerpo):
    assert cliente.post(f"/api/{ruta}", json=cuerpo).status_code == 422
