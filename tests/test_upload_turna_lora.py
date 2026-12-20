import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "upload_turna_lora.py"
spec = importlib.util.spec_from_file_location("upload_turna_lora", SCRIPT)
up = importlib.util.module_from_spec(spec)
spec.loader.exec_module(up)


def _adapter(tmp_path, license_line="license: TODO-lisans"):
    (tmp_path / "README.md").write_text(f"---\n{license_line}\n---\n", encoding="utf-8")
    for n in ("adapter_model.safetensors", "adapter_config.json", "training_metrics.json", "gizli.env", "optimizer.pt"):
        (tmp_path / n).write_bytes(b"x")
    return tmp_path


def test_select_files_filters(tmp_path):
    names = {f.name for f in up.select_files(_adapter(tmp_path))}
    assert "gizli.env" not in names and "optimizer.pt" not in names
    assert {"README.md", "adapter_model.safetensors", "training_metrics.json"} <= names


def test_license_is_todo(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    assert up.license_is_todo(_adapter(a) / "README.md")
    assert not up.license_is_todo(_adapter(b, "license: apache-2.0") / "README.md")


@pytest.fixture
def fake_hub(monkeypatch):
    api = MagicMock()
    api.whoami.return_value = {"name": "kullanici"}
    monkeypatch.setattr("huggingface_hub.HfApi", lambda token=None: api)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("HF_WRITE_TOKEN", "hf_dummy")
    return api


def test_dry_run_does_not_write(tmp_path, fake_hub, capsys):
    assert up.main(["--adapter-dir", str(_adapter(tmp_path))]) == 0
    fake_hub.create_repo.assert_not_called()
    fake_hub.upload_folder.assert_not_called()
    out = capsys.readouterr().out
    assert "kullanici/turna-tr-ad-compress-lora" in out and "hf_dummy" not in out


def test_yes_refused_with_todo_license(tmp_path, fake_hub):
    assert up.main(["--yes", "--adapter-dir", str(_adapter(tmp_path))]) == 3
    fake_hub.create_repo.assert_not_called()
    fake_hub.upload_folder.assert_not_called()


def test_yes_uploads_with_real_license(tmp_path, fake_hub):
    assert up.main(["--yes", "--adapter-dir", str(_adapter(tmp_path, "license: apache-2.0"))]) == 0
    fake_hub.create_repo.assert_called_once()
    assert fake_hub.create_repo.call_args.kwargs["private"] is True
