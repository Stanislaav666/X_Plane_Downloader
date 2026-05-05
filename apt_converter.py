from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum, EnumMeta
from pathlib import Path
from typing import Optional, Union, get_args, get_origin, get_type_hints

import fiona
import numpy as np
from bezier.curve import Curve
from fiona.transform import transform_geom
from rich.logging import RichHandler

try:
    from xplane_airports import AptDat
    from xplane_airports.AptDat import RowCode
except ImportError as e:
    raise ImportError(
        "Could not import xplane_airports. "
        "Install https://github.com/X-Plane/xplane_airports."
    ) from e


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(show_path=False, omit_repeated_times=False)],
)
logger = logging.getLogger("xplane_apt_convert")
logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# BIterator
# ---------------------------------------------------------------------------

class BIterator:
    def __init__(self, seq):
        self._seq = seq
        self._idx = -1

    def __iter__(self):
        return self

    def __next__(self):
        self._idx += 1
        if self._idx >= len(self._seq):
            self._idx -= 1
            raise StopIteration()
        return self._seq[self._idx]

    def unnext(self):
        self._idx -= 1
        if self._idx < -1:
            self._idx += 1
            raise IndexError("Can't go back any further.")

    def has_next(self):
        return self._idx < (len(self._seq) - 1)


# ---------------------------------------------------------------------------
# Bezier geometry
# ---------------------------------------------------------------------------

_DEFAULT_BEZIER_RESOLUTION = 16


def _calculate_quadratic_bezier(p0, p1, p2, resolution):
    if p0 == p2:
        return [p0]
    curve = Curve.from_nodes(np.asarray([p0, p1, p2]).T)
    curve_points = curve.evaluate_multi(np.linspace(0.0, 1.0, resolution))
    return curve_points.T.tolist()


def _calculate_cubic_bezier(p0, p1, p2, p3, resolution):
    if p0 == p3:
        return [p0]
    curve = Curve.from_nodes(np.asarray([p0, p1, p2, p3]).T)
    curve_points = curve.evaluate_multi(np.linspace(0.0, 1.0, resolution))
    return curve_points.T.tolist()


def _calculate_bezier(p0, p1, p2, p3=None, resolution=_DEFAULT_BEZIER_RESOLUTION):
    if p3 is None:
        return _calculate_quadratic_bezier(p0, p1, p2, resolution)
    else:
        return _calculate_cubic_bezier(p0, p1, p2, p3, resolution)


