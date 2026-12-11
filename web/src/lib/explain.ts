/**
 * A short summary in Urdu and Roman Urdu, built from templates and the values
 * that have evidence. A value that is not there is said to be missing.
 */
import {
  documentType,
  formatMoney,
  type Bill,
  type BillFieldName,
  type Finding,
} from "./bill";

export interface Explanation {
  urdu: string[];
  roman: string[];
}

type Line = [urdu: string, roman: string];

interface Item {
  field: BillFieldName;
  name: Line;
  say: (value: string) => Line;
}

const date = (value: string) => value.replace(/^(\d{4})-(\d{2})-(\d{2})$/, "$3-$2-$1");

const money = (field: BillFieldName, urdu: string, roman: string): Item => ({
  field,
  name: [urdu, roman],
  say: (value) => [
    `${urdu} ${formatMoney(value)} درج ہے۔`,
    `${roman} ${formatMoney(value)} likhi hai.`,
  ],
});

const day = (field: BillFieldName, urdu: string, roman: string): Item => ({
  field,
  name: [urdu, roman],
  say: (value) => [`${urdu} ${date(value)} ہے۔`, `${roman} ${date(value)} hai.`],
});

const BILL_AMOUNTS: Item[] = [
  day("due_date", "ادائیگی کی آخری تاریخ", "Adaigi ki aakhri tareekh"),
  money("amount_within_due_date", "آخری تاریخ تک کی رقم", "Aakhri tareekh tak ki raqam"),
  money("amount_after_due_date", "آخری تاریخ کے بعد کی رقم", "Aakhri tareekh ke baad ki raqam"),
];

const ITEMS: Record<string, Item[]> = {
  electricity_bill: [
    {
      field: "units",
      name: ["استعمال شدہ یونٹ", "Istemal shuda units"],
      say: (value) => [`بل میں ${value} یونٹ درج ہیں۔`, `Bill mein ${value} units likhe hain.`],
    },
    ...BILL_AMOUNTS,
  ],
  gas_bill: [
    {
      field: "energy_mmbtu",
      name: ["گیس کا استعمال", "Gas ka istemal"],
      say: (value) => [
        `بل میں گیس کا استعمال ${value} MMBTU درج ہے۔`,
        `Bill mein gas ka istemal ${value} MMBTU likha hai.`,
      ],
    },
    ...BILL_AMOUNTS,
  ],
  rent_agreement: [
    money("rent_amount", "ماہانہ کرایہ", "Mahana kiraya"),
    {
      field: "rent_payment_day",
      name: ["کرایہ دینے کا دن", "Kiraya dene ka din"],
      say: (value) => [
        `کرایہ ہر مہینے کی ${value} تاریخ کو دینا ہے۔`,
        `Kiraya har mahine ki ${value} tareekh ko dena hai.`,
      ],
    },
    day("end_date", "معاہدے کی آخری تاریخ", "Muahide ki aakhri tareekh"),
    money("deposit", "سکیورٹی ڈپازٹ", "Security deposit"),
  ],
  bank_statement: [
    money("opening_balance", "شروع کا بیلنس", "Shuru ka balance"),
    money("closing_balance", "آخر کا بیلنس", "Aakhir ka balance"),
    money("total_fees", "کل فیس", "Kul fees"),
  ],
};

/** Only what a check actually decided; titles and amounts stay in the findings list. */
const CHECKS: Record<string, Partial<Record<Finding["status"], Line>>> = {
  components_sum: {
    ok: ["چارجز کا جوڑ بل کی رقم سے ملتا ہے۔", "Charges ka jor bill ki raqam se milta hai."],
    flagged: [
      "چارجز کا جوڑ بل کی رقم سے نہیں ملتا۔ اصل بل سے ملا کر دیکھیں۔",
      "Charges ka jor bill ki raqam se nahi milta. Asal bill se mila kar dekhein.",
    ],
    unsure: ["چارجز کے جوڑ کی تصدیق نہیں ہو سکی۔", "Charges ke jor ki tasdeeq nahi ho saki."],
  },
  late_surcharge: {
    flagged: [
      "دیر سے ادائیگی کی اضافی رقم ایک بار دیکھ لیں۔",
      "Der se adaigi ki izafi raqam ek baar dekh lein.",
    ],
  },
  statement_balance: {
    ok: ["آخر کا بیلنس حساب سے ملتا ہے۔", "Aakhir ka balance hisaab se milta hai."],
    flagged: [
      "آخر کا بیلنس حساب سے نہیں ملتا۔ اسٹیٹمنٹ دیکھ لیں۔",
      "Aakhir ka balance hisaab se nahi milta. Statement dekh lein.",
    ],
    unsure: ["بیلنس کی تصدیق نہیں ہو سکی۔", "Balance ki tasdeeq nahi ho saki."],
  },
  statement_fees: {
    flagged: ["فیس کی لائنیں ایک بار دیکھ لیں۔", "Fees ki lines ek baar dekh lein."],
  },
  recurring_payment: {
    flagged: [
      "کچھ ادائیگیاں ہر مہینے دہرائی جا رہی ہو سکتی ہیں۔",
      "Kuch adaigiyan har mahine dohrai ja rahi ho sakti hain.",
    ],
  },
};

export function explain(bill: Bill, findings: Finding[], type: string | null): Explanation {
  const kind = documentType(type);
  const lines: Line[] = (kind ? ITEMS[kind] : []).map(({ field, name, say }) => {
    const entry = bill[field];
    if (entry?.not_printed) {
      return [`${name[0]} بل پر درج نہیں۔`, `${name[1]} bill par nahi hai.`];
    }
    if (!entry?.evidence || entry.value === null) {
      return [`${name[0]} پڑھا نہیں جا سکا۔`, `${name[1]} parha nahi ja saka.`];
    }
    return say(entry.value);
  });
  for (const { code, status } of findings) {
    const line = CHECKS[code]?.[status];
    // Several recurring payments get one sentence.
    if (line && !lines.includes(line)) lines.push(line);
  }
  return { urdu: lines.map(([urdu]) => urdu), roman: lines.map(([, roman]) => roman) };
}
