"""Potencias que obligarían a SymPy a calcular enteros gigantes."""

import pytest

from cota.core.validation import parse_safe_expression


@pytest.mark.parametrize("expr", [
    "9**(9**9*e/e)",
    "(((9**99)*1)**99*1)**99",
    "((x-x+9)**99)**99",
    "sqrt(9**99)**99",
    "9**(x-x+99*99*99*99)",
    "9**sqrt(99**4)",
    "9**(99/(1/99/99/99))",
    "exp(99*99*99*99*log(9))",
    "e**(99*99*99*99*ln(9))",
])
def test_rechaza_potencias_gigantes(expr):
    with pytest.raises(ValueError, match="exponente"):
        parse_safe_expression(expr, ["x"])


@pytest.mark.parametrize("expr", [
    "A*exp(-1000*x)",
    "e**(-1000*x)",
    "A*exp(-(x - mu)**2/(2*s**2))",
    "exp(-(log(x) - mu)**2/(2*s**2))",
    "(x**2 + 1)**3",
    "x**(2*pi)",
])
def test_acepta_exponentes_fisicos(expr):
    parse_safe_expression(expr, ["x", "A", "mu", "s"])


@pytest.mark.parametrize("expr", [
    "x**((999999999)**99)",
    "(" * 30 + "x" + "**1)" * 30,
    "x" + "**1" * 60,
])
def test_casos_limite_terminan_con_respuesta(expr):
    try:
        parse_safe_expression(expr, ["x"])
    except ValueError:
        pass
