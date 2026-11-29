import numpy as np
import pytest

from cota.core.fitting import fit_linear_weighted


def test_york_converge_con_pendientes_grandes():
    x = np.arange(1.0, 9.0)
    y = 3.0e6 * x + np.array([1, -2, 1, 0, -1, 2, -1, 0]) * 1e4
    r = fit_linear_weighted(x, y, dy=[1e4] * 8, dx=[0.01] * 8)
    assert r.parameters["m"].value == pytest.approx(3.0e6, rel=1e-2)


def test_york_avisa_si_no_converge():
    x = [0.586337, -0.663535, -0.613418, -1.605149, 0.729349, 0.806139]
    y = [-0.004764, 0.001633, -0.012926, -0.004718, 0.013780, 0.001357]
    dx = [23.3138, 0.22988, 36.5687, 6.75438, 37.7242, 0.004335]
    dy = [0.002332, 0.002247, 22.0939, 1.48030, 0.303989, 0.006572]
    with pytest.raises(ValueError, match="no convergió"):
        fit_linear_weighted(x, y, dy=dy, dx=dx)