def get_paths(row_iterator, bezier_resolution, mode="line"):
    assert mode == "line" or mode == "polygon"

    coordinates = []
    properties = {}

    def _start_segment():
        nonlocal coordinates, properties
        coordinates = []
        properties = {}

    def _finish_segment():
        nonlocal coordinates, properties
        if len(coordinates) > 1:
            prev_c = None
            fixed_coordinates = []
            for c in coordinates:
                if prev_c is not None and tuple(c) == tuple(prev_c):
                    continue
                fixed_coordinates.append(c)
                prev_c = c
            coordinates_list.append(fixed_coordinates)
            properties_list.append(properties)

    def _process_row(is_bezier, tokens):
        nonlocal in_bezier, temp_bezier_nodes, coordinates, properties
        lat, lon = float(tokens[1]), float(tokens[2])

        if not is_bezier:
            if in_bezier:
                temp_bezier_nodes.append((lon, lat))
                coordinates.extend(_calculate_bezier(*temp_bezier_nodes))
                temp_bezier_nodes = []
            else:
                coordinates.append((lon, lat))

            in_bezier = False

            painted_line_type = int(tokens[3]) if len(tokens) > 3 else None
            lighting_line_type = int(tokens[4]) if len(tokens) > 4 else None

            if mode == "line" and (
                (
                    painted_line_type is not None
                    and properties.get("painted_line_type") is not None
                    and painted_line_type != properties["painted_line_type"]
                )
                or (
                    lighting_line_type is not None
                    and properties.get("lighting_line_type") is not None
                    and lighting_line_type != properties["lighting_line_type"]
                )
            ):
                if row_iterator.has_next():
                    _finish_segment()
                    _start_segment()
                    row_iterator.unnext()
            else:
                if painted_line_type is not None:
                    properties["painted_line_type"] = painted_line_type
                if lighting_line_type is not None:
                    properties["lighting_line_type"] = lighting_line_type

        else:
            bzp_lat, bzp_lon = float(tokens[3]), float(tokens[4])

            if in_bezier:
                diff_lat = bzp_lat - lat
                diff_lon = bzp_lon - lon
                mirr_lat = lat - diff_lat
                mirr_lon = lon - diff_lon

                temp_bezier_nodes.append((mirr_lon, mirr_lat))
                temp_bezier_nodes.append((lon, lat))
                coordinates.extend(
                    _calculate_bezier(*temp_bezier_nodes, resolution=bezier_resolution)
                )
                temp_bezier_nodes = []
            else:
                if len(coordinates):
                    diff_lat = bzp_lat - lat
                    diff_lon = bzp_lon - lon
                    mirr_lat = lat - diff_lat
                    mirr_lon = lon - diff_lon

                    temp_bezier_nodes.append(coordinates[-1])
                    temp_bezier_nodes.append((mirr_lon, mirr_lat))
                    temp_bezier_nodes.append((lon, lat))
                    coordinates.extend(
                        _calculate_bezier(
                            *temp_bezier_nodes, resolution=bezier_resolution
                        )
                    )
                    temp_bezier_nodes = []

            temp_bezier_nodes.append((lon, lat))
            temp_bezier_nodes.append((bzp_lon, bzp_lat))

            in_bezier = True

            painted_line_type = int(tokens[5]) if len(tokens) > 5 else None
            lighting_line_type = int(tokens[6]) if len(tokens) > 6 else None

            if mode == "line" and (
                (
                    painted_line_type is not None
                    and properties.get("painted_line_type") is not None
                    and painted_line_type != properties["painted_line_type"]
                )
                or (
                    lighting_line_type is not None
                    and properties.get("lighting_line_type") is not None
                    and lighting_line_type != properties["lighting_line_type"]
                )
            ):
                if row_iterator.has_next():
                    _finish_segment()
                    _start_segment()
                    row_iterator.unnext()
            else:
                if painted_line_type is not None:
                    properties["painted_line_type"] = painted_line_type
                if lighting_line_type is not None:
                    properties["lighting_line_type"] = lighting_line_type

    coordinates_list = []
    properties_list = []
    more_segments = True

    while more_segments:
        temp_bezier_nodes = []
        in_bezier = False
        first_row = None
        first_row_is_bezier = None

        _start_segment()

        for row in row_iterator:
            if first_row is None:
                first_row = row
                first_row_is_bezier = row.row_code in [
                    RowCode.LINE_CURVE,
                    RowCode.RING_CURVE,
                    RowCode.END_CURVE,
                ]

            row_code = row.row_code
            tokens = row.tokens

            if row_code == RowCode.LINE_SEGMENT:
                _process_row(False, tokens)
            elif row_code == RowCode.LINE_CURVE:
                _process_row(True, tokens)
            elif row_code == RowCode.RING_SEGMENT:
                _process_row(False, tokens)
                _process_row(first_row_is_bezier, first_row.tokens)
                break
            elif row_code == RowCode.RING_CURVE:
                _process_row(True, tokens)
                _process_row(first_row_is_bezier, first_row.tokens)
                break
            elif row_code == RowCode.END_SEGMENT:
                _process_row(False, tokens)
                break
            elif row_code == RowCode.END_CURVE:
                _process_row(True, tokens)
                break
            else:
                row_iterator.unnext()
                more_segments = False
                break
        else:
            more_segments = False

        _finish_segment()

    assert len(coordinates_list) == len(properties_list)
    return coordinates_list, properties_list


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

logged_unknowns = set()


