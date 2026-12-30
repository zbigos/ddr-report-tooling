"""Read what ddrcheck found: check.json from kicad-inspection-tools."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FORMAT = 1


@dataclass
class Layout:
    data: dict[str, Any]

    @property
    def name(self) -> str:
        return str(self.data["interface"])

    @property
    def signals(self) -> list[dict[str, Any]]:
        return list(self.data["signals"])

    @property
    def tracks(self) -> list[dict[str, Any]]:
        return list(self.data["copper"]["tracks"])

    def port(self, net: str) -> str | None:
        """What ballout calls a net, without the name of the interface: dq[3]."""
        port = next((s["port"] for s in self.signals if s["net"] == net), None)
        return port.removeprefix(f"{self.name}_") if port else None

    def group(self, net: str) -> str | None:
        """`byte 0` or `address`, or None if the net is not part of the interface."""
        return next((s["group"] for s in self.signals if s["net"] == net), None)


def load(path: Path) -> list[Layout]:
    """One file, or all interfaces under the folder that `ddrcheck check -o` wrote."""
    files = sorted(path.rglob("check.json")) if path.is_dir() else [path]
    if not files:
        raise ValueError(f"{path}: no check.json. Run ddrcheck check with -o")
    out = []
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT:
            raise ValueError(f"{file}: format {data.get('format')}, but this version reads {FORMAT}")
        out.append(Layout(data))
    return out
