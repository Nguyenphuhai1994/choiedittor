"""Build editable vertical gradients in a compatible CapCut staging draft (stdlib only)."""
from copy import deepcopy
import json
from math import sqrt, isfinite
from pathlib import Path
from uuid import uuid4

TEMPLATE = json.loads((Path(__file__).resolve().parents[1] / "assets/gradient-pair.json").read_text())
# Bottom, top. Final rich text RGB, not the fallback text_color.
COLORS = {"gold": ("FFBD22", "FFFFD7"), "caption": ("FFCC48", "FFFFA3"),
          "red": ("DD1029", "FFA79B"), "blue": ("56B1FC", "D1F9FF"),
          "white": ("EBF2FF", "FFFFFF")}
MIRROR = Path.home() / "Movies/CapCut/User Data/Cache/effect/1068046539/95ac211c99063c41b86b9b63742f4a6d"


def uid():
    return str(uuid4()).upper()


def profile(role, size):
    """For inputs in pre-adjustment MAORI CapCut units at 1080x1920."""
    if not isfinite(size) or size <= 0:
        raise ValueError("Expected positive native CapCut size")
    r = size / 25.66645
    # size multiplier, x shift, y shift (down), feather, upward mask offset
    p = {
        "hook": (.913, 0, 7.6*r, .290*sqrt(r), 32*r),
        "impact": (.913, 0, 7.6*r, .306*sqrt(r), 34*r),
        "neusa": (.907, 0, 4*r, .310*sqrt(r), 20*r),
        "price": (.901, 0, 3*r, .288*sqrt(r), 24*r),
        "caption": (.905, -4, 5, .36, 10),
        "old_price": (.905, 0, 4*r, .30*sqrt(r), 22*r),
    }[role]
    return dict(scale=p[0], dx=p[1], dy=p[2], feather=p[3], offset=p[4])


def _paint(material, color, scale, selected, shadow_alpha, upper):
    t = deepcopy(material)
    t["id"] = uid()
    if t.get("font_path") and not Path(t["font_path"]).is_file():
        raise FileNotFoundError(t["font_path"])
    if upper:
        t.update(has_shadow=False, border_width=0., background_alpha=0., background_style=0)
    rich = json.loads(t["content"])
    styles = rich["styles"]
    n = len(rich["text"].encode("utf-16-le")) // 2
    if not styles or not n:
        raise ValueError("Empty rich text")
    targets = set(range(len(styles))) if selected is None else set(selected)
    if not targets or not targets.issubset(range(len(styles))):
        raise ValueError("Select the rich-text style indices to highlight")
    for idx, st in enumerate(styles):
        a, b = st["range"]
        if not 0 <= a < b <= n:
            raise ValueError("Invalid UTF-16 style range")
        font = st.get("font", {}).get("path")
        if font and not Path(font).is_file():
            raise FileNotFoundError(font)
        st["size"] *= scale
        if idx in targets:
            st["fill"]["content"] = {"render_type": "solid",
                                     "solid": {"color": [v / 255 for v in color]}}
        if upper:
            st.pop("shadows", None)
            st.pop("strokes", None)
        elif shadow_alpha is not None:
            for shadow in st.get("shadows", []):
                shadow["alpha"] = shadow_alpha
    t.update(content=json.dumps(rich, ensure_ascii=False, separators=(",", ":")),
             font_size=t["font_size"]*scale, text_color="#"+color.hex().upper())
    return t