class FallbackEnumMeta(EnumMeta):
    class Fallback:
        def __init__(self, name):
            self.name = name

    def __call__(cls, value, names=None, *args, **kwargs):
        try:
            return EnumMeta.__call__(cls, value, names=None, *args, **kwargs)
        except ValueError:
            if names is not None:
                raise
            if value is None:
                return FallbackEnumMeta.Fallback(None)
            else:
                if (cls, value) not in logged_unknowns:
                    logger.warning(f"Unknown value {value} found for {cls.__name__}.")
                    logged_unknowns.add((cls, value))
                return FallbackEnumMeta.Fallback(f"UNKNOWN_{value}")


class FallbackEnum(Enum, metaclass=FallbackEnumMeta):
    pass


class LineType(FallbackEnum):
    NONE = 0
    SOLID_YELLOW = 1
    BROKEN_YELLOW = 2
    DOUBLE_SOLID_YELLOW = 3
    RUNWAY_HOLD = 4
    OTHER_HOLD = 5
    ILS_HOLD = 6
    ILS_CRITICAL_CENTERLINE = 7
    SEPARATED_BROKEN_YELLOW = 8
    SEPARATED_DOUBLE_BROKEN_YELLOW = 9
    WIDE_SOLID_YELLOW = 10
    WIDE_ILS_CRITICAL_CENTERLINE = 11
    WIDE_RUNWAY_HOLD = 12
    WIDE_OTHER_HOLD = 13
    WIDE_ILS_HOLD = 14
    SOLID_YELLOW_WITH_BLACK_BORDER = 51
    BROKEN_YELLOW_WITH_BLACK_BORDER = 52
    DOUBLE_SOLID_YELLOW_WITH_BLACK_BORDER = 53
    RUNWAY_HOLD_WITH_BLACK_BORDER = 54
    OTHER_HOLD_WITH_BLACK_BORDER = 55
    ILS_HOLD_WITH_BLACK_BORDER = 56
    ILS_CRITICAL_CENTERLINE_WITH_BLACK_BORDER = 57
    SEPARATED_BROKEN_YELLOW_WITH_BLACK_BORDER = 58
    SEPARATED_DOUBLE_BROKEN_YELLOW_WITH_BLACK_BORDER = 59
    WIDE_SOLID_YELLOW_WITH_BLACK_BORDER = 60
    WIDE_ILS_CRITICAL_CENTERLINE_WITH_BLACK_BORDER = 61
    WIDE_RUNWAY_HOLD_WITH_BLACK_BORDER = 62
    WIDE_OTHER_HOLD_WITH_BLACK_BORDER = 63
    WIDE_ILS_HOLD_WITH_BLACK_BORDER = 64
    VERY_WIDE_YELLOW = 19
    SOLID_WHITE = 20
    CHEQUERED_WHITE = 21
    BROKEN_WHITE = 22
    SHORT_BROKEN_WHITE = 23
    WIDE_SOLID_WHITE = 24
    WIDE_BROKEN_WHITE = 25
    SOLID_RED = 30
    BROKEN_RED = 31
    WIDE_SOLID_RED = 32
    SOLID_ORANGE = 40
    SOLID_BLUE = 41
    SOLID_GREEN = 42
    SOLID_WHITE_WITH_BLACK_BORDER = 70
    CHEQUERED_WHITE_WITH_BLACK_BORDER = 71
    BROKEN_WHITE_WITH_BLACK_BORDER = 72
    SHORT_BROKEN_WHITE_WITH_BLACK_BORDER = 73
    WIDE_SOLID_WHITE_WITH_BLACK_BORDER = 74
    WIDE_BROKEN_WHITE_WITH_BLACK_BORDER = 75
    SOLID_RED_WITH_BLACK_BORDER = 80
    BROKEN_RED_WITH_BLACK_BORDER = 81
    WIDE_SOLID_RED_WITH_BLACK_BORDER = 82
    SOLID_ORANGE_WITH_BLACK_BORDER = 90
    SOLID_BLUE_WITH_BLACK_BORDER = 91
    SOLID_GREEN_WITH_BLACK_BORDER = 92


