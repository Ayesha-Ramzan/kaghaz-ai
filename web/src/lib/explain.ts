import { formatMoney, type Bill, type Field, type Finding } from "./bill";

function evidencedValue(field?: Field): string | null {
  return field?.evidence ? field.value : null;
}

export function explainBill(bill: Bill, findings: Finding[], type?: string | null) {
  const explanation = { paragraphs: [] as string[], roman: [] as string[] };
  function add(urdu: string, roman: string) {
    explanation.paragraphs.push(urdu);
    explanation.roman.push(roman);
  }
  if (type === "rent_agreement") {
    const rent = evidencedValue(bill.rent_amount);
    const day = evidencedValue(bill.rent_payment_day);
    const end = evidencedValue(bill.end_date);
    if (rent !== null) add(`ماہانہ کرایہ ${formatMoney(rent)} درج ہے۔`, `Mahana kiraya ${formatMoney(rent)} hai.`);
    if (day !== null) add(
      `معاہدے کے مطابق ہر مہینے کی ${day} تاریخ کو کرایہ ادا کرنا ہے۔`,
      `Muahiday ke mutabiq har mahinay ki ${day} tareekh ko kiraya dena hai.`,
    );
    const endDate = end?.split("-").reverse().join("-");
    if (endDate) add(`معاہدے کی آخری تاریخ ${endDate} درج ہے۔`, `Muahiday ki aakhri tareekh ${endDate} hai.`);
    return explanation;
  }
  if (type === "bank_statement") {
    const opening = evidencedValue(bill.opening_balance);
    const closing = evidencedValue(bill.closing_balance);
    const fees = evidencedValue(bill.total_fees);
    if (opening !== null) add(`شروع میں اکاؤنٹ کا بیلنس ${formatMoney(opening)} تھا۔`, `Shuru ka balance ${formatMoney(opening)} tha.`);
    if (closing !== null) add(`آخر میں اکاؤنٹ کا بیلنس ${formatMoney(closing)} درج ہے۔`, `Aakhir ka balance ${formatMoney(closing)} hai.`);
    if (fees !== null) add(`اسٹیٹمنٹ میں کل فیس ${formatMoney(fees)} درج ہے۔`, `Statement mein kul fees ${formatMoney(fees)} darj hain.`);
    if (findings.some(({ code }) => code === "recurring_payments")) {
      add("کچھ ادائیگیاں ہر مہینے دہرائی گئی ہو سکتی ہیں۔ نیچے ان کی تفصیل دیکھیں۔",
        "Kuch adaigiyan har mahinay hui ho sakti hain. Unki tafseel neeche dekhein.");
    }
    return explanation;
  }
  const due = evidencedValue(bill.due_date);
  const amount = evidencedValue(bill.amount_within_due_date);
  const late = evidencedValue(bill.amount_after_due_date);
  const gas = type === "gas_bill";
  const units = evidencedValue(gas ? bill.energy_mmbtu : bill.units);

  if (units !== null) {
    add(
      gas ? `بل میں گیس کا استعمال ${units} ایم ایم بی ٹی یو درج ہے۔` : `بل میں ${units} یونٹ درج ہیں۔`,
      gas ? `Bill mein gas ka istemal ${units} MMBTU darj hai.` : `Bill mein ${units} units darj hain.`,
    );
  }
  const date = due?.split("-").reverse().join("-");
  if (date) add(`ادائیگی کی آخری تاریخ ${date} ہے۔`, `Adaigi ki aakhri tareekh ${date} hai.`);
  if (amount !== null) {
    add(`بل میں آخری تاریخ تک قابلِ ادائیگی رقم ${formatMoney(amount)} درج ہے۔`,
      `Aakhri tareekh tak ${formatMoney(amount)} ada karne hain.`);
  }
  if (late !== null) add(`آخری تاریخ کے بعد بل کے مطابق رقم ${formatMoney(late)} ہے۔`,
    `Aakhri tareekh ke baad bill ke mutabiq raqam ${formatMoney(late)} hai.`);

  const charges = findings.find((finding) => finding.code === "components_sum");
  if (charges?.status === "ok") add("درج چارجز کا مجموعہ بل کی رقم سے ملتا ہے۔", "Darj charges ka jama bill ki raqam se milta hai.");
  if (charges?.status === "flagged") {
    add("درج چارجز کا مجموعہ بل کی رقم سے مختلف ہے۔ نیچے حساب دیکھیں اور اصل بل سے ملائیں۔",
      "Darj charges ka jama bill ki raqam se mukhtalif hai. Neeche hisaab dekh kar asal bill se milayein.");
  }
  if (charges?.status === "unsure") add("درج چارجز کے مجموعے کی تصدیق نہیں ہو سکی۔", "Darj charges ke jamay ki tasdeeq nahi ho saki.");
  if (findings.some(({ code }) => code === "consumption_jump")) {
    add("پچھلے مہینے کے مقابلے میں گیس کا استعمال بڑھا ہے۔ دونوں بلوں کے اعداد نیچے دیکھیں۔",
      "Pichlay mahinay ke muqablay gas ka istemal barha hai. Dono billon ke adad neeche dekhein.");
  }
  return explanation;
}
