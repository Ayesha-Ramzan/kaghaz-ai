import json
import logging
import traceback

import anthropic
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
    assert sent["model"] == "claude-sonnet-5-5"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    content = sent["messages"][0]["content"]
    assert content[1]["source"]["media_type"] == "image/png"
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
    note = client.calls[1]["messages"][0]["content"][-1]["text"]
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


def test_missing_credentials_are_a_typed_error():
    with pytest.raises(llm.LLMRequestError):
        call(FakeClient(TypeError("Could not resolve authentication method")))


def test_truncated_output_retries_with_more_room():
    client = FakeClient(reply('{"num', "max_tokens"), reply('{"number": 3}'))
    assert call(client).number == 3
    assert client.calls[1]["max_tokens"] == 2 * client.calls[0]["max_tokens"]


def test_refusal_is_not_retried():
    client = FakeClient(reply("no", "refusal"))
    with pytest.raises(llm.LLMRefusalError):
        call(client)
    assert len(client.calls) == 1


def test_api_error_is_typed_and_carries_no_body():
    request = httpx.Request("POST", "https://example.invalid")
    error = anthropic.APIConnectionError(message=SECRET, request=request)
    with pytest.raises(llm.LLMRequestError) as caught:
        call(FakeClient(error))
    assert SECRET not in "".join(traceback.format_exception(caught.value))


def test_sdk_debug_logging_of_request_bodies_is_dropped(caplog):
    caplog.set_level(logging.DEBUG)
    logging.getLogger("anthropic._base_client").debug("Request options: %s", SECRET)
    assert SECRET not in caplog.text


def test_unknown_image_type_is_rejected():
    with pytest.raises(ValueError):
        llm.extract_structured([b"%PDF-1.7"], "", Answer, "read", client=FakeClient())


def test_the_doubled_retry_is_accepted_by_the_real_sdk():
    # Whichever HTTP package the installed SDK is built on.
    httpx2 = pytest.importorskip("httpx2")
    sent = []

    def handler(request):
        sent.append(json.loads(request.content)["max_tokens"])
        return httpx2.Response(
            200,
            json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": "m",
                "content": [{"type": "text", "text": '{"number": 3}'}],
                "stop_reason": "max_tokens" if len(sent) == 1 else "end_turn",
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    client = anthropic.Anthropic(
        api_key="test", http_client=httpx2.Client(transport=httpx2.MockTransport(handler))
    )
    assert llm.extract_structured([], "text", Answer, "read", client=client).number == 3
    assert sent == [16000, 32000]