class LineLightingType(FallbackEnum):
    NONE = 0
    GREEN_BIDIRECTIONAL_LIGHTS = 101
    BLUE_OMNIDIRECTIONAL_LIGHTS = 102
    AMBER_UNIDIRECTIONAL_LIGHTS = 103
    AMBER_UNIDIRECTIONAL_PULSATING_LIGHTS = 104
    ALTERNATING_AMBER_GREEN_BIDIRECTIONAL_LIGHTS = 105
    RED_OMNIDIRECTIONAL_LIGHTS = 106
    GREEN_UNIDIRECTIONAL_LIGHTS = 107
    ALTERNATING_AMBER_GREEN_UNIDIRECTIONAL_LIGHTS = 108


class SurfaceType(FallbackEnum):
    ASPHALT = 1
    CONCRETE = 2
    TURF_OR_GRASS = 3
    DIRT = 4
    GRAVEL = 5
    DRY_LAKEBED = 12
    WATER_RUNWAY = 13
    SNOW_OR_ICE = 14
    TRANSPARENT = 15


class ShoulderSurfaceType(FallbackEnum):
    NONE = 0
    ASPHALT = 1
    CONCRETE = 2


class RunwayMarking(FallbackEnum):
    NONE = 0
    VISUAL = 1
    NON_PRECISION = 2
    PRECISION = 3
    UK_NON_PRECISION = 4
    UK_PRECISION = 5


class ApproachLighting(FallbackEnum):
    NONE = 0
    ALSF_I = 1
    ALSF_II = 2
    CALVERT = 3
    CALVERT_II = 4
    SSALR = 5
    SSALF = 6
    SALS = 7
    MALSR = 8
    MALSF = 9
    MALS = 10
    ODALS = 11
    RAIL = 12


class RunwayEndIdentifierLights(FallbackEnum):
    NONE = 0
    OMNIDIRECTIONAL_REIL = 1
    UNIDIRECTIONAL_REIL = 2


class SignSize(FallbackEnum):
    SMALL = 1
    MEDIUM = 2
    LARGE = 3
    LARGE_DISTANCE_REMAINING = 4
    SMALL_DISTANCE_REMAINING = 5


# ---------------------------------------------------------------------------
# Feature data classes
# ---------------------------------------------------------------------------

class AptMetadata(dict):
    def add_from_row(self, row: AptDat.AptDatLine):
        tokens = row.tokens
        key = tokens[1]
        value = tokens[2] if len(tokens) > 2 else None
        self[key] = value


class AptFeature(ABC):
    @staticmethod
    @abstractmethod
    def _schema() -> dict:
        pass

    @abstractmethod
    def _to_record(self) -> dict:
        pass


@dataclass
class Boundary(AptFeature):
    name: str
    coordinates: list[tuple[float, float]]

    @staticmethod
    def from_row_iterator(
        header_row: AptDat.AptDatLine, line_iterator: BIterator, bezier_resolution: int
    ) -> "Boundary":
        tokens = header_row.tokens
        coordinates_list, properties_list = get_paths(
            line_iterator, bezier_resolution=bezier_resolution, mode="polygon",
        )
        coordinates_list = [c for c in coordinates_list if len(c) > 2]
        return Boundary(name=" ".join(tokens[1:]), coordinates=coordinates_list)

    @staticmethod
    def _schema():
        return {
            "geometry": "Polygon",
            "properties": OrderedDict([("name", "str")]),
        }

    def _to_record(self):
        return {
            "geometry": {"type": "Polygon", "coordinates": self.coordinates},
            "properties": {"name": self.name},
        }


@dataclass
class Pavement(AptFeature):
    surface_type: SurfaceType
    smoothness: float
    texture_orientation: float
    name: str
    coordinates: list[tuple[float, float]]

    @staticmethod
    def from_row_iterator(
        header_row: AptDat.AptDatLine, line_iterator: BIterator, bezier_resolution: int
    ) -> "Pavement":
        tokens = header_row.tokens
        coordinates_list, properties_list = get_paths(
            line_iterator, bezier_resolution=bezier_resolution, mode="polygon",
        )
        coordinates_list = [c for c in coordinates_list if len(c) > 2]
        return Pavement(
            surface_type=SurfaceType(int(tokens[1])),
            smoothness=float(tokens[2]),
            texture_orientation=float(tokens[3]),
            name=" ".join(tokens[4:]),
            coordinates=coordinates_list,
        )

    @staticmethod
    def _schema():
        return {
            "geometry": "Polygon",
            "properties": OrderedDict([
                ("name", "str"),
                ("surface_type", "str"),
                ("smoothness", "float"),
                ("texture_orientation", "float"),
            ]),
        }

    def _to_record(self):
        return {
            "geometry": {"type": "Polygon", "coordinates": self.coordinates},
            "properties": {
                "name": self.name,
                "surface_type": self.surface_type.name,
                "smoothness": self.smoothness,
                "texture_orientation": self.texture_orientation,
            },
        }


