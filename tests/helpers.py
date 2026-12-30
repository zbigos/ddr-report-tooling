"""Made-up inputs with answers that can be worked out by hand."""
import json
import shutil
from pathlib import Path

import numpy as np

SETTINGS = dict(vddq=1.35, rate_mts=800, vih_ac_mv=135, vih_dc_mv=90, crosstalk_mv=60, crosstalk_peak_mv=150, sampling_data_ps=200, sampling_address_ps=400)
NETS = ("DQ0", "DQ1", "DQ2")
SWING = 0.6                          # of the source, at the receiver
DELAY = 200e-12


def pulse(t):
    """A Gaussian with content up to about 15 GHz."""
    return np.exp(-(((t - 400e-12) / 45e-12) ** 2))


def write_run(folder, driver, nets=NETS, couple=None, group="byte0", scenario="write", drive="U1", pair=None, **extra):
    """One run folder. A driven net arrives with SWING after DELAY; another net gets `couple[net]` of the source."""
    couple, driven = couple or {}, {net: 1 for net in (pair or [driver])[:1]} | {net: -1 for net in (pair or [])[1:]}
    where = Path(folder) / group / scenario / driver
    where.mkdir(parents=True)
    t = np.arange(0, 2.5e-9, 3e-12)
    ports = []
    for net in nets:
        for ref in ("U1", "U2"):
            number, excite = len(ports), driven.get(net, 0) if ref == drive else 0
            ports.append(dict(number=number, name=f"{net}.{ref}.{net[-1]}", net=f"/ddr/{net}", ref=ref, pad=net[-1], layer="F.Cu",
                              x=0.0, y=0.0, ohm=40, pf=0.0 if ref == drive else 1.5, excite=excite))
            if excite:                                                   # half of the source over the driver's resistance
                u, i = excite * pulse(t) / 2, excite * pulse(t) / 2 / 40
            else:
                gain = SWING * driven[net] if net in driven else couple.get(net, 0.0)
                u, i = gain * pulse(t - DELAY), 0 * t
            for kind, values in (("ut", u), ("it", i)):
                np.savetxt(where / f"port_{kind}_{number}", np.column_stack([t, values]), header="time value", comments="% ")
    info = dict(group=group, scenario=scenario, driver=driver, time_ns=2.5, ports=ports, format=1, board="b.kicad_pcb",
                board_sha256="abc", fmax_ghz=20.0, not_simulated=[]) | extra
    (where / "run.json").write_text(json.dumps({key: value for key, value in info.items() if value is not None}))
    return where


def bus(folder, couple=0.02, nets=NETS, **extra):
    """Every net driven once; each gets the same part of every other."""
    for net in nets:
        write_run(folder, net, nets, {other: couple for other in nets}, **extra)
    return Path(folder)


def zipped(folder, archive):
    """What kicad-openems puts into its archive."""
    archive.mkdir()
    for file in Path(folder).rglob("run.json"):
        run = file.parent
        name = "__".join(run.parts[-3:])
        shutil.copytree(run, archive.parent / "tmp" / name)
        shutil.make_archive(str(archive / name), "zip", archive.parent / "tmp", name)
    return archive


def signal(net, y, **changes):
    return dict(port=f"ddr3_{net.lower()}", net=f"/ddr/{net}", ball="A1", chip="U2", group="byte 0", package_ps=100.0, board_ps=60.0,
                skew_ps=0.5, limit_ps=5.0, length_mm={"F.Cu": 10.0}, vias=0) | changes


def write_check(folder, **changes):
    """Three straight tracks of 10 mm, 0.1 mm wide, 0.3 mm from centre to centre."""
    tracks = [dict(net=f"/ddr/{net}", layer="F.Cu", width=0.1, points=[[0, 0.3 * n], [10, 0.3 * n]]) for n, net in enumerate(NETS)]
    pads = [dict(net=f"/ddr/{net}", ref=ref, number=net[-1], at=[x, 0.3 * n], layers=["F.Cu"])
            for n, net in enumerate(NETS) for ref, x in (("U1", 0), ("U2", 10))]
    data = dict(format=1, board="b.kicad_pcb", board_sha256="abc", interface="ddr3", type="ddr3", ok=True, errors=0, warnings=1,
                fpga="U1", chips=["U2"], findings=[dict(level="warning", rule="VIA_STUB", message="a stub", ports=[], balls=[], at=[[5, 0]])],
                limits=dict(dq_dqs=5.0, pair=2.0, addr_ck=25.0, ck_dqs=[0, 1600], ck_dqs_advised=[150, 1600]),
                signals=[signal(net, n) for n, net in enumerate(NETS)],
                speed=dict(ps_per_mm={"F.Cu": 6.0, "B.Cu": 6.0}, via_ps_per_mm=6.8, depth_mm={"F.Cu": 0.0, "B.Cu": 1.0}),
                copper=dict(tracks=tracks, vias=[], pads=pads)) | changes
    where = Path(folder) / "ddr3"
    where.mkdir(parents=True)
    (where / "check.json").write_text(json.dumps(data))
    return Path(folder)


def write_settings(path, **changes):
    path.write_text(json.dumps(SETTINGS | changes))                      # JSON is YAML
    return path
