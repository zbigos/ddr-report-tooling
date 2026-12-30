"""The report's own file: speed, supply and limits. docs/settings.md explains every key."""
import dataclasses
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Settings:
    vddq: float                      # V
    rate_mts: float                  # data rate; address and command change at half of it
    vih_ac_mv: float                 # the receiver needs this much above VREF, and as much below, when it samples
    vih_dc_mv: float                 # drawn in the eye, not judged
    crosstalk_mv: float              # all neighbours together, while the receiver samples
    crosstalk_peak_mv: float         # the same at any time, from peak to peak. More is a warning
    sampling_data_ps: float          # how long before and after the strobe data has to be still
    sampling_address_ps: float       # and address and command, around the clock
    title: str = ""
    edge_ps: float = 100             # 10 to 90 %, of every driver
    bits: int = 3000                 # random bits in an eye
    quiet_mv: dict[str, float] = field(default_factory=dict)     # {net that nobody drives: most that others may move it, either way}

    def ui_ps(self, shared: bool) -> float:
        """How long a bit lasts. `shared` is address and command, which are sampled once in a clock."""
        return 1e6 / self.rate_mts * (2 if shared else 1)


def load(path: Path) -> Settings:
    data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected keys and values")
    fields = {f.name: f for f in dataclasses.fields(Settings)}
    if unknown := sorted(set(data) - set(fields)):
        raise ValueError(f"{path}: unknown key {', '.join(unknown)}; there are {', '.join(fields)}")
    if lacking := [name for name, f in fields.items() if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING and name not in data]:
        raise ValueError(f"{path}: needs {', '.join(lacking)}")
    numbers = {name: value for name, value in data.items() if name not in ("title", "quiet_mv")}
    quiet = data.get("quiet_mv", {})
    if not isinstance(quiet, dict):
        raise ValueError(f"{path}: quiet_mv has to be nets with a number for each")
    for name, value in [*numbers.items(), *quiet.items()]:
        if not (isinstance(value, (int, float)) and value > 0):
            raise ValueError(f"{path}: {name} has to be a number above 0")
    return Settings(**data)
