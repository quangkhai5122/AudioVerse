"""Generate real offline Vietnamese WAV chapters for the Public Domain audiobook adaptation.

Uses the locally installed Windows WinRT Vietnamese voice (`Microsoft An vi-VN`) via
`scripts/win_vi_tts.ps1` sentence-by-sentence, concatenates the PCM frames with natural
pauses, writes millisecond-accurate `transcript_segments` and `duration_ms` back into
`content/audiobooks/ba_chang_linh_ngu_lam/book.json`, and updates SHA-256 digests in
`content/licenses/musketeers_license.json`.

Zero network calls; zero third-party copyrighted audio.
"""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK_PATH = ROOT / "content" / "audiobooks" / "ba_chang_linh_ngu_lam" / "book.json"
LICENSE_PATH = ROOT / "content" / "licenses" / "musketeers_license.json"
MEDIA_DIR = ROOT / "media" / "audiobooks" / "ba-chang-linh-ngu-lam"
TTS_SCRIPT = ROOT / "scripts" / "win_vi_tts.ps1"

PAUSE_MS = 320


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _synth_sentence_wav(text: str, tmp_dir: Path, stem: str) -> bytes:
    txt_file = tmp_dir / f"{stem}.txt"
    wav_file = tmp_dir / f"{stem}.wav"
    txt_file.write_text(text, encoding="utf-8")
    proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(TTS_SCRIPT),
            "-TextFile",
            str(txt_file),
            "-OutWav",
            str(wav_file),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    if "OK:" not in proc.stdout:
        raise RuntimeError(f"WinRT TTS did not succeed: {proc.stdout} {proc.stderr}")
    return wav_file.read_bytes()


