"""Build ElectricityBill objects directly from printed-style values."""

from kaghaz.schemas import ElectricityBill

# A consistent synthetic bill: components add up, units match the readings and
# the after-due amount is 10% higher.
CONSISTENT = {
    "units": "510",
    "previous_reading": "6306",
    "present_reading": "6816",
    "energy_charges": "13923.00",
    "fpa": "1586.10",
    "gst": "2506.14",
    "electricity_duty": "208.85",
    "tv_fee": "35.00",
    "meter_rent": "25.00",
    "arrears": "0",
    "amount_within_due_date": "18284.09",
    "amount_after_due_date": "20112.50",
}


NOT_PRINTED = "<not printed>"


def make_bill(**values):
    """Fields not given are unreadable; pass NOT_PRINTED for a line the bill lacks."""
    data = {}
    for name in ElectricityBill.model_fields:
        value = values.get(name)
        if value == NOT_PRINTED:
            data[name] = {"not_printed": True}
        elif value is None:
            data[name] = {"missing_reason": "not read"}
        else:
            data[name] = {
                "value": value,
                "evidence": {"page": 1, "quote": f"{name} {value}"},
            }
    return ElectricityBill.model_validate(data)


def consistent_bill(**overrides):
    return make_bill(**{**CONSISTENT, **overrides})