@dataclass
class LinearFeature(AptFeature):
    name: str
    painted_line_type: int
    lighting_line_type: int
    coordinates: list[tuple[float, float]]

    @staticmethod
    def from_row_iterator(
        header_row: AptDat.AptDatLine,
        line_iterator: BIterator,
        bezier_resolution: int,
    ) -> list["LinearFeature"]:
        tokens = header_row.tokens
        coordinates_list, properties_list = get_paths(
            line_iterator, bezier_resolution=bezier_resolution, mode="line",
        )
        return [
            LinearFeature(
                name=" ".join(tokens[1:]),
                painted_line_type=LineType(properties.get("painted_line_type")),
                lighting_line_type=LineLightingType(properties.get("lighting_line_type")),
                coordinates=coordinates,
            )
            for coordinates, properties in zip(coordinates_list, properties_list)
            if len(coordinates) > 1
        ]

    @staticmethod
    def _schema():
        return {
            "geometry": "LineString",
            "properties": OrderedDict([
                ("name", "str"),
                ("painted_line_type", "str"),
                ("lighting_line_type", "str"),
            ]),
        }

    def _to_record(self):
        return {
            "geometry": {"type": "LineString", "coordinates": self.coordinates},
            "properties": {
                "name": self.name,
                "painted_line_type": self.painted_line_type.name,
                "lighting_line_type": self.lighting_line_type.name,
            },
        }


@dataclass
class RunwayEnd:
    name: str
    latitude: float
    longitude: float
    dthr_length: float
    overrun_length: float
    marking: RunwayMarking
    lighting: ApproachLighting
    tdz_lighting: bool
    reil: int

    @staticmethod
    def from_line_tokens(tokens: list[str]) -> "RunwayEnd":
        return RunwayEnd(
            name=tokens[0],
            latitude=float(tokens[1]),
            longitude=float(tokens[2]),
            dthr_length=float(tokens[3]),
            overrun_length=float(tokens[4]),
            marking=RunwayMarking(int(tokens[5])),
            lighting=ApproachLighting(int(tokens[6])),
            tdz_lighting=bool(int(tokens[7])),
            reil=RunwayEndIdentifierLights(int(tokens[8])),
        )


