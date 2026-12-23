"""Read simulations: the run folders or archive zips of kicad-openEMS-tools."""
import io
import json
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
FORMATS = (1, None)                  # runs from before the format was written down have the same files


@dataclass
class Run:
    """One driver, switched on its own."""
    info: dict[str, Any]
    time: Array                      # s
    voltage: dict[str, Array]        # {port name: V}
    source: Array                    # behind the resistance of the driver

    @property
    def key(self) -> tuple[str, str, str]:
        return self.info["group"], self.info["scenario"], self.info["driver"]

    @property
    def boards(self) -> frozenset[str]:
        """Checksums of all board files that this run holds for: the simulated one, and later ones with the same model."""
        simulated = self.info.get("board_sha256")
        return frozenset([simulated, *self.info.get("also_boards", [])] if simulated else [])

    @property
    def nets(self) -> list[str]:
        """The driven net, or both halves of a pair, P first."""
        driven = [port for port in self.info["ports"] if port["excite"]]
        return [port["net"] for port in sorted(driven, key=lambda port: -port["excite"])]

    @property
    def drive(self) -> str:
        """The part that drives."""
        return next(str(port["ref"]) for port in self.info["ports"] if port["excite"])


def load(path: Path) -> list[Run]:
    """Every finished run under a folder: a work folder, its runs, or an archive of zips."""
    if not path.is_dir():
        raise ValueError(f"{path} is not a folder with runs")
    found: dict[tuple[str, str, str], Run] = {}
    for file in sorted(path.rglob("run.json")):
        if "outdated" in file.relative_to(path).parts:       # where kicad-openems puts runs of an older model
            continue
        if (file.parent / "port_ut_0").exists():             # archived runs keep only run.json
            run = _read(str(file.parent), lambda name, folder=file.parent: (folder / name).read_text())   # type: ignore[misc]
            found[run.key] = run
    for file in sorted(path.rglob("*__*__*.zip")):
        with zipfile.ZipFile(file) as archive:
            folder = next((name.rpartition("/")[0] for name in archive.namelist() if name.endswith("run.json")), None)
            if folder is not None:
                run = _read(str(file), lambda name, z=archive, f=folder: z.read(f"{f}/{name}").decode())   # type: ignore[misc]
                found.setdefault(run.key, run)
    if not found:
        raise ValueError(f"{path}: no finished runs")
    return list(found.values())


def _read(where: str, read: Callable[[str], str]) -> Run:
    info = json.loads(read("run.json"))
    if info.get("format") not in FORMATS:
        raise ValueError(f"{where}: run.json has format {info.get('format')}, which this version does not know")
    voltage, source, time = {}, None, None
    for port in info["ports"]:
        rows = _probe(read(f"port_ut_{port['number']}"))
        time = rows[:, 0]
        voltage[port["name"]] = rows[:, 1]
        if port["excite"] == 1 and source is None:
            current = _probe(read(f"port_it_{port['number']}"))
            source = rows[:, 1] + port["ohm"] * np.interp(time, current[:, 0], current[:, 1])
    if source is None or time is None:
        raise ValueError(f"{where}: no port is driven")
    return Run(info, time, voltage, source)


def _probe(text: str) -> Array:
    return np.loadtxt(io.StringIO(text), comments="%", ndmin=2)
