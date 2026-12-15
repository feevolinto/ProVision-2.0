"""Check all 15 chapter boundaries and SRT cues, then write the viewing guide.

Pass the final MP4 as an optional argument to verify stream dimensions,
frame rate and duration against the approved narration timeline.
"""
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

DOCS = Path(__file__).resolve().parent
VOICE = DOCS.parent / "voice"

# Scene IDs follow the approved recording order. Keep the evidence specific
# enough to distinguish separate requirements fulfilled by the same chapter.
EVIDENCE = [
    ("Runtime graphics", "Native introduction draws the Mindanao network."),
    ("Purpose", "A Butuan restocking order motivates the route, truck and toll comparisons."),
    ("Graph", "15 hubs by role, 22 two-way corridors, weight per ton and adjacency lists."),
    ("Location lookup", "Search by name or city, inspect facility details and select a map layer."),
    ("Runtime graphics", "3D facility models, camera movement, Pause motion and Reset view."),
    ("User input", "Supplier, optional stop, delivery type, destination, 20 tons and vehicle."),
    ("Shortest path", "Dijkstra, heap, previous hubs, Replay and the 300 km route via Tagum."),
    ("Result and weight", "Two trips, operating expenses, individual legs and the contracted alternative."),
    ("Practical use", "Compare three trucks, apply a recommendation and use the supplier suggestion."),
    ("Validation and rerouting", "Rate inputs, fees, rerouting through Valencia and Cagayan de Oro, reset."),
    ("Depot constraint", "Deliver to Surigao Project Site through Valencia Depot."),
    ("Minimum spanning tree", "Contracted layer, Kruskal playback, union-find, cycle rejection and 14 links."),
    ("Hash collisions", "Davao Main Supply and General Santos Supply Yard share bucket 8. A linked list keeps both."),
    ("Data and reuse", "Inspect source tables, export files and clear the route."),
    ("Credits", "System title, course and the six developers."),
]


def stamp(seconds):
    """Format the same millisecond resolution as the external SRT."""
    minutes, ms = divmod(round(seconds * 1000), 60000)
    return f"{minutes // 60:02}:{minutes % 60:02}:{ms // 1000:02},{ms % 1000:03}"


def validate_movie(movie, scenes, duration):
    """Check the final container against the production specification."""
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_chapters",
        "-show_format", movie
    ]))
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    times = subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","packet=pts","-of","csv=p=0",movie],text=True)
    stamps=sorted(map(int,times.splitlines()))
    assert len(stamps)==round(duration*30) and all(j*Fraction(video["time_base"])==Fraction(i,30) for i,j in enumerate(stamps))
    print("Checked constant frame spacing across",len(stamps),"video frames")
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    if (video["codec_name"], video["width"], video["height"],
            Fraction(video["avg_frame_rate"])) != ("h264", 1920, 1080, 30):
        raise ValueError("Expected 1920 × 1080 H.264 at 30 fps")
    for stream in (video, audio, probe["format"]):
        if abs(float(stream["duration"]) - duration) > 0.1:
            raise ValueError(f"Expected {duration} s, got {stream['duration']} s")
    chapters = probe["chapters"]
    if len(chapters) != len(scenes):
        raise ValueError(f"Expected {len(scenes)} chapters, got {len(chapters)}")
    for chapter, scene in zip(chapters, scenes):
        if (abs(float(chapter["start_time"]) - scene["start"]) > 0.03
                or abs(float(chapter["end_time"]) - scene["start"] - scene["duration"]) > 0.03
                or chapter["tags"]["title"] != scene["title"]):
            raise ValueError(f"Chapter marker mismatch in scene {scene['id']}")
    sidecar = Path(movie).with_suffix(".srt")
    if sidecar.exists() and sidecar.read_bytes() != (VOICE / "captions.srt").read_bytes():
        raise ValueError("Exported subtitles differ from voice/captions.srt")
    print(f"Verified {duration} s, 1920 × 1080, H.264 30 fps, {audio['codec_name']} audio")


def build_guide(movie=None):
    """Check the generated sidecar against every scene and phrase."""
    scenes = json.loads((VOICE / "scenes.json").read_text(encoding="utf-8"))
    if [item["id"] for item in scenes] != list(range(1, 16)):
        raise ValueError("Missing or reordered chapter")
    end = 0
    blocks, rows = [], []
    for scene, (topic, evidence) in zip(scenes, EVIDENCE):
        start = scene["start"]
        if abs(start-end)>.00001 or not scene["captions"]:
            raise ValueError(f"Missing captions or timeline gap in scene {scene['id']}")
        end = round((start + scene["duration"])*30)/30
        last = 0
        for cue in scene["captions"]:
            if not (last <= cue["start"] < cue["end"] <= scene["duration"]):
                raise ValueError(f"Overlapping or out-of-range caption {cue}")
            last = cue["end"]
            times = f"{stamp(start + cue['start'])} --> {stamp(start + last)}"
            blocks.append(f"{len(blocks) + 1}\n{times}\n{cue['text']}")
        rows.append(f"| {scene['id']:02} | {stamp(start)[3:8]}–{stamp(end)[3:8]} "
                    f"| {topic} | {evidence} |")
    sidecar = (VOICE / "captions.srt").read_text(encoding="utf-8").strip()
    if sidecar != "\n\n".join(blocks):
        raise ValueError("SRT text or timecodes differ from the narration cues")
    if movie:
        validate_movie(movie, scenes, end)
    lines = ["# ProVision 2.0 viewing guide", "",
             f"The {stamp(end)[3:8]} walkthrough has {len(scenes)} scenes and {len(blocks)} subtitle cues. "
             "The time ranges come from the narration track. Each end time is the next chapter boundary.",
             "", "| Scene | Time | Topic | What to look for |", "|---|---|---|---|", *rows, "",
             "See [verification](verification.md) for the source checks and "
             "[oral defense](defense.md) for the calculations and implementation details.", ""]
    (DOCS / "timeline.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Verified {len(blocks)} subtitles in {len(scenes)} scenes")


if __name__ == "__main__":
    build_guide(sys.argv[1] if len(sys.argv) > 1 else None)
