"""CPU-only regression tests; no real video, model weights or GPU needed."""
import json
from fractions import Fraction

import av
import pytest
from PIL import Image

from run_track2_v2 import frames_by_index, mark_candidates, prepare_item, validate_candidates, validate_raw
from run_track2 import frames as legacy_frames


@pytest.fixture
def video(tmp_path):
    p = tmp_path / "synthetic.mp4"
    with av.open(str(p), "w") as out:
        stream = out.add_stream("mpeg4", rate=15)
        stream.width, stream.height = 96, 64
        stream.pix_fmt = "yuv420p"
        for i in range(150):
            frame = av.VideoFrame.from_image(Image.new("RGB", (96, 64), (i, 3, 5)))
            frame.pts, frame.time_base = i, Fraction(1, 15)
            for packet in stream.encode(frame):
                out.mux(packet)
        for packet in stream.encode():
            out.mux(packet)
    return p


@pytest.mark.parametrize("index", [6, 20, 35, 56, 98, 125, 137, 146])
def test_rounding_never_drops_decision_frame(video, index):
    seq = frames_by_index(video, index, round(index / 15, 6))
    assert seq[-1][0] == index
    assert all(i <= index for i, _, _ in seq)
    assert seq[-1][1] == pytest.approx(index / 15, abs=1e-6)


def test_invalid_decision(video):
    with pytest.raises(ValueError, match="metadata"):
        frames_by_index(video, 20, 4.0)
    with pytest.raises(ValueError, match="beyond"):
        frames_by_index(video, 150)


def test_actual_manifest_indices_on_synthetic_15fps(video):
    # All 28 indices from the public candidate manifest, in its four clip groups.
    indices=[6,10,15,20,27,35,38,40,42,45,56,98,117,125,137,146,
             30,40,42,46,54,58,61,51,54,56,131,137]
    old_misses=0
    for i in indices:
        t=round(i/15,6)
        old_misses+=round(legacy_frames(video,t)[-1][0]*15)!=i
        assert frames_by_index(video,i,t)[-1][0]==i
    assert old_misses==11


def test_overlay_on_actual_last_frame(video):
    it = {"item_id": "synthetic", "video_relpath": video.name, "decision_frame_index": 20,
        "decision_time_s": 1.333333, "width": 96, "height": 64, "candidate_ids": [1],
        "candidates": [{"candidate_id": 1, "bbox_xyxy_px": [5, 5, 30, 60]}]}
    seq, marked, questions, record = prepare_item(it, video.parent)
    assert record["decoded_last_frame_index"] == 20
    assert record["frame_indices"][-1] == 20
    assert record["plain_rgb_sha256"] != record["marked_rgb_sha256"]
    assert seq[-1][2].size == marked.size
    assert "정규화" in questions["box"] and "가로 96" in questions["box"]


def test_no_invalid_candidate_and_no_repair():
    with pytest.raises(ValueError):
        validate_candidates([{"candidate_id": 1, "bbox_xyxy_px": [0, 0, 101, 5]}], (100, 50), [1])
    assert validate_raw('{"target_id":1}', "select", [1], (100, 50))
    assert not validate_raw('{"target_id":true}', "select", [1], (100, 50))
    assert not validate_raw('```json\n{"target_id":1}\n```', "select", [1], (100, 50))
    assert validate_raw('{"bbox_xyxy":[1,2,10,40]}', "box", [1], (100, 50))
    assert not validate_raw('{"bbox_xyxy":[1,2,10,60]}', "box", [1], (100, 50))
    assert not validate_raw('{"bbox_xyxy":[1,2,NaN,40]}', "box", [1], (100, 50))
