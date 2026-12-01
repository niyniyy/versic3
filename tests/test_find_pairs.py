from crnn.preprocess import find_pairs


def touch(p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x")


def test_find_pairs_skips_macosx_and_pairs_midi(tmp_path):
    for player, cat in (("P1", "singlenotes"), ("P2", "scales")):
        base = tmp_path / f"{player}_{cat}" / f"{player}_{cat}"
        touch(base / "audio" / "directinput" / f"directinput_all{cat}.wav")
        touch(base / "audio" / "micamp" / f"micamp_all{cat}.wav")
        touch(base / "midi" / f"midi_all{cat}.mid")
        touch(tmp_path / f"{player}_{cat}" / "__MACOSX" / f"{player}_{cat}" / "audio" / "micamp" / f"._micamp_all{cat}.wav")
    pairs = find_pairs(tmp_path)
    assert len(pairs) == 4
    assert {p["player"] for p in pairs} == {"P1", "P2"}
    assert all(p["mid"].name.startswith("midi_") for p in pairs)
    assert len(find_pairs(tmp_path, only="scales")) == 2
