from kaghaz.db import Document, make_sessionmaker
from kaghaz.schemas.gas import GasBill

from .conftest import TASK_ID
from .test_documents import PDF, stored


def make_gas(**overrides):
    printed = {
        "company": "SNGPL",
        "consumer_number": "SYNTHETIC-A",
        "billing_month": "JAN 2027",
        "due_date": "2027-01-25",
        "energy_mmbtu": "3",
        "amount_within_due_date": "1000.50",
        "amount_after_due_date": "1150.50",
        "late_payment_surcharge": "100",
        **overrides,
    }
    return GasBill.model_validate({
        name: {"value": printed[name], "evidence": {"page": 1, "quote": printed[name]}}
        if name in printed else {"missing_reason": "unreadable"}
        for name in GasBill.model_fields
    })


def test_gas_upload_uses_the_selected_schema_and_compares_the_previous_account_bill(
    extraction, settings, client,
):
    with make_sessionmaker(settings.database_url).begin() as session:
        for index, bill in enumerate((
            make_gas(billing_month="DEC 2026", energy_mmbtu="2"),
            make_gas(billing_month="DEC 2026", consumer_number="SYNTHETIC-B", energy_mmbtu="1"),
            make_gas(billing_month="NOV 2026", energy_mmbtu="1"),
        ), start=1):
            session.add(Document(
                paperless_id=index, paperless_task_id=TASK_ID, type="gas_bill", status="ready",
                fields=bill.model_dump(mode="json"),
            ))
    extraction.bill = make_gas()
    response = client.post(
        "/documents", files={"file": ("gas.pdf", PDF, "application/pdf")},
        data={"document_type": "gas_bill"},
    )
    assert response.status_code == 202
    assert extraction.types == ["gas_bill"]
    document = stored(client, response)
    assert document["type"] == "gas_bill"
    assert document["fields"]["amount_within_due_date"]["value"] == "1000.50"
    surcharge, history = document["findings"]
    assert surcharge["code"] == "printed_surcharge" and surcharge["status"] == "flagged"
    assert history["code"] == "consumption_jump"
    assert history["evidence"]["items"][1]["document_id"] == 1
    assert history["evidence"]["arithmetic"] == "2 MMBTU → 3 MMBTU (up 50.0%)"
