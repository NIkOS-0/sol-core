import os

from sol_core.config import load_dotenv


def test_load_dotenv_sets_missing_only(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# comment\nLLM_API_KEY=sk-or-abc\nLLM_MODEL="openai/gpt-4o-mini"\nEXISTING=from_file\n\nBAD LINE\n', encoding="utf-8")
    monkeypatch.setenv("EXISTING", "from_env")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    loaded = load_dotenv(f)
    assert os.environ["LLM_API_KEY"] == "sk-or-abc" and os.environ["LLM_MODEL"] == "openai/gpt-4o-mini"
    assert os.environ["EXISTING"] == "from_env" and loaded == ["LLM_API_KEY", "LLM_MODEL"]


def test_load_dotenv_missing_file(tmp_path):
    assert load_dotenv(tmp_path / "nope.env") == []


def test_load_dotenv_utf8_bom(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_bytes("﻿BOM_KEY=1\r\n".encode())
    monkeypatch.delenv("BOM_KEY", raising=False)
    load_dotenv(f)
    assert os.environ["BOM_KEY"] == "1"
