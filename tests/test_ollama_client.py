from simulator.ollama_client import (
    DEFAULT_OLLAMA_KEEP_ALIVE,
    DEFAULT_OLLAMA_TIMEOUT_S,
    OllamaClient,
)


def test_ollama_default_timeout_exceeds_ten_minutes():
    client = OllamaClient()

    assert DEFAULT_OLLAMA_TIMEOUT_S > 10 * 60
    assert client.timeout_s == DEFAULT_OLLAMA_TIMEOUT_S
    assert client.keep_alive == DEFAULT_OLLAMA_KEEP_ALIVE


def test_ollama_client_rejects_empty_keep_alive():
    try:
        OllamaClient(keep_alive=" ")
    except ValueError as exc:
        assert str(exc) == "keep_alive must not be empty"
    else:
        raise AssertionError("empty keep_alive should be rejected")
