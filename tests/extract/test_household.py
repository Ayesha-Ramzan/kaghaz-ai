from decimal import Decimal

from kaghaz.checks.bank import bank_findings
from kaghaz.extract import questions
from kaghaz.extract.household import Debit
from kaghaz.extract.questions import Answer, Citation
from kaghaz.schemas.household import BankStatement


def present(value: str, quote: str | None = None) -> dict:
    return {"value": value, "evidence": {"page": 1, "quote": quote or value}}


def test_bank_findings_trace_fees_and_recurring_payments_to_rows():
    balances = {"opening_balance": "1000", "total_credits": "500", "total_debits": "300", "closing_balance": "1200"}
    statement = BankStatement.model_validate({
        name: present(balances[name]) if name in balances else {"missing_reason": "unreadable"}
        for name in BankStatement.model_fields
    })
    debits = []
    for date, description, amount in (
        ("03/01/2027", "Example subscription", "100"),
        ("03/02/2027", "Example subscription", "100.00"),
        ("04/02/2027", "Card fee", "25.50"),
    ):
        quote = f"{date} {description} {amount}"
        debits.append(Debit(date=present(date, quote), description=present(description, quote), amount=present(amount, quote)))
    balance, fees, recurring = bank_findings(statement, tuple(debits))
    assert balance.status == "ok"
    assert fees.evidence.items[0].value == str(Decimal("25.50"))
    assert recurring.code == "recurring_payments" and len(recurring.evidence.items) == 2


def test_question_rejects_a_quote_absent_from_the_retrieved_source(monkeypatch):
    monkeypatch.setattr(
        questions, "extract_structured",
        lambda *args, **kwargs: Answer(
            answer="An unsupported answer.", citations=[Citation(excerpt=1, quote="The period is ten days.")]
        ),
    )
    result = questions.answer_question(
        "The notice period is thirty days.", "How long is the notice period?", client=None, model="mock",
    )
    assert result.answer == "" and result.citations == []