@dataclass
class Runway(AptFeature):
    width: float
    surface_type: SurfaceType
    shoulder_surface_type: ShoulderSurfaceType
    smoothness: float
    centerline_lights: int
    edge_lights: int
    auto_distance_remaining_signs: bool
    ends: tuple[RunwayEnd, RunwayEnd]

    @staticmethod
    def from_line(line: AptDat.AptDatLine) -> "Runway":
        tokens = line.tokens
        return Runway(
            width=float(tokens[1]),
            surface_type=SurfaceType(int(tokens[2])),
            shoulder_surface_type=ShoulderSurfaceType(int(tokens[3])),
            smoothness=float(tokens[4]),
            centerline_lights=int(tokens[5]),
            edge_lights=int(tokens[6]),
            auto_distance_remaining_signs=bool(int(tokens[7])),
            ends=(
                RunwayEnd.from_line_tokens(tokens[8:17]),
                RunwayEnd.from_line_tokens(tokens[17:26]),
            ),
        )

    @staticmethod
    def _schema():
        return {
            "geometry": "LineString",
            "properties": OrderedDict([
                ("width", "float"),
                ("surface_type", "str"),
                ("shoulder_surface_type", "str"),
                ("smoothness", "float"),
                ("centerline_lights", "int"),
                ("edge_lights", "int"),
                ("auto_distance_remaining_signs", "bool"),
                ("name_1", "str"),
                ("name_2", "str"),
                ("dthr_length_1", "float"),
                ("dthr_length_2", "float"),
                ("overrun_length_1", "float"),
                ("overrun_length_2", "float"),
                ("marking_1", "str"),
                ("marking_2", "str"),
                ("lighting_1", "str"),
                ("lighting_2", "str"),
                ("tdz_lighting_1", "bool"),
                ("tdz_lighting_2", "bool"),
                ("reil_1", "str"),
                ("reil_2", "str"),
            ]),
        }

    def _to_record(self):
        return {
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    (self.ends[0].longitude, self.ends[0].latitude),
                    (self.ends[1].longitude, self.ends[1].latitude),
                ],
            },
            "properties": {
                "width": self.width,
                "surface_type": self.surface_type.name,
                "shoulder_surface_type": self.shoulder_surface_type.name,
                "smoothness": self.smoothness,
                "centerline_lights": self.centerline_lights,
                "edge_lights": self.edge_lights,
                "auto_distance_remaining_signs": self.auto_distance_remaining_signs,
                "name_1": self.ends[0].name,
                "name_2": self.ends[1].name,
                "dthr_length_1": self.ends[0].dthr_length,
                "dthr_length_2": self.ends[1].dthr_length,
                "overrun_length_1": self.ends[0].overrun_length,
                "overrun_length_2": self.ends[1].overrun_length,
                "marking_1": self.ends[0].marking.name,
                "marking_2": self.ends[1].marking.name,
                "lighting_1": self.ends[0].lighting.name,
                "lighting_2": self.ends[1].lighting.name,
                "tdz_lighting_1": self.ends[0].tdz_lighting,
                "tdz_lighting_2": self.ends[1].tdz_lighting,
                "reil_1": self.ends[0].reil.name,
                "reil_2": self.ends[1].reil.name,
            },
        }


@dataclass
class StartupLocation(AptFeature):
    latitude: float
    longitude: float
    heading: float
    location_type: str
    airplane_types: str
    name: str

    @staticmethod
    def from_line(line: AptDat.AptDatLine) -> "StartupLocation":
        tokens = line.tokens
        return StartupLocation(
            latitude=float(tokens[1]),
            longitude=float(tokens[2]),
            heading=float(tokens[3]),
            location_type=tokens[4],
            airplane_types=tokens[5],
            name=" ".join(tokens[6:]),
        )

    @staticmethod
    def _schema():
        return {
            "geometry": "Point",
            "properties": OrderedDict([
                ("heading", "float"),
                ("location_type", "str"),
                ("airplane_types", "str"),
                ("name", "str"),
            ]),
        }

    def _to_record(self):
        return {
            "geometry": {"type": "Point", "coordinates": (self.longitude, self.latitude)},
            "properties": {
                "heading": self.heading,
                "location_type": self.location_type,
                "airplane_types": self.airplane_types,
                "name": self.name,
            },
        }


@dataclass
class Windsock(AptFeature):
    latitude: float
    longitude: float
    illuminated: bool
    name: str

    @staticmethod
    def from_line(line: AptDat.AptDatLine) -> "Windsock":
        tokens = line.tokens
        return Windsock(
            latitude=float(tokens[1]),
            longitude=float(tokens[2]),
            illuminated=bool(int(tokens[3])),
            name=" ".join(tokens[4:]),
        )

    @staticmethod
    def _schema():
        return {
            "geometry": "Point",
            "properties": OrderedDict([("illuminated", "bool"), ("name", "str")]),
        }

    def _to_record(self):
        return {
            "geometry": {"type": "Point", "coordinates": (self.longitude, self.latitude)},
            "properties": {"illuminated": self.illuminated, "name": self.name},
        }


