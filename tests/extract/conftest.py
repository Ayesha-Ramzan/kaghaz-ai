"""Fake LLM client and a synthetic bill. No real document data, no network."""

import json

import pytest

from kaghaz.schemas import ElectricityBill

PNG = b"\x89PNG\r\n\x1a\nsynthetic"

PRINTED = {
    "company": "LESCO",
    "reference_number": "00 00000 0000000 U",
    "consumer_number": "0000000",
    "billing_month": "NOV 26",
    "issue_date": "01 DEC 26",
    "due_date": "15 DEC 26",
    "units": "250",
    "previous_reading": "1,000",
    "present_reading": "1,250",
    "energy_charges": "9,000.00",
    "fpa": "-120.50",
    "gst": "1,800",
    "electricity_duty": "135",
    "tv_fee": "35",
    "meter_rent": "25/-",
    "arrears": "0",
    "amount_within_due_date": "Rs. 12,345.00",
    "amount_after_due_date": "13579/-",
}


class FakeClient:
    """Stands in for GeminiClient: replays the queued responses."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def reply(text, stop_reason="end_turn"):
    from kaghaz.llm import LLMRefusalError

    if stop_reason == "refusal":
        return LLMRefusalError("refused")
    return text, "MAX_TOKENS" if stop_reason == "max_tokens" else "STOP"


@pytest.fixture
def wire():
    assert set(PRINTED) == set(ElectricityBill.model_fields)
    return {
        name: {"value": value, "page": 1, "quote": f"{name}: {value}", "missing_reason": "",
              "not_printed": False}
        for name, value in PRINTED.items()
    }


@pytest.fixture
def good_reply(wire):
    return reply(json.dumps(wire))
