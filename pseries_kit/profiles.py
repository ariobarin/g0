"""Named machine profiles. Data only: the engines take a profile as an argument and know no machine by name."""

from __future__ import annotations

from ._fdm import FdmProfile

FDM = {
    "generic_256": FdmProfile(),
    "P1S": FdmProfile(name="P1S", build_volume=(256.0, 256.0, 256.0), keepout=(18.0, 28.0)),
}