@dataclass
class Sign(AptFeature):
    latitude: float
    longitude: float
    heading: float
    size: SignSize
    text: str

    @staticmethod
    def from_line(line: AptDat.AptDatLine) -> "Sign":
        tokens = line.tokens
        return Sign(
            latitude=float(tokens[1]),
            longitude=float(tokens[2]),
            heading=float(tokens[3]),
            size=SignSize(int(tokens[5])),
            text=tokens[6],
        )

    @staticmethod
    def _schema():
        return {
            "geometry": "Point",
            "properties": OrderedDict([
                ("heading", "float"),
                ("size", "str"),
                ("text", "str"),
                ("creator_xml", "str"),
            ]),
        }

    def _to_record(self, index=None):
        xml_name = f"sign_{index:04d}.xml" if index is not None else ""
        return {
            "geometry": {"type": "Point", "coordinates": (self.longitude, self.latitude)},
            "properties": {
                "heading": self.heading,
                "size": self.size.name,
                "text": self.text,
                "creator_xml": xml_name,
            },
        }


# ---------------------------------------------------------------------------
# ParsedAirport + export
# ---------------------------------------------------------------------------

_BASE_CRS = "EPSG:4326"

SUPPORTED_DRIVERS = {
    "ESRI Shapefile": {
        "multilayer": False,
        "extensions": ["shp", "dbf", "shz", "shp.zip"],
        "default_extension": "shp",
    },
    "FlatGeobuf": {
        "multilayer": False,
        "extensions": ["fgb"],
        "default_extension": "fgb",
    },
    "GeoJSON": {
        "multilayer": False,
        "extensions": ["json", "geojson"],
        "default_extension": "geojson",
    },
    "GeoJSONSeq": {
        "multilayer": False,
        "extensions": ["geojsonl", "geojsons"],
        "default_extension": "geojsonl",
    },
    "GPKG": {
        "multilayer": True,
        "extensions": ["gpkg"],
        "default_extension": "gpkg",
    },
    "GML": {
        "multilayer": False,
        "extensions": ["gml", "xml"],
        "default_extension": "gml",
    },
    "OGR_GMT": {
        "multilayer": False,
        "extensions": ["gmt"],
        "default_extension": "gmt",
    },
    "SQLite": {
        "multilayer": True,
        "extensions": ["sqlite", "db"],
        "default_extension": "sqlite",
    },
}


def _detect_driver(path: Path):
    extension = path.suffix.lower().removeprefix(".")
    if not extension:
        return None
    for driver, driver_info in SUPPORTED_DRIVERS.items():
        if extension in driver_info["extensions"]:
            return driver
    return None


VALID_FEATURES = [
    "boundary",
    "runways",
    "startup_locations",
    "windsocks",
    "signs",
    "pavements",
    "linear_features",
]


