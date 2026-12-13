"""Single-object rendering and the schema shared by the two fleet profiles."""
import numpy as np
import pytest

from swi_iceberg import build_iceberg, to_ascii, to_json, to_raster


def test_width_remains_the_default():
    glyph = build_iceberg(np.arange(100))
    np.testing.assert_array_equal(to_raster(glyph, 60, 12),
                                  to_raster(glyph, 60, 12, profile="width"))
    assert to_ascii(glyph) == to_ascii(glyph, profile="width")
    assert to_raster(glyph, 60, 12).shape == (60, 12)
    assert (to_json(glyph)["spec_version"], to_json(glyph)["display_version"]) == ("1.1", "1.3.1")


def test_colour_uses_object_denominator_and_keeps_gaps():
    glyph = build_iceberg([-100] * 25 + [-12] * 25 + [12] * 25 + [100] * 25)
    # This sample's four values all fall in the envelope; occupied ranges are points.
    assert sum(glyph.population) == 100
    image = to_raster(glyph, 151, 12, profile="colour")
    assert image.dtype == np.uint8 and image.shape == (151, 12, 3)
    np.testing.assert_array_equal(image, np.repeat(image[:, :1], 12, axis=1))
    assert (image[:, 0] == [81, 126, 156]).all(axis=1).sum() == 4
    assert (image[:, 0] == [255, 255, 255]).all(axis=1).sum() == 146
    assert "(25, 25%)" in to_ascii(glyph, profile="colour")


def test_colour_tail_caps_and_collapsed_median():
    glyph = build_iceberg([-70] * 10 + [-1] * 40 + [1] * 40 + [70] * 10)
    raster = to_raster(glyph, 60, 8, profile="colour")
    assert glyph.topping == glyph.bottoming == 10
    np.testing.assert_array_equal(raster[0], raster[-1])
    assert not (raster[:4] == 255).all()
    assert "10%" in to_ascii(glyph, profile="colour")
    collapsed = build_iceberg([1] * 99 + [30])
    image = to_raster(collapsed, 9, 8, profile="colour")
    assert (image[4] == [15, 23, 42]).all()
    assert (image[:4] == 255).all() and (image[5:] == 255).all()
    assert to_json(collapsed)["topping"] == 1
    with pytest.raises(ValueError, match="profile"):
        to_raster(collapsed, 9, 8, profile="other")
