from pathlib import Path
from zipfile import ZipFile, BadZipFile
from io import BytesIO
from PIL import Image
import math

ARCHIVE = Path("ForestFairy.zip")
REPORT = Path("forestfairy-inspection-report.md")

EXPECTED = {
    "idle": 6, "idle_variation": 8, "walk": 8, "run": 8,
    "jump": 6, "fall": 4, "land": 5, "climb": 6,
    "climb_idle": 4, "ceiling_crawl": 6, "happy": 6,
    "sad": 6, "angry": 6, "surprise": 5, "curious": 6,
    "shy": 6, "sleep": 6, "wake_up": 6, "wave": 6,
    "dance": 10, "laugh": 6, "confused": 6, "sit": 6,
    "swing": 8, "play": 8, "eat": 6, "drink": 6,
    "push": 6, "interact": 6, "special_ability": 12,
}
FRAME = 200
errors, warnings, rows = [], [], []
if sum(EXPECTED.values()) != 197:
    errors.append(f"Validator manifest is incomplete: its listed frame counts total {sum(EXPECTED.values())}, but the established Pocket Familiar package requirement is 197. This run cannot certify the pack.")

def report():
    total = sum(EXPECTED.values())
    lines = [
        "# ForestFairy Sprite Pack Inspection",
        "",
        f"- Archive: `ForestFairy.zip` ({ARCHIVE.stat().st_size:,} bytes)",
        f"- Required animations: {len(EXPECTED)}",
        f"- Required total frames: {total}",
        "- Required format: one-row PNG strips, 200×200 px per frame, RGBA, transparent background",
        "",
        "| Animation | Expected frames | Actual frames | Sheet size | Result |",
        "|---|---:|---:|---:|---|",
    ]
    lines.extend(rows)
    lines += ["", "## Findings", ""]
    lines += [f"- **ERROR:** {x}" for x in errors]
    lines += [f"- **WARNING:** {x}" for x in warnings]
    if not errors and not warnings:
        lines.append("- All structural and image-format checks passed.")
    lines += ["", "## Scale consistency", "",
              "Per-frame visible-character bounding boxes are measured from alpha pixels. " +
              "This detects major scale/canvas inconsistencies; it cannot judge animation quality or pose correctness.",
              ""]
    if scale_stats:
        lines.append(f"- Visible character height across all frames: {min(scale_stats)}–{max(scale_stats)} px.")
        lines.append(f"- Visible character width across all frames: {min(width_stats)}–{max(width_stats)} px.")
        lines.append(f"- Relative height spread: {((max(scale_stats)-min(scale_stats))/max(1, sum(scale_stats)/len(scale_stats))*100):.1f}%.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

scale_stats, width_stats = [], []
if not ARCHIVE.exists():
    errors.append("Archive download failed.")
else:
    try:
        with ZipFile(ARCHIVE) as z:
            bad = z.testzip()
            if bad:
                errors.append(f"ZIP CRC failure in {bad}.")
            files = [n for n in z.namelist() if not n.endswith("/")]
            pngs = {}
            unexpected = []
            for name in files:
                base = Path(name).name
                if base.lower().endswith(".png"):
                    stem = Path(base).stem
                    if stem in EXPECTED and "/" not in name:
                        pngs[stem] = name
                    else:
                        unexpected.append(name)
                else:
                    unexpected.append(name)
            missing = sorted(set(EXPECTED) - set(pngs))
            if missing:
                errors.append("Missing required flat PNGs: " + ", ".join(missing))
            if unexpected:
                warnings.append("Unexpected/non-flat archive entries: " + ", ".join(unexpected))
            if len(files) != 30:
                errors.append(f"Expected exactly 30 files, found {len(files)}.")

            for name, frames in EXPECTED.items():
                if name not in pngs:
                    rows.append(f"| {name}.png | {frames} | — | — | MISSING |")
                    continue
                try:
                    raw = z.read(pngs[name])
                    im = Image.open(BytesIO(raw))
                    im.load()
                    actual_frames = im.width // FRAME if im.height == FRAME else -1
                    expected_size = (frames * FRAME, FRAME)
                    ok = True
                    notes = []
                    if im.format != "PNG":
                        ok = False; notes.append("not PNG")
                    if im.size != expected_size:
                        ok = False; notes.append(f"expected {expected_size[0]}×200")
                    if im.mode != "RGBA":
                        ok = False; notes.append(f"mode {im.mode}, not RGBA")
                    if im.mode == "RGBA":
                        alpha = im.getchannel("A")
                        if alpha.getpixel((0, 0)) != 0 or alpha.getpixel((im.width-1, 0)) != 0 or alpha.getpixel((0, im.height-1)) != 0 or alpha.getpixel((im.width-1, im.height-1)) != 0:
                            ok = False; notes.append("corners not transparent")
                        for i in range(frames):
                            frame = im.crop((i*FRAME, 0, (i+1)*FRAME, FRAME))
                            bbox = frame.getchannel("A").getbbox()
                            if bbox:
                                w, h = bbox[2]-bbox[0], bbox[3]-bbox[1]
                                width_stats.append(w); scale_stats.append(h)
                            else:
                                warnings.append(f"{name}: frame {i+1} is fully transparent.")
                    result = "PASS" if ok else "FAIL: " + "; ".join(notes)
                    if not ok:
                        errors.append(f"{name}.png: " + "; ".join(notes))
                    rows.append(f"| {name}.png | {frames} | {actual_frames if actual_frames >= 0 else 'invalid'} | {im.width}×{im.height} | {result} |")
                except Exception as e:
                    errors.append(f"{name}.png could not be decoded: {e}")
                    rows.append(f"| {name}.png | {frames} | — | — | DECODE ERROR |")
    except BadZipFile:
        errors.append("File is not a valid ZIP archive.")

report()
print(REPORT.read_text(encoding="utf-8"))
if errors:
    raise SystemExit(1)
