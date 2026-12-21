"""Optional polygon geometry unit tests; no source GT is promoted."""
import pytest
pytest.importorskip("shapely")
from backend.tools.polygon_topology_check import polygon_iou


def poly(r):
    return [[r]]


def test_exact_overlap():
    a=poly([[0,0],[.5,0],[.5,.5],[0,.5]])
    b=poly([[.25,0],[.75,0],[.75,.5],[.25,.5]])
    assert polygon_iou(a,a)==1
    assert polygon_iou(a,b)==pytest.approx(1/3)


def test_invalid_is_not_silently_repaired():
    invalid=poly([[0,0],[1,1],[0,1],[1,0]])
    valid=poly([[0,0],[1,0],[1,1],[0,1]])
    with pytest.raises(ValueError):
        polygon_iou(invalid,valid)
