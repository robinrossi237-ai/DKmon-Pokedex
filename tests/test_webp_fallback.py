"""Build de bureau : un .png demandé mais converti en .webp doit rester accessible."""
import os

from PIL import Image


def test_png_demande_sert_le_webp(client, tmp_path, monkeypatch):
    import dkmon.core as core

    static = tmp_path / "static"
    (static / "images").mkdir(parents=True)
    Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(static / "images" / "seul.webp", "WEBP")
    Image.new("RGBA", (8, 8), (0, 0, 255, 255)).save(static / "images" / "garde.png", "PNG")
    monkeypatch.setattr(core.app, "static_folder", str(static))

    converted = client.get("/static/images/seul.png")
    assert converted.status_code == 200
    assert converted.data[:4] == b"RIFF" and converted.data[8:12] == b"WEBP"
    converted.close()

    original = client.get("/static/images/garde.png")
    assert original.status_code == 200
    assert original.data[:8] == b"\x89PNG\r\n\x1a\n"
    original.close()

    assert client.get("/static/images/absent.png").status_code == 404


def test_chemin_disque_avec_repli_webp(tmp_path):
    from dkmon.core import with_webp_fallback

    webp = tmp_path / "logo.webp"
    webp.write_bytes(b"x")
    assert with_webp_fallback(str(tmp_path / "logo.png")) == str(webp)
    assert with_webp_fallback(str(tmp_path / "rien.png")) == str(tmp_path / "rien.png")
    assert with_webp_fallback("") == ""


def test_script_refuse_les_images_d_origine(tmp_path):
    import subprocess
    import sys

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, os.path.join(root, "scripts", "webp_for_build.py"), str(tmp_path)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "Refus" in (result.stderr + result.stdout)