class ParsedAirport:
    id: str
    metadata: AptMetadata
    boundary: Optional[Boundary]
    runways: list[Runway]
    startup_locations: list[StartupLocation]
    signs: list[Sign]
    windsocks: list[Windsock]
    linear_features: list[LinearFeature]
    pavements: list[Pavement]

    def __init__(
        self,
        airport: AptDat.Airport,
        bezier_resolution: int = _DEFAULT_BEZIER_RESOLUTION,
    ) -> None:
        self._airport = airport
        self.id = None
        self.metadata = AptMetadata()
        self.boundary = None
        self.runways = []
        self.startup_locations = []
        self.signs = []
        self.windsocks = []
        self.linear_features = []
        self.pavements = []
        self._parse(bezier_resolution=bezier_resolution)

    def _parse(self, bezier_resolution: int) -> None:
        logger.info("Parsing airport.")
        row_iterator = BIterator(self._airport.text)

        for row in row_iterator:
            row_code = row.row_code

            if row_code == AptDat.RowCode.AIRPORT_HEADER:
                self.id = row.tokens[4]

            if row_code == AptDat.RowCode.METADATA:
                self.metadata.add_from_row(row)

            elif row_code == AptDat.RowCode.BOUNDARY:
                boundary = Boundary.from_row_iterator(row, row_iterator, bezier_resolution)
                if boundary is not None:
                    self.boundary = boundary

            elif row_code == AptDat.RowCode.LAND_RUNWAY:
                runway = Runway.from_line(row)
                if runway is not None:
                    self.runways.append(runway)

            elif row_code == AptDat.RowCode.START_LOCATION_NEW:
                startup_location = StartupLocation.from_line(row)
                if startup_location is not None:
                    self.startup_locations.append(startup_location)

            elif row_code == AptDat.RowCode.WINDSOCK:
                windsock = Windsock.from_line(row)
                if windsock is not None:
                    self.windsocks.append(windsock)

            elif row_code == AptDat.RowCode.TAXI_SIGN:
                sign = Sign.from_line(row)
                if sign is not None:
                    self.signs.append(sign)

            elif row_code == AptDat.RowCode.TAXIWAY:
                pavement = Pavement.from_row_iterator(row, row_iterator, bezier_resolution)
                if pavement is not None:
                    self.pavements.append(pavement)

            elif row_code == AptDat.RowCode.FREE_CHAIN:
                for line in LinearFeature.from_row_iterator(row, row_iterator, bezier_resolution):
                    if line is not None:
                        self.linear_features.append(line)

    def export(
        self,
        output_path: Union[str, Path],
        driver: Optional[str] = None,
        crs: str = "EPSG:4326",
        features: list[str] = VALID_FEATURES,
    ) -> None:
        if driver is not None and driver not in SUPPORTED_DRIVERS:
            raise ValueError(
                f"Invalid driver '{driver}'. Supported drivers: {list(SUPPORTED_DRIVERS.keys())}"
            )

        if isinstance(output_path, str) and len(output_path) > 0 and output_path[-1] == "/":
            raise ValueError("output_path cannot be a directory.")

        if not isinstance(output_path, Path):
            output_path = Path(output_path)

        suffix = output_path.suffix

        if not suffix and not driver:
            raise ValueError(
                "Unknown output driver. "
                "Output path must have a valid file extension or an explicit driver must be provided."
            )

        if driver is None:
            driver = _detect_driver(output_path)
            if driver is None:
                raise ValueError(
                    f"Format {output_path.suffix} not recognized. "
                    "Provide a valid file extension or specify an explicit driver."
                )

        base_folder = output_path.parent
        base_name = output_path.stem

        if not suffix:
            suffix = "." + SUPPORTED_DRIVERS[driver]["default_extension"]

        base_folder.mkdir(parents=True, exist_ok=True)

        for part_name in features:
            if part_name not in VALID_FEATURES:
                raise ValueError(
                    f"{part_name} is not a valid include. "
                    f"Valid options are: {VALID_FEATURES}"
                )

            part = getattr(self, part_name)

            if not part:
                logger.warning(f"No {part_name} found.")
                continue

            part_type = get_type_hints(ParsedAirport)[part_name]
            part_type_origin = get_origin(part_type)
            part_type_args = get_args(part_type)

            part_is_list = get_origin(part_type) == list

            if part_type_origin == list:
                part_is_list = True
                schema = part_type_args[0]._schema()
            elif part_type_origin == Union:
                assert len(part_type_args) == 2 and part_type_args[1] == type(None)
                part_is_list = False
                schema = part_type_args[0]._schema()
            else:
                part_is_list = False
                schema = part_type._schema()

            multilayer = SUPPORTED_DRIVERS[driver]["multilayer"]

            if multilayer:
                path = base_folder / f"{base_name}{suffix}"
                layer = part_name
            else:
                path = base_folder / f"{base_name}.{part_name}{suffix}"
                layer = None

            logger.info(f"Writing '{part_name}' to file: {path.resolve()}")

            with fiona.open(
                path, mode="w", crs=crs, driver=driver, schema=schema, layer=layer,
            ) as output:
                if part_is_list:
                    if isinstance(part[0], Sign):
                        records = [record._to_record(index=i) for i, record in enumerate(part)]
                    else:
                        records = [record._to_record() for record in part]
                else:
                    records = [part._to_record()]

                if _BASE_CRS != crs:
                    for record in records:
                        record["geometry"] = transform_geom(_BASE_CRS, crs, record["geometry"])

                output.writerecords(records)
