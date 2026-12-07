from fastapi.testclient import TestClient
from typer.testing import CliRunner

from maelstream_engine import __version__
from maelstream_engine.cli import app as cli
from maelstream_engine.main import create_app

runner = CliRunner()


def test_cli_profile_create_and_list() -> None:
    result = runner.invoke(cli, ["profile", "create", "Yo"])
    assert result.exit_code == 0, result.output
    assert "Perfil creado: #1 Yo" in result.output

    result = runner.invoke(cli, ["profile", "list"])
    assert result.exit_code == 0, result.output
    assert "Yo" in result.output


def test_cli_duplicate_profile_fails() -> None:
    runner.invoke(cli, ["profile", "create", "Yo"])
    result = runner.invoke(cli, ["profile", "create", "Yo"])
    assert result.exit_code == 1
    assert "Ya existe" in result.output


def test_cli_info_shows_data_dir(isolated_data_dir) -> None:
    result = runner.invoke(cli, ["info"])
    assert result.exit_code == 0, result.output
    assert str(isolated_data_dir) in result.output


def test_api_health() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}
