import pytest
from fastapi.testclient import TestClient

from cota.api import create_app
from cota.core.fitting import fit_nonlinear
from cota.core.validation import parse_safe_expression

cliente = TestClient(create_app())


@pytest.mark.parametrize("expr", [
    "x.free_symbols", "pi.func", "sin(x).args", "x[0]", "'a'*3", "lambda: 1", "[x]", "x if x else 1",
    "x < 1", "sin(x, x)", "open(x)", "Symbol('q')", "9**9**9", "(9**99)**99", "x**1000", "2**(50*50)", "x" * 201,
])
def test_rechaza_lo_que_no_es_matematica(expr):
    with pytest.raises(ValueError):
        parse_safe_expression(expr, ["x"])


@pytest.mark.parametrize("expr,nombres", [
    ("4*pi**2*L/T**2", ["L", "T"]), ("A*exp(-x/tau) + y0", ["x", "A", "tau", "y0"]),
    ("sqrt(abs(x)) + ln(x) + e**x + E", ["x"]), ("-x**2 + 1.5e-3", ["x"]), ("2**(x**2)", ["x"]),
    ("evaluacion*abierto", ["evaluacion", "abierto"]), ("e*x", ["e", "x"]), ("sin*x", ["sin", "x"]),
    ("x**-0.5 + x**(1/2)", ["x"]),
])
def test_acepta_expresiones_legitimas(expr, nombres):
    parse_safe_expression(expr, nombres)


def test_sin_dy_no_informa_chi_ni_p():
    r = fit_nonlinear([1, 2, 3, 4, 5], [1000, -900, 1100, -1000, 950], "linear")
    assert r.p_value is None and r.chi_squared is None and r.reduced_chi_squared is None
    assert r.residual_std > 100
    api = cliente.post("/api/fitting/nonlinear", json={"x": [1, 2, 3, 4], "y": [2, 4, 5, 9], "model": "linear"})
    assert api.status_code == 200 and api.json()["p_value"] is None


def test_con_dy_sigue_informando():
    r = fit_nonlinear([1, 2, 3, 4], [2, 4, 6, 8.1], "linear", dy=[0.1] * 4)
    assert r.p_value is not None and r.residual_std is None


def test_limites_de_tamano():
    n = 10_001
    r = cliente.post("/api/fitting/nonlinear", json={"x": [1] * n, "y": [1] * n, "model": "linear"})
    assert r.status_code == 422
    r = cliente.post("/api/units/compatible", json={"unit_from": "m" * 101, "unit_to": "m"})
    assert r.status_code == 422


def test_latex_escapa_texto():
    r = cliente.post("/api/data/export-latex", json={
        "caption": "50% de A_1 & B", "label": "tab:a}b", "columns": [{"name": "t_0 #", "values": [1.0]}]})
    tex = r.json()["latex"]
    assert r"50\% de A\_1 \& B" in tex and r"t\_0 \#" in tex and r"\label{tab:ab}" in tex
