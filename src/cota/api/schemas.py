"""Contratos Pydantic v2 para la API REST de Cota."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

MAX_PUNTOS = 10_000
MAX_VARIABLES = 20
MAX_EXPRESION = 200
MAX_UNIDAD = 100
MAX_CSV = 1_000_000
MAX_NOMBRE = 100
MAX_TITULO = 1_000

Nombre = Annotated[str, StringConstraints(max_length=MAX_NOMBRE)]


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str


# --- Metrología ---


class TypeARequest(BaseModel):
    values: list[float] = Field(..., min_length=2, max_length=MAX_PUNTOS)


class TypeAResponse(BaseModel):
    mean: float
    std_dev: float
    std_uncertainty: float
    dof: int
    n: int
    median: float
    shapiro_p_value: float | None


class TypeBRequest(BaseModel):
    half_width: float = Field(..., ge=0.0)
    distribution: Literal["rectangular", "triangular", "normal"] = "rectangular"
    divisor: float | None = Field(default=None, gt=0.0)
    dof: float | None = Field(default=None, gt=0.0)


class TypeBResponse(BaseModel):
    value: float
    distribution: Literal["rectangular", "triangular", "normal"]
    std_uncertainty: float
    dof: float | None


class UncertaintyComponentIn(BaseModel):
    uncertainty: float = Field(..., ge=0.0)
    dof: float | None = Field(default=None, gt=0.0)


class CombineUncertaintiesRequest(BaseModel):
    value: float
    components: list[UncertaintyComponentIn] = Field(..., min_length=1, max_length=MAX_VARIABLES)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    sig_figs: int | None = Field(default=None, ge=1, le=6)


class CombineUncertaintiesResponse(BaseModel):
    value: float
    combined_uncertainty: float
    effective_dof: float | None
    coverage_factor: float
    expanded_uncertainty: float
    confidence_level: float
    formatted_text: str
    formatted_latex: str


class FormatMeasurementRequest(BaseModel):
    value: float
    uncertainty: float = Field(..., ge=0.0)
    sig_figs: int | None = Field(default=None, ge=1, le=6)


class FormatMeasurementResponse(BaseModel):
    formatted_text: str
    formatted_latex: str


# --- Unidades ---


class UnitCompatibilityRequest(BaseModel):
    unit_from: str = Field(..., min_length=1, max_length=MAX_UNIDAD)
    unit_to: str = Field(..., min_length=1, max_length=MAX_UNIDAD)


class UnitCompatibilityResponse(BaseModel):
    compatible: bool
    unit_from_latex: str
    unit_to_latex: str


class UnitConvertRequest(BaseModel):
    values: list[float] = Field(..., min_length=1, max_length=MAX_PUNTOS)
    unit_from: str = Field(..., min_length=1, max_length=MAX_UNIDAD)
    unit_to: str = Field(..., min_length=1, max_length=MAX_UNIDAD)
    uncertainties: list[float] | None = Field(default=None, max_length=MAX_PUNTOS)


class UnitConvertResponse(BaseModel):
    values: list[float]
    uncertainties: list[float] | None
    unit_to_latex: str


# --- Propagación ---


class VariableSpecIn(BaseModel):
    value: float
    uncertainty: float = Field(..., ge=0.0)
    distribution: Literal["normal", "uniform", "triangular"] = "normal"


class CovarianceEntryIn(BaseModel):
    var1: Nombre
    var2: Nombre
    covariance: float


class AnalyticalPropagationRequest(BaseModel):
    expression: str = Field(..., min_length=1, max_length=MAX_EXPRESION)
    variables: dict[Nombre, VariableSpecIn] = Field(..., min_length=1, max_length=MAX_VARIABLES)
    covariances: list[CovarianceEntryIn] | None = Field(default=None, max_length=MAX_VARIABLES * MAX_VARIABLES)


class AnalyticalPropagationResponse(BaseModel):
    value: float
    uncertainty: float
    partial_derivatives: dict[str, float]
    variance_contributions: dict[str, float]
    formula_latex: str
    formatted_text: str
    formatted_latex: str


class MonteCarloPropagationRequest(BaseModel):
    expression: str = Field(..., min_length=1, max_length=MAX_EXPRESION)
    variables: dict[Nombre, VariableSpecIn] = Field(..., min_length=1, max_length=MAX_VARIABLES)
    n_samples: int = Field(default=100_000, ge=100, le=500_000)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    seed: int | None = None
    bins: int = Field(default=50, ge=5, le=200)


class MonteCarloPropagationResponse(BaseModel):
    mean: float
    std_dev: float
    median: float
    ci_low: float
    ci_high: float
    confidence_level: float
    n_samples: int
    histogram_counts: list[int]
    histogram_edges: list[float]
    formatted_text: str
    formatted_latex: str


# --- Ajuste de Curvas ---


class FitModelInfo(BaseModel):
    id: str
    name: str
    formula_latex: str
    parameters: list[str]


class FitModelsCatalogResponse(BaseModel):
    models: list[FitModelInfo]


class FitParameterOut(BaseModel):
    name: str
    value: float
    uncertainty: float


class LinearFitRequest(BaseModel):
    x: list[float] = Field(..., min_length=3, max_length=MAX_PUNTOS)
    y: list[float] = Field(..., min_length=3, max_length=MAX_PUNTOS)
    dy: list[float] = Field(..., min_length=3, max_length=MAX_PUNTOS)
    dx: list[float] | None = Field(default=None, max_length=MAX_PUNTOS)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    grid_points: int = Field(default=100, ge=20, le=500)


class NonlinearFitRequest(BaseModel):
    x: list[float] = Field(..., min_length=3, max_length=MAX_PUNTOS)
    y: list[float] = Field(..., min_length=3, max_length=MAX_PUNTOS)
    model: str = Field(..., min_length=1, max_length=MAX_NOMBRE)
    dy: list[float] | None = Field(default=None, max_length=MAX_PUNTOS)
    p0: dict[Nombre, float] | None = Field(default=None, max_length=MAX_VARIABLES)
    custom_expression: str | None = Field(default=None, max_length=MAX_EXPRESION)
    param_names: list[Nombre] | None = Field(default=None, max_length=MAX_VARIABLES)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    grid_points: int = Field(default=100, ge=20, le=500)


class FitResponse(BaseModel):
    model_name: str
    parameters: dict[str, FitParameterOut]
    covariance_matrix: list[list[float]]
    chi_squared: float | None
    reduced_chi_squared: float | None
    dof: int
    p_value: float | None
    r_squared: float
    residuals: list[float]
    normalized_residuals: list[float]
    curve_x: list[float]
    curve_y: list[float]
    band_low: list[float]
    band_high: list[float]
    residual_std: float | None = None


# --- Datos (CSV / LaTeX) ---


class ParseCsvRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_CSV)
    decimal_comma: bool | None = None


class ParseCsvResponse(BaseModel):
    headers: list[str]
    rows: list[list[float]]
    delimiter: str


class LatexColumnIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=MAX_NOMBRE)
    unit: str | None = Field(default=None, max_length=MAX_UNIDAD)
    values: list[float] = Field(..., min_length=1, max_length=MAX_PUNTOS)
    uncertainties: list[float] | None = Field(default=None, max_length=MAX_PUNTOS)


class ExportLatexRequest(BaseModel):
    caption: str = Field(default="Resultados experimentales", max_length=MAX_TITULO)
    label: str = Field(default="tab:resultados", max_length=MAX_NOMBRE)
    columns: list[LatexColumnIn] = Field(..., min_length=1, max_length=MAX_VARIABLES)
    sig_figs: int | None = Field(default=None, ge=1, le=6)


class ExportLatexResponse(BaseModel):
    latex: str
