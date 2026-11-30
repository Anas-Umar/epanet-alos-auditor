import struct
from typing import Dict, List, Any


def _read_delphi_stream(data: bytes) -> List[tuple]:
    pos = 0
    tokens = []
    n = len(data)
    while pos < n:
        tag = data[pos]
        pos += 1
        if tag == 0:
            tokens.append(("Null", None))
        elif tag == 1:
            tokens.append(("List", None))
        elif tag == 2:
            tokens.append(("Int8", struct.unpack_from("<b", data, pos)[0]))
            pos += 1
        elif tag == 3:
            tokens.append(("Int16", struct.unpack_from("<h", data, pos)[0]))
            pos += 2
        elif tag == 4:
            tokens.append(("Int32", struct.unpack_from("<i", data, pos)[0]))
            pos += 4
        elif tag == 5:
            raw = data[pos : pos + 10]
            pos += 10
            mant = int.from_bytes(raw[:8], "little")
            exp_sign = int.from_bytes(raw[8:10], "little")
            sign = -1.0 if (exp_sign & 0x8000) else 1.0
            exp = exp_sign & 0x7FFF
            fval = 0.0 if (exp == 0 and mant == 0) else sign * (mant / (1 << 63)) * (2.0 ** (exp - 16383))
            tokens.append(("Ext", fval))
        elif tag == 6:
            ln = data[pos]
            pos += 1
            tokens.append(("Str", data[pos : pos + ln].decode("latin1", errors="replace")))
            pos += ln
        elif tag == 8:
            tokens.append(("False", False))
        elif tag == 9:
            tokens.append(("True", True))
        elif tag == 12:
            ln = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            tokens.append(("LStr", data[pos : pos + ln].decode("latin1", errors="replace")))
            pos += ln
        elif tag == 15:
            tokens.append(("Single", struct.unpack_from("<f", data, pos)[0]))
            pos += 4
        elif tag == 18:
            ln = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            s = data[pos : pos + ln * 2].decode("utf-16-le", errors="replace") if ln > 0 else ""
            pos += ln * 2
            tokens.append(("WStr", s))
        elif tag == 19:
            tokens.append(("Int64", struct.unpack_from("<q", data, pos)[0]))
            pos += 8
        elif tag == 20:
            ln = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            tokens.append(("UTF8", data[pos : pos + ln].decode("utf-8", errors="replace")))
            pos += ln
        else:
            raise ValueError(f"Unsupported Delphi stream tag {tag} at byte {pos - 1}")
    return tokens


def parse_epanet_net(data: bytes) -> Dict[str, Any]:
    toks = _read_delphi_stream(data)
    if not toks or toks[0][1] != "<EPANET2>":
        raise ValueError("Invalid EPANET .net file: missing <EPANET2> header")

    expected_juncs = toks[2][1]
    idx = 73
    if toks[idx][1] != expected_juncs:
        for k in range(60, min(95, len(toks) - 3)):
            if toks[k][1] == expected_juncs and isinstance(toks[k + 1][1], str) and toks[k + 2][0] == "Ext":
                idx = k
                break

    nodes = []
    n_juncs = toks[idx][1]
    idx += 1
    for _ in range(n_juncs):
        nid = str(toks[idx][1])
        x = float(toks[idx + 1][1])
        y = float(toks[idx + 2][1])
        idx += 3
        nprops = toks[idx][1]
        idx += 1
        props = [toks[idx + k][1] for k in range(nprops)]
        idx += nprops
        if idx < len(toks) and toks[idx][0] == "List":
            idx += 1
            while idx < len(toks) and toks[idx][0] != "Null":
                idx += 1
            idx += 1
        elev = float(props[2]) if props[2] else 0.0
        nodes.append({"id": nid, "type": "Junction", "x": x, "y": y, "elev": elev})

    n_res = toks[idx][1]
    idx += 1
    for _ in range(n_res):
        nid = str(toks[idx][1])
        x = float(toks[idx + 1][1])
        y = float(toks[idx + 2][1])
        idx += 3
        nprops = toks[idx][1]
        idx += 1
        props = [toks[idx + k][1] for k in range(nprops)]
        idx += nprops
        elev = float(props[2]) if props[2] else 0.0
        nodes.append({"id": nid, "type": "Reservoir", "x": x, "y": y, "elev": elev})

    n_tanks = toks[idx][1]
    idx += 1
    for _ in range(n_tanks):
        nid = str(toks[idx][1])
        x = float(toks[idx + 1][1])
        y = float(toks[idx + 2][1])
        idx += 3
        nprops = toks[idx][1]
        idx += 1
        props = [toks[idx + k][1] for k in range(nprops)]
        idx += nprops
        elev = float(props[2]) if props[2] else 0.0
        nodes.append({"id": nid, "type": "Tank", "x": x, "y": y, "elev": elev})

    n_pipes = toks[idx][1]
    idx += 1
    pipes = []
    for _ in range(n_pipes):
        pid = str(toks[idx][1])
        n1 = str(toks[idx + 1][1])
        n2 = str(toks[idx + 2][1])
        idx += 3
        nverts = toks[idx][1]
        idx += 1 + 2 * nverts
        nprops = toks[idx][1]
        idx += 1
        props = [toks[idx + k][1] for k in range(nprops)]
        idx += nprops
        length = float(props[2]) if props[2] else 0.0
        diam = float(props[3]) if props[3] else 0.0
        pipes.append({"id": pid, "n1": n1, "n2": n2, "length": length, "diam": diam})

    return {"nodes": nodes, "pipes": pipes}


def parse_epanet_inp(text: str) -> Dict[str, Any]:
    section = ""
    node_map: Dict[str, Dict[str, Any]] = {}
    pipes: List[Dict[str, Any]] = []
    for raw in text.splitlines():
        clean = raw.split(";")[0].strip()
        if not clean:
            continue
        if clean.startswith("[") and clean.endswith("]"):
            section = clean[1:-1].strip().upper()
            continue
        parts = clean.split()
        if section == "JUNCTIONS" and len(parts) >= 2:
            node_map[parts[0]] = {"id": parts[0], "type": "Junction", "elev": float(parts[1]), "x": None, "y": None}
        elif section == "RESERVOIRS" and len(parts) >= 2:
            node_map[parts[0]] = {"id": parts[0], "type": "Reservoir", "elev": float(parts[1]), "x": None, "y": None}
        elif section == "TANKS" and len(parts) >= 2:
            node_map[parts[0]] = {"id": parts[0], "type": "Tank", "elev": float(parts[1]), "x": None, "y": None}
        elif section == "PIPES" and len(parts) >= 5:
            pipes.append({"id": parts[0], "n1": parts[1], "n2": parts[2], "length": float(parts[3]), "diam": float(parts[4])})
        elif section == "COORDINATES" and len(parts) >= 3:
            if parts[0] in node_map:
                node_map[parts[0]]["x"] = float(parts[1])
                node_map[parts[0]]["y"] = float(parts[2])

    nodes = [n for n in node_map.values() if n["x"] is not None and n["y"] is not None]
    return {"nodes": nodes, "pipes": pipes}