def add_gradient(draft, runs, *, start_us, x, y, palette, settings, name="Gradient",
                 motion=(), mirror=MIRROR, tracks=None, shadow_alpha=None):
    """Append to staging only. runs is [(duration_us, native_text_material, style_indices_or_None)].
    x,y are pixel centers. motion is local native common_keyframes. Return reusable track pair.
    """
    cv = draft["canvas_config"]
    if (cv["width"], cv["height"]) != (1080, 1920) or not draft.get("render_index_track_mode_on"):
        raise ValueError("Use the calibrated 1080x1920 track-index adapter or adapt the template first")
    motion = list(motion)
    runs = [(d, t, None if ids is None else tuple(ids)) for d,t,ids in runs]
    if not runs or any(not isinstance(d, int) or d <= 0 for d, _, _ in runs):
        raise ValueError("Use contiguous positive microsecond durations")
    total = sum(d for d, _, _ in runs)
    if not isinstance(start_us, int) or start_us < 0 or start_us + total > draft["duration"] + 1:
        raise ValueError("Check target range against the draft duration")
    colors = COLORS[palette] if isinstance(palette, str) else palette
    colors = [bytes.fromhex(c.lstrip("#")) for c in colors]
    if len(colors) != 2 or any(len(c) != 3 for c in colors) or colors[0] == colors[1]:
        raise ValueError("Use two distinct RGB colors or keep a single ordinary text layer")
    mirror = Path(mirror).resolve()
    if (not (mirror/"config.json").is_file() or not (mirror/"amazingfeature").is_dir()
            or json.loads((mirror/"config.json").read_text()).get("name") != "mirror"):
        raise ValueError("Resolve the installed CapCut mirror mask directory before building")
    scale, dx, dy, feather, offset = (settings[k] for k in ("scale","dx","dy","feather","offset"))
    if not all(map(isfinite, (x,y,scale,dx,dy,feather,offset))) or scale <= 0 or feather <= 0:
        raise ValueError("Invalid gradient geometry")
    if tracks is None:
        index = len(draft["tracks"])
        pair = [dict(deepcopy(TEMPLATE["track"]), id=uid(), name=name+" • "+label)
                for label in ("nền chữ", "màu trên")]
    else:
        pair = tracks
        index = next(i for i,t in enumerate(draft["tracks"]) if t is pair[0])
        if len(pair) != 2 or draft["tracks"][index+1] is not pair[1]:
            raise ValueError("Expected adjacent tracks returned by add_gradient")
        for t in pair:
            for seg in t["segments"]:
                span = seg["target_timerange"]
                if start_us < span["start"] + span["duration"] - 1:
                    raise ValueError("Append in order on a free pair of tracks")
    outputs = []
    for side, color in enumerate(colors):
        parts = deepcopy(TEMPLATE["parts"])
        if side:
            mask = parts["common_mask"]
            mask["path"] = str(mirror)
            mask["config"].update(centerY=.5+offset/960, feather=feather)
        else:
            del parts["common_mask"]
        for m in parts.values():
            m["id"] = uid()
        combo = parts["drafts"]
        combo["combination_id"] = uid()
        leaf = combo["draft"]
        label = name + (" • màu trên" if side else " • nền chữ")
        leaf.update(id=uid(), name=label, duration=total, fps=draft["fps"], canvas_config=deepcopy(cv))
        for field in ("platform", "last_modified_platform"):
            if field in draft:
                leaf[field] = deepcopy(draft[field])
        for tr in leaf["tracks"]:
            tr["id"] = uid()
        parts["videos"].update(duration=total, material_name=label)
        at = 0
        for duration, material, selected in runs:
            text = _paint(material, color, scale, selected, shadow_alpha, side)
            anim = dict(id=uid(), type="sticker_animation", animations=[])
            leaf["materials"]["texts"].append(text)
            leaf["materials"]["material_animations"].append(anim)
            inner = deepcopy(TEMPLATE["inner"])
            inner.update(id=uid(), material_id=text["id"], extra_material_refs=[anim["id"]],
                         target_timerange=dict(start=at, duration=duration))
            leaf["tracks"][1]["segments"].append(inner)
            at += duration
        seg = deepcopy(TEMPLATE["segment"])
        seg.update(id=uid(), material_id=parts["videos"]["id"], render_index=index+side,
                   track_render_index=index+side, target_timerange=dict(start=start_us, duration=total),
                   source_timerange=dict(start=0, duration=total), common_keyframes=deepcopy(motion),
                   extra_material_refs=[val["id"] for key,val in parts.items() if key != "videos"])
        seg["clip"]["transform"].update(x=(x+dx-540)/540, y=(960-y-dy)/960)
        for prop in seg["common_keyframes"]:
            prop["id"] = uid()
            for key in prop["keyframe_list"]:
                key["id"] = uid()
                if prop["property_type"] == "KFTypePositionY":
                    key["values"][0] -= dy/960
                if prop["property_type"] == "KFTypePositionX":
                    key["values"][0] += dx/540
        outputs.append((parts,seg))
    if tracks is None:
        draft["tracks"].extend(pair)
    for track, (parts, seg) in zip(pair,outputs):
        for kind, val in parts.items():
            draft["materials"].setdefault(kind, []).append(val)
        track["segments"].append(seg)
    return pair
