"""Validadores numéricos y parseo seguro de expresiones simbólicas."""

from __future__ import annotations

import ast
from collections.abc import Sequence

import numpy as np
import sympy
from sympy.parsing.sympy_parser import parse_expr

_SAFE_MATH_FUNCTIONS: dict[str, object] = {
    "pi": sympy.pi,
    "E": sympy.E,
    "e": sympy.E,
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "asin": sympy.asin,
    "acos": sympy.acos,
    "atan": sympy.atan,
    "sinh": sympy.sinh,
    "cosh": sympy.cosh,
    "tanh": sympy.tanh,
    "exp": sympy.exp,
    "log": sympy.log,
    "ln": sympy.log,
    "sqrt": sympy.sqrt,
    "abs": sympy.Abs,
    "Abs": sympy.Abs,
}

_SAFE_SYMPY_GLOBALS: dict[str, object] = {
    "__builtins__": {},
    "Integer": sympy.Integer,
    "Float": sympy.Float,
    "Rational": sympy.Rational,
    "Symbol": sympy.Symbol,
    "Function": sympy.Function,
}

MAX_LARGO_EXPRESION = 200
MAX_EXPONENTE = 100
_TOPE_MAGNITUD = 10**9

_NOMBRES_CONSTANTES = frozenset({"pi", "e", "E"})
_NOMBRES_FUNCIONES = frozenset(_SAFE_MATH_FUNCTIONS) - _NOMBRES_CONSTANTES
_OPERADORES_BINARIOS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
_OPERADORES_UNARIOS = (ast.UAdd, ast.USub)


def validate_finite_array(
    values: Sequence[float] | np.ndarray,
    name: str,
    min_length: int = 1,
) -> np.ndarray:
    """Convierte una secuencia a ndarray float64 validando longitud mínima y valores finitos."""
    try:
        arr = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Los valores de '{name}' deben ser numéricos.") from exc

    if arr.ndim != 1:
        raise ValueError(f"'{name}' debe ser un arreglo unidimensional.")

    if len(arr) < min_length:
        raise ValueError(f"'{name}' requiere al menos {min_length} valores (se recibieron {len(arr)}).")

    if not np.all(np.isfinite(arr)):
        raise ValueError(f"Todos los valores de '{name}' deben ser finitos (no se admiten NaN ni infinitos).")

    return arr


def validate_positive_uncertainties(
    values: Sequence[float] | np.ndarray,
    name: str,
    expected_length: int,
) -> np.ndarray:
    """Valida que un arreglo de incertidumbres tenga la longitud esperada y todos sus valores > 0."""
    arr = validate_finite_array(values, name=name, min_length=1)
    if len(arr) != expected_length:
        raise ValueError(
            f"'{name}' debe tener exactamente {expected_length} valores (se recibieron {len(arr)})."
        )
    if np.any(arr <= 0):
        raise ValueError(f"Todas las incertidumbres en '{name}' deben ser estrictamente positivas (> 0).")
    return arr


def _magnitud(nodo: ast.expr) -> float:
    """Cota superior del número que un exponente puede producir, contando cada variable como 1.

    Las variables no eximen del control: pueden cancelarse (x - x + 9999).
    """
    if isinstance(nodo, ast.Constant):
        return float(max(1, min(abs(nodo.value), _TOPE_MAGNITUD)))
    if isinstance(nodo, ast.Name):
        return 4.0 if nodo.id in _NOMBRES_CONSTANTES else 1.0
    if isinstance(nodo, ast.UnaryOp):
        return _magnitud(nodo.operand)
    if isinstance(nodo, ast.Call):
        return _magnitud(nodo.args[0])
    izq, der = _magnitud(nodo.left), _magnitud(nodo.right)
    if isinstance(nodo.op, (ast.Add, ast.Sub)):
        total = izq + der
    elif isinstance(nodo.op, ast.Pow):
        # La base se acota antes de elevar para no desbordar el float.
        total = min(izq, 1e3) ** min(der, 100.0)
    else:
        # También la división: dividir por una fracción multiplica.
        total = izq * der
    return min(total, float(_TOPE_MAGNITUD))


def _contiene_logaritmo(nodo: ast.expr) -> bool:
    return any(isinstance(n, ast.Name) and n.id in ("log", "ln") for n in ast.walk(nodo))


