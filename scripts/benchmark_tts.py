"""Run deterministic R2 Vietnamese TTS candidate benchmark on the original demo story."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from audioverse.content import read_json  # noqa: E402
from audioverse.tts import benchmark_tts_candidates  # noqa: E402


def main() -> None:
    story = read_json(ROOT / "content" / "demo_story" / "story.json")
    paragraphs = [scene["text"] for scene in story["scenes"].values()]
    report = benchmark_tts_candidates(paragraphs)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
