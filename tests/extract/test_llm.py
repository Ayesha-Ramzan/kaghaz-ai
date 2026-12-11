import json
import logging
import traceback

import httpx
import pytest
from conftest import PNG, FakeClient, reply
from pydantic import BaseModel, ConfigDict

from kaghaz import llm

SECRET = "SECRET-ACCOUNT-123"


class Answer(BaseModel):
    number: int


def call(client, **kwargs):
    return llm.extract_structured([PNG], SECRET, Answer, "read it", client=client, **kwargs)


def test_sends_pages_text_and_schema(monkeypatch):
    monkeypatch.delenv("KAGHAZ_MODEL", raising=False)
    client = FakeClient(reply('{"number": 1}'))
    assert call(client).number == 1
    sent = client.calls[0]
    assert sent["model"] == llm.DEFAULT_MODEL
    assert sent["schema"]["properties"]["number"]["type"] == "integer"
    content = sent["parts"]
    assert content[1]["inlineData"]["mimeType"] == "image/png"
    assert SECRET in content[2]["text"]


def test_model_comes_from_config(monkeypatch):
    monkeypatch.setenv("KAGHAZ_MODEL", "configured-model")
    client = FakeClient(reply('{"number": 1}'))
    call(client)
    assert client.calls[0]["model"] == "configured-model"


@pytest.mark.parametrize("bad", ["not json", "{}", json.dumps({"number": SECRET})])
def test_malformed_output_is_retried_once(bad, caplog):
    caplog.set_level(logging.DEBUG)
    client = FakeClient(reply(bad), reply('{"number": 2}'))
    assert call(client).number == 2
    assert len(client.calls) == 2
    note = client.calls[1]["parts"][-1]["text"]
    assert "previous attempt was invalid" in note
    assert SECRET not in note
    assert SECRET not in caplog.text


def test_two_bad_outputs_raise_without_leaking():
    bad = reply(json.dumps({"number": SECRET}))
    client = FakeClient(bad, bad)
    with pytest.raises(llm.LLMOutputError) as caught:
        call(client)
    assert len(client.calls) == 2
    assert SECRET not in "".join(traceback.format_exception(caught.value))


def test_unexpected_key_from_the_model_is_not_echoed():
    class Strict(BaseModel):
        model_config = ConfigDict(extra="forbid")
        number: int

    bad = reply(json.dumps({"number": 1, SECRET: 1}))
    with pytest.raises(llm.LLMOutputError) as caught:
        llm.extract_structured([PNG], "", Strict, "read", client=FakeClient(bad, bad))
    assert SECRET not in str(caught.value)


def test_missing_credentials_are_a_typed_error(monkeypatch):
    from kaghaz.config import Settings

    monkeypatch.setattr(llm, "get_settings", lambda: Settings(gemini_api_key=""))
    with pytest.raises(llm.LLMRequestError, match="GEMINI_API_KEY"):
        llm.extract_structured([], "", Answer, "read")


def test_truncated_output_retries_with_more_room():
    client = FakeClient(reply('{"num', "max_tokens"), reply('{"number": 3}'))
    assert call(client).number == 3
    assert client.calls[1]["max_tokens"] == 2 * client.calls[0]["max_tokens"]


def test_refusal_is_not_retried():
    client = FakeClient(reply("no", "refusal"))
    with pytest.raises(llm.LLMRefusalError):
        call(client)
    assert len(client.calls) == 1


def test_api_error_is_typed_and_carries_no_body(caplog):
    def handler(request):
        raise httpx.ConnectError(SECRET, request=request)

    client = llm.GeminiClient("test", transport=httpx.MockTransport(handler))
    with pytest.raises(llm.LLMRequestError) as caught:
        call(client)
    assert SECRET not in "".join(traceback.format_exception(caught.value))
    assert SECRET not in caplog.text


def test_unknown_image_type_is_rejected():
    with pytest.raises(ValueError):
        llm.extract_structured([b"%PDF-1.7"], "", Answer, "read", client=FakeClient())


def test_the_doubled_retry_sends_gemini_rest_requests():
    sent = []

    def handler(request):
        assert request.url.path == f"/v1beta/models/{llm.DEFAULT_MODEL}:generateContent"
        assert request.headers["x-goog-api-key"] == "test"
        assert not request.url.query
        payload = json.loads(request.content)
        config = payload["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert "number" in config["responseJsonSchema"]["properties"]
        assert payload["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "image/png"
        sent.append(config["maxOutputTokens"])
        return httpx.Response(
            200,
            json={"candidates": [{
                "finishReason": "MAX_TOKENS" if len(sent) == 1 else "STOP",
                "content": {"parts": [{"text": '{"number": 3}'}]},
            }]},
        )

    client = llm.GeminiClient("test", transport=httpx.MockTransport(handler))
    assert call(client, model=llm.DEFAULT_MODEL).number == 3
    assert sent == [16000, 32000]


def test_retry_a_temporary_gemini_failure(monkeypatch):
    delays = []
    monkeypatch.setattr(llm.time, "sleep", delays.append)
    responses = iter([
        httpx.Response(503),
        httpx.Response(502),
        httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [{"text": '{"number": 5}'}]},
        }]}),
    ])
    client = llm.GeminiClient("test", transport=httpx.MockTransport(lambda _: next(responses)))
    try:
        assert call(client, model=llm.DEFAULT_MODEL).number == 5
    finally:
        client.close()
    assert delays == [1, 2]
