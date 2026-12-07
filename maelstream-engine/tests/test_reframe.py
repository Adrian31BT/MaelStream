import pytest

from maelstream_engine.editing.reframe import FacecamRegion, build_layout_filter
from maelstream_engine.models.enums import Layout


@pytest.mark.parametrize("layout", list(Layout))
def test_every_layout_produces_a_graph_ending_in_vl(layout: Layout) -> None:
    graph = build_layout_filter(layout)
    assert graph.startswith("[0:v]")
    assert graph.endswith("[vl]")


@pytest.mark.parametrize(
    "region",
    [
        FacecamRegion(x=-0.1),
        FacecamRegion(w=0),
        FacecamRegion(x=0.9, w=0.3),  # se sale por la derecha
        FacecamRegion(y=0.9, h=0.3),  # se sale por abajo
        FacecamRegion(h=1.5),
    ],
)
def test_invalid_facecam_region_rejected(region: FacecamRegion) -> None:
    with pytest.raises(ValueError):
        build_layout_filter(Layout.FACECAM_TOP, region)


def test_facecam_region_is_used() -> None:
    graph = build_layout_filter(Layout.FACECAM_TOP, FacecamRegion(x=0.7, y=0.0, w=0.3, h=0.3))
    assert "iw*0.7" in graph and "ih*0.0" in graph