def main() -> None:
    book = json.loads(BOOK_PATH.read_text(encoding="utf-8"))
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    chapter_hashes: dict[str, str] = {}

    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        for ch in book["chapters"]:
            ch_id = ch["id"]
            segments: list[dict] = []
            pcm_chunks: list[bytes] = []
            params: tuple[int, int, int] | None = None
            cursor_ms = 0

            for idx, sent in enumerate(ch["sentences"]):
                raw_wav = _synth_sentence_wav(sent["text"], tmp_dir, f"{ch_id}_{idx}")
                with wave.open(io.BytesIO(raw_wav), "rb") as wf:
                    nchannels = wf.getnchannels()
                    sampwidth = wf.getsampwidth()
                    framerate = wf.getframerate()
                    frames = wf.readframes(wf.getnframes())
                    sent_ms = round((wf.getnframes() / framerate) * 1000)

                if params is None:
                    params = (nchannels, sampwidth, framerate)
                elif params != (nchannels, sampwidth, framerate):
                    raise RuntimeError(f"Inconsistent WAV params in {ch_id}: {params}")

                start_ms = cursor_ms
                end_ms = start_ms + sent_ms
                segments.append(
                    {
                        "index": idx,
                        "speaker": sent.get("speaker", "narrator"),
                        "text": sent["text"],
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                    }
                )
                pcm_chunks.append(frames)
                cursor_ms = end_ms

                if idx < len(ch["sentences"]) - 1:
                    pause_frames = int((PAUSE_MS / 1000.0) * framerate)
                    pcm_chunks.append(b"\x00" * (pause_frames * nchannels * sampwidth))
                    cursor_ms += PAUSE_MS

            assert params is not None
            nchannels, sampwidth, framerate = params
            out_wav = MEDIA_DIR / ch["audio_relpath"]
            with wave.open(str(out_wav), "wb") as out_wf:
                out_wf.setnchannels(nchannels)
                out_wf.setsampwidth(sampwidth)
                out_wf.setframerate(framerate)
                out_wf.writeframes(b"".join(pcm_chunks))

            ch["duration_ms"] = cursor_ms
            ch["transcript_segments"] = segments
            ch["text"] = " ".join(s["text"] for s in ch["sentences"])
            chapter_hashes[ch_id] = _sha256_file(out_wav)
            print(
                f"Synthesized {out_wav.name}: duration={cursor_ms}ms, "
                f"bytes={out_wav.stat().st_size}, segments={len(segments)}"
            )

    # Update canon_facts min_position_ms to align accurately with real synthesized segment timings
    seg_by_ch = {ch["id"]: ch["transcript_segments"] for ch in book["chapters"]}
    fact_seg_map = {
        "fact-ch1-brotherhood": ("ch1", 0),
        "fact-ch1-diamonds-gifted": ("ch1", 1),
        "fact-ch1-richelieu-trap": ("ch1", 2),
        "fact-ch1-mission-accepted": ("ch1", 3),
        "fact-ch2-ambush": ("ch2", 0),
        "fact-ch2-milady-theft": ("ch2", 2),
        "fact-ch2-jeweler-rush": ("ch2", 3),
        "fact-ch3-louvre-tension": ("ch3", 0),
        "fact-ch3-triumph": ("ch3", 2),
    }
    for fact in book["canon_facts"]:
        ch_id, seg_idx = fact_seg_map[fact["id"]]
        fact["min_position_ms"] = seg_by_ch[ch_id][seg_idx]["start_ms"]

    BOOK_PATH.write_text(
        json.dumps(book, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    book_sha = _sha256_file(BOOK_PATH)

    assets = {}
    for ch in book["chapters"]:
        ch_id = ch["id"]
        assets[ch_id] = {
            "asset_id": f"musketeers-audio-{ch_id}",
            "work_id": book["id"],
            "edition_id": book["edition_id"],
            "scene_id": ch_id,
            "source_type": "synthetic_tts",
            "sha256": chapter_hashes[ch_id],
            "rights_grant_id": book["license_id"],
            "rights_grant_version": 1,
            "status": "published",
            "model_version": "windows-oncore-vi-VN-an-16khz-wav",
        }

    license_manifest = {
        "id": book["license_id"],
        "content_id": book["id"],
        "type": "public-domain-adaptation-for-this-project",
        "rights_holder": "AudioVerse starter project content owner (original Vietnamese adaptation)",
        "provenance": (
            "Original Vietnamese audiobook adaptation written directly for AudioVerse from "
            "Alexandre Dumas's 1844 Public Domain classic 'Les Trois Mousquetaires'; "
            "no copyrighted commercial translation or scraped audio used."
        ),
        "verified_for_demo": True,
        "permissions": ["stream", "offline", "derivative", "tts"],
        "denied": ["voice_clone", "training"],
        "territory": "Demo only; commercial publication requires legal signoff",
        "evidence": (
            "Original adaptation in content/audiobooks/ba_chang_linh_ngu_lam/book.json; "
            "offline local Windows Vietnamese speech synthesis (Microsoft An vi-VN)"
        ),
        "production_approval": False,
        "reviewer_note": "Demo-only manifest for Public Domain adaptation; production_approval remains false",
        "grant": {
            "grant_id": book["license_id"],
            "version": 1,
            "work_id": book["id"],
            "edition_id": book["edition_id"],
            "source_type": "original_project",
            "submitter_id": "author-demo-origin",
            "reviewer_id": "reviewer-demo-governance",
            "state": "PUBLISHED",
            "granted_actions": ["stream", "offline", "derivative", "tts"],
            "denied_actions": ["voice_clone", "training"],
            "territories": ["VN", "DEMO_LOCAL"],
            "languages": ["vi-VN"],
            "valid_from": "2026-01-01T00:00:00Z",
            "expires_at": "2028-12-31T23:59:59Z",
            "takedown_active": False,
            "dispute_active": False,
            "verified_for_demo": True,
            "production_approval": False,
            "chain_of_title": {
                "literary_author": "Alexandre Dumas (1844, Public Domain) · Vietnamese adaptation by AudioVerse",
                "economic_rights_holder": "AudioVerse starter project content owner",
                "source_language": "vi-VN",
                "is_translated": False,
                "translation_holder": None,
                "adaptation_holder": "AudioVerse Original Studio",
                "performer_holder": None,
                "master_recording_holder": None,
                "voice_consent_holder": None,
                "attribution_text": (
                    "Chuyển thể tiếng Việt nguyên bản từ nguyên tác Phạm vi công cộng "
                    "(Alexandre Dumas, 1844) · Giọng đọc AI (Windows Microsoft An vi-VN)"
                ),
                "voice_label": "synthetic_tts",
            },
            "evidence": {
                "evidence_id": "ev-pd-musketeers-2026-v1",
                "contract_version": 1,
                "document_sha256": book_sha,
                "submitted_by": "author-demo-origin",
                "submitted_at": "2026-12-01T00:00:00Z",
                "source_url": None,
                "notes": (
                    "SHA-256 of content/audiobooks/ba_chang_linh_ngu_lam/book.json; "
                    "offline local Windows Vietnamese speech WAV chapters."
                ),
            },
            "audit_log": [
                {
                    "audit_id": "audit-musketeers-2026-0001",
                    "reviewer_id": "reviewer-demo-governance",
                    "reviewer_role": "rights_officer",
                    "decision": "APPROVE",
                    "decided_at": "2026-12-01T00:10:00Z",
                    "evidence_version": 1,
                    "note": "Approved Public Domain adaptation for local demo; production_approval remains false.",
                }
            ],
        },
        "assets": assets,
    }
    LICENSE_PATH.write_text(
        json.dumps(license_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {BOOK_PATH.name} (sha256={book_sha[:12]}...) and {LICENSE_PATH.name}")


if __name__ == "__main__":
    main()