def _exponente_acumulado(nodo: ast.expr, variables: set[str]) -> float:
    """Producto de los exponentes anidados; rechaza el árbol si supera MAX_EXPONENTE.

    Evita que SymPy calcule enteros gigantes, p. ej. 9**9**9 o ((9**99)*1)**99.
    """
    base: ast.expr | None = None
    exponente: ast.expr | None = None
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Pow):
        base, exponente = nodo.left, nodo.right
        es_e = isinstance(base, ast.Name) and base.id in ("e", "E") and base.id not in variables
        # e**(k*x) queda simbólico, salvo que un logaritmo lo convierta en otra potencia.
        if es_e and not _contiene_logaritmo(exponente):
            base, exponente = None, None
    elif isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "exp":
        if _contiene_logaritmo(nodo.args[0]):
            exponente = nodo.args[0]

    # Cada hijo se recorre una sola vez: repetirlo hace el costo exponencial en la profundidad.
    por_hijo = {
        id(h): _exponente_acumulado(h, variables)
        for h in ast.iter_child_nodes(nodo)
        if isinstance(h, ast.expr)
    }
    acumulado = max(por_hijo.values(), default=1.0)
    if exponente is None:
        return acumulado

    total = por_hijo.get(id(base), 1.0) * _magnitud(exponente)
    if total > MAX_EXPONENTE:
        raise ValueError(f"Expresión no permitida: exponente mayor que {MAX_EXPONENTE}.")
    return max(acumulado, total)


def _verificar_nodo(nodo: ast.expr, variables: set[str]) -> None:
    """Lista blanca: solo números, operadores aritméticos, nombres declarados y funciones conocidas."""
    if isinstance(nodo, ast.Constant) and type(nodo.value) in (int, float):
        return
    if isinstance(nodo, ast.Name):
        if nodo.id in variables or nodo.id in _NOMBRES_CONSTANTES:
            return
        raise ValueError(f"La expresión contiene símbolos desconocidos no declarados: {nodo.id}.")
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, _OPERADORES_UNARIOS):
        _verificar_nodo(nodo.operand, variables)
        return
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, _OPERADORES_BINARIOS):
        _verificar_nodo(nodo.left, variables)
        _verificar_nodo(nodo.right, variables)
        return
    if (
        isinstance(nodo, ast.Call)
        and isinstance(nodo.func, ast.Name)
        and nodo.func.id in _NOMBRES_FUNCIONES
        and nodo.func.id not in variables
        and len(nodo.args) == 1
        and not nodo.keywords
    ):
        _verificar_nodo(nodo.args[0], variables)
        return
    raise ValueError("Expresión no permitida: solo números, operadores, variables y funciones matemáticas.")


def parse_safe_expression(
    expression: str,
    allowed_symbols: Sequence[str],
) -> tuple[sympy.Expr, dict[str, sympy.Symbol]]:
    """Parsea una expresión matemática de forma segura sin usar eval() arbitrario."""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("La expresión matemática no puede estar vacía.")

    cleaned = expression.strip()
    if len(cleaned) > MAX_LARGO_EXPRESION:
        raise ValueError(f"Expresión no permitida: supera los {MAX_LARGO_EXPRESION} caracteres.")
    try:
        arbol = ast.parse(cleaned, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise ValueError(f"Expresión matemática inválida: '{cleaned}'.") from exc
    # Se revisa el árbol ANTES de que SymPy lo evalúe.
    _verificar_nodo(arbol.body, set(allowed_symbols))
    _exponente_acumulado(arbol.body, set(allowed_symbols))

    symbols_map: dict[str, sympy.Symbol] = {
        name: sympy.Symbol(name, real=True) for name in allowed_symbols
    }
    local_dict: dict[str, object] = {**_SAFE_MATH_FUNCTIONS, **symbols_map}

    try:
        expr = parse_expr(
            cleaned,
            local_dict=local_dict,
            global_dict=_SAFE_SYMPY_GLOBALS,
            evaluate=True,
        )
    except Exception as exc:
        raise ValueError(f"Expresión matemática inválida: '{cleaned}'. Detalle: {exc}") from exc

    if not isinstance(expr, sympy.Expr):
        raise ValueError(f"Expresión matemática inválida: '{cleaned}' no produce una expresión simbólica.")

    allowed_set = set(symbols_map.values())
    unknown = expr.free_symbols - allowed_set
    if unknown:
        unknown_names = ", ".join(sorted(str(s) for s in unknown))
        raise ValueError(
            f"La expresión contiene símbolos desconocidos no declarados: {unknown_names}."
        )

    return expr, symbols_map
