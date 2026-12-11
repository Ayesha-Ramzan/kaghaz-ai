/**
 * UI languages. English is the source of truth: every other language must
 * define the same keys, so a missing translation is a compile error, not a
 * blank label. No i18n library is needed for three locales.
 */

export const LOCALES = {
  en: "English",
  ur: "اردو",
  "ur-Latn": "Roman Urdu",
} as const;

export type Locale = keyof typeof LOCALES;

export const DEFAULT_LOCALE: Locale = "en";

/** The cookie the server reads so a reload keeps the chosen language. */
export const LOCALE_COOKIE = "kaghaz_language";

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && Object.hasOwn(LOCALES, value);
}

export function isRtl(locale: Locale): boolean {
  return locale === "ur";
}

const en = {
  "nav.upload": "Upload",
  "nav.history": "History",
  "nav.main": "Main navigation",
  "footer.storage": "Your documents are stored on your Kaghaz server.",

  "language.open": "Change language",
  "language.title": "Choose your language",
  "language.hint": "The whole app and the assistant will use this language.",
  "language.selected": "Selected",
  "language.close": "Close",
  "language.en.note": "Left to right",
  "language.ur.note": "Right to left, Nastaliq script",
  "language.urLatn.note": "Urdu written in English letters",

  "home.tagline": "Understand your bills, rent agreements, and bank statements in simple Urdu.",
  "home.urduTagline": "اپنے کاغذات آسان اردو میں سمجھیں۔",
  "home.upload": "Upload a document",
  "home.sample": "See a sample bill",
  "home.storageNote":
    "Your file is stored on your Kaghaz server and sent to the AI provider configured on that server for reading.",
  "home.howItWorks": "How it works",
  "home.step1.title": "Upload",
  "home.step1.text": "Choose a document type and add a file or photo.",
  "home.step2.title": "Read and check",
  "home.step2.text": "See the key details in Urdu and check the figures against the document.",
  "home.step3.title": "Get reminders",
  "home.step3.text": "With Discord connected, get reminders for bill payments and rent.",

  "type.electricity_bill": "Electricity bill",
  "type.gas_bill": "Gas bill",
  "type.rent_agreement": "Rent agreement",
  "type.bank_statement": "Bank statement",
  "section.electricity_bill": "Electricity bills",
  "section.gas_bill": "Gas bills",
  "section.rent_agreement": "Rent agreements",
  "section.bank_statement": "Bank statements",

  "upload.type": "Document type",
  "upload.drag": "Drag a document here",
  "upload.choose": "Choose a file",
  "upload.photo": "Take a photo",
  "upload.hint": "PDF, JPG or PNG, up to 10 MB",
  "upload.busy": "Uploading…",
  "upload.process": "Process document",
  "upload.processing": "Processing…",
  "upload.notUploaded": "Your file was not uploaded.",
  "upload.fileTooLarge": "The file is too large (maximum 10 MB).",

  "history.title": "History",
  "history.subtitle": "Your uploaded documents, newest first.",
  "history.loading": "Loading history…",
  "history.emptyTitle": "No documents yet",
  "history.emptyLink": "Upload a document",
  "history.latest": "Latest",
  "history.newestUploads": "Newest uploads",
  "history.loadMore": "Load more",
  "history.loadingMore": "Loading…",
  "history.tryAgain": "Try again",
  "history.unavailable": "History is unavailable on this Kaghaz server.",
  "history.document": "Document",
  "history.countOne": "{count} document",
  "history.countMany": "{count} documents",
  "history.amountPayable": "Payable",
  "history.monthlyRent": "Monthly rent",
  "history.closingBalance": "Closing balance",
  "history.billMonth": "Bill month",
  "history.statement": "Statement",
  "history.due": "Due",
  "history.ends": "Ends",
  "history.uploaded": "Uploaded {date}",
  "history.pleaseCheck": "Please check",
  "status.processing": "Processing",
  "status.ready": "Ready",
  "status.failed": "Failed",

  "document.back": "Back to History",
  "document.heading": "Document {id}",
  "document.reading": "Reading your document…",
  "document.failedAs": "This document could not be read as {type}.",
  "document.failed.ocr_failed": "The text could not be read from this file.",
  "document.failed.ocr_timeout": "Reading the file took too long.",
  "document.failed.duplicate": "This document was already uploaded.",
  "document.failed.paperless_error": "Document storage had a problem.",
  "document.failed.other": "This document could not be processed.",
  "document.unsupported": "This kind of document cannot be shown yet.",
  "document.noDetails": "Your document is saved, but it has no {noun} details.",
  "document.skippedStrong": "Some pages were not read.",
  "document.skippedOne":
    "1 page of this PDF was not read, so amounts may be missing. Check the {noun} itself.",
  "document.skippedMany":
    "{count} pages of this PDF were not read, so amounts may be missing. Check the {noun} itself.",
  "document.dropped": "Some checks could not be shown. Check the {noun} itself.",
  "document.noun.electricity_bill": "bill",
  "document.noun.gas_bill": "bill",
  "document.noun.rent_agreement": "agreement",
  "document.noun.bank_statement": "statement",
  "document.as.electricity_bill": "an electricity bill",
  "document.as.gas_bill": "a gas bill",
  "document.as.rent_agreement": "a rent agreement",
  "document.as.bank_statement": "a PKR bank statement",

  "sample.strong": "Sample data.",
  "sample.note":
    "This is an invented bill to show how results will look. It is not your document.",
  "sample.alt": "Sample electricity bill",

  "summary.aria": "Document summary",
  "details.heading": "Document details",
  "value.notPrinted": "Not on this bill",
  "value.notRead": "Not read: {reason}",
  "value.pageLabel": "Page {page}:",

  "findings.heading": "Ghalat charge? What we checked",
  "findings.status.flagged": "Please check",
  "findings.status.unsure": "Could not check",
  "findings.status.ok": "OK",
  "findings.confidence": "{level} confidence",
  "confidence.high": "high",
  "confidence.medium": "medium",
  "confidence.low": "low",
  "findings.unsure": "This could not be checked, so it is not confirmed as correct.",
  "findings.missing": "Not read from the {noun}: {fields}",
  "findings.notPrinted": "Not on this bill (counted as 0): {fields}",
  "findings.earlier": "Earlier bill",
  "findings.pageLabel": "page {page}:",
  "findings.previous": "Previous bill: {field}",
  "other.fee_lines": "Fee lines",
  "other.debit_lines": "Payment lines",

  "questions.title": "Ask about this agreement",
  "questions.privacy":
    "Your question and the agreement are sent to the AI provider set up on your server.",
  "questions.label": "Your question",
  "questions.ask": "Ask",
  "questions.reading": "Reading the agreement…",
  "questions.notFound": "Not found in the agreement.",
  "questions.from": "From the agreement",
  "questions.error.409": "Questions work only on a rent agreement that has been read.",
  "questions.error.502": "The question could not be answered right now. Try again.",

  "urdu.heading": "Explanation in Urdu",
  "urdu.headingRoman": "Explanation in Roman Urdu",
  "urdu.roman": "Roman Urdu",

  "error.unreachable": "The Kaghaz server is not reachable.",
  "error.network": "No connection. Check your network and try again.",
  "error.config": "The server is not set up correctly (API token).",
  "error.notFound": "This document was not found.",
  "error.tooLarge": "The file is too large (maximum 10 MB).",
  "error.type": "Only PDF, JPG and PNG files are accepted.",
  "error.storage": "Document storage is unavailable. Try again later.",
  "error.generic": "Something went wrong. Try again.",

  "field.company": "Company",
  "field.reference_number": "Reference number",
  "field.consumer_number": "Consumer number",
  "field.billing_month": "Billing month",
  "field.issue_date": "Issue date",
  "field.due_date": "Due date",
  "field.units": "Units (kWh)",
  "field.previous_reading": "Previous reading",
  "field.present_reading": "Present reading",
  "field.energy_charges": "Energy charges",
  "field.fpa": "Fuel price adjustment",
  "field.gst": "GST",
  "field.electricity_duty": "Electricity duty",
  "field.tv_fee": "TV fee",
  "field.meter_rent": "Meter rent",
  "field.arrears": "Arrears",
  "field.amount_within_due_date": "Pay within due date",
  "field.amount_after_due_date": "Pay after due date",
  "field.energy_mmbtu": "Energy used (MMBTU)",
  "field.gross_calorific_value": "Gross calorific value (GCV)",
  "field.gas_charges": "Gas charges",
  "field.fixed_charges": "Fixed charges",
  "field.late_payment_surcharge": "Late payment surcharge",
  "field.landlord": "Landlord",
  "field.tenant": "Tenant",
  "field.rent_amount": "Monthly rent",
  "field.rent_payment_day": "Monthly payment day",
  "field.start_date": "Start date",
  "field.end_date": "End date",
  "field.deposit": "Security deposit",
  "field.increase_clause": "Rent increase",
  "field.notice_clause": "Notice period",
  "field.renewal_clause": "Renewal terms",
  "field.bank_name": "Bank",
  "field.opening_balance": "Opening balance",
  "field.closing_balance": "Closing balance",
  "field.total_debits": "Total money out",
  "field.total_credits": "Total money in",
  "field.total_fees": "Total fees",
  "field.debit": "Payment line",
} as const;

export type MessageKey = keyof typeof en;
export type AsMessageKey = Extract<MessageKey, `document.as.${string}`>;
export type NounMessageKey = Extract<MessageKey, `document.noun.${string}`>;

const ur: Record<MessageKey, string> = {
  "nav.upload": "اپلوڈ",
  "nav.history": "تاریخ",
  "nav.main": "مرکزی نیویگیشن",
  "footer.storage": "آپ کے کاغذات آپ کے کاغذ سرور پر محفوظ رہتے ہیں۔",

  "language.open": "زبان تبدیل کریں",
  "language.title": "اپنی زبان منتخب کریں",
  "language.hint": "پوری ایپ اور اسسٹنٹ اسی زبان میں ہوں گے۔",
  "language.selected": "منتخب",
  "language.close": "بند کریں",
  "language.en.note": "بائیں سے دائیں",
  "language.ur.note": "دائیں سے بائیں، نستعلیق رسم الخط",
  "language.urLatn.note": "اردو انگریزی حروف میں",

  "home.tagline": "اپنے بل، کرایہ کے معاہدے اور بینک اسٹیٹمنٹس آسان اردو میں سمجھیں۔",
  "home.urduTagline": "اپنے کاغذات آسان اردو میں سمجھیں۔",
  "home.upload": "دستاویز اپلوڈ کریں",
  "home.sample": "نمونہ بل دیکھیں",
  "home.storageNote":
    "آپ کی فائل آپ کے کاغذ سرور پر محفوظ ہوتی ہے اور پڑھنے کے لیے اسی سرور پر مقرر کردہ اے آئی سروس کو بھیجی جاتی ہے۔",
  "home.howItWorks": "یہ کیسے کام کرتا ہے",
  "home.step1.title": "اپلوڈ",
  "home.step1.text": "دستاویز کی قسم چنیں اور فائل یا تصویر شامل کریں۔",
  "home.step2.title": "پڑھیں اور جانچیں",
  "home.step2.text": "اہم تفصیلات اردو میں دیکھیں اور اعداد و شمار کو دستاویز سے ملا کر جانچیں۔",
  "home.step3.title": "یاد دہانیاں پائیں",
  "home.step3.text": "ڈسکارڈ جوڑنے پر بل کی ادائیگی اور کرایہ کی یاد دہانیاں حاصل کریں۔",

  "type.electricity_bill": "بجلی کا بل",
  "type.gas_bill": "گیس کا بل",
  "type.rent_agreement": "کرایہ کا معاہدہ",
  "type.bank_statement": "بینک اسٹیٹمنٹ",
  "section.electricity_bill": "بجلی کے بل",
  "section.gas_bill": "گیس کے بل",
  "section.rent_agreement": "کرایہ کے معاہدے",
  "section.bank_statement": "بینک اسٹیٹمنٹس",

  "upload.type": "دستاویز کی قسم",
  "upload.drag": "دستاویز یہاں چھوڑیں",
  "upload.choose": "فائل منتخب کریں",
  "upload.photo": "تصویر لیں",
  "upload.hint": "PDF، JPG یا PNG، زیادہ سے زیادہ 10 MB",
  "upload.busy": "اپلوڈ ہو رہا ہے…",
  "upload.process": "دستاویز پڑھیں",
  "upload.processing": "دستاویز پڑھی جا رہی ہے…",
  "upload.notUploaded": "آپ کی فائل اپلوڈ نہیں ہوئی۔",
  "upload.fileTooLarge": "فائل بہت بڑی ہے (زیادہ سے زیادہ 10 MB)۔",

  "history.title": "تاریخ",
  "history.subtitle": "آپ کی اپلوڈ کردہ دستاویزات، نئی پہلے۔",
  "history.loading": "تاریخ لوڈ ہو رہی ہے…",
  "history.emptyTitle": "ابھی کوئی دستاویز نہیں",
  "history.emptyLink": "دستاویز اپلوڈ کریں",
  "history.latest": "تازہ ترین",
  "history.newestUploads": "نئی اپلوڈز",
  "history.loadMore": "مزید دکھائیں",
  "history.loadingMore": "لوڈ ہو رہا ہے…",
  "history.tryAgain": "دوبارہ کوشش کریں",
  "history.unavailable": "اس کاغذ سرور پر تاریخ دستیاب نہیں۔",
  "history.document": "دستاویز",
  "history.countOne": "{count} دستاویز",
  "history.countMany": "{count} دستاویزات",
  "history.amountPayable": "قابل ادائیگی",
  "history.monthlyRent": "ماہانہ کرایہ",
  "history.closingBalance": "آخری بیلنس",
  "history.billMonth": "بل کا مہینہ",
  "history.statement": "اسٹیٹمنٹ",
  "history.due": "آخری تاریخ",
  "history.ends": "اختتام",
  "history.uploaded": "اپلوڈ {date}",
  "history.pleaseCheck": "براہ کرم جانچیں",
  "status.processing": "پروسیس ہو رہا ہے",
  "status.ready": "تیار",
  "status.failed": "ناکام",

  "document.back": "تاریخ پر واپس",
  "document.heading": "دستاویز {id}",
  "document.reading": "آپ کی دستاویز پڑھی جا رہی ہے…",
  "document.failedAs": "یہ دستاویز {type} کے طور پر نہیں پڑھی جا سکی۔",
  "document.failed.ocr_failed": "اس فائل سے متن نہیں پڑھا جا سکا۔",
  "document.failed.ocr_timeout": "فائل پڑھنے میں بہت وقت لگا۔",
  "document.failed.duplicate": "یہ دستاویز پہلے ہی اپلوڈ ہو چکی ہے۔",
  "document.failed.paperless_error": "دستاویز محفوظ کرنے میں مسئلہ پیش آیا۔",
  "document.failed.other": "یہ دستاویز پروسیس نہیں ہو سکی۔",
  "document.unsupported": "اس قسم کی دستاویز ابھی دکھائی نہیں جا سکتی۔",
  "document.noDetails": "آپ کی دستاویز محفوظ ہے، لیکن اس میں {noun} کی تفصیلات نہیں ہیں۔",
  "document.skippedStrong": "کچھ صفحات نہیں پڑھے گئے۔",
  "document.skippedOne":
    "اس PDF کا 1 صفحہ نہیں پڑھا گیا، اس لیے رقوم غائب ہو سکتی ہیں۔ {noun} خود جانچیں۔",
  "document.skippedMany":
    "اس PDF کے {count} صفحات نہیں پڑھے گئے، اس لیے رقوم غائب ہو سکتی ہیں۔ {noun} خود جانچیں۔",
  "document.dropped": "کچھ جانچیں نہیں دکھائی جا سکیں۔ {noun} خود جانچیں۔",
  "document.noun.electricity_bill": "بل",
  "document.noun.gas_bill": "بل",
  "document.noun.rent_agreement": "معاہدے",
  "document.noun.bank_statement": "اسٹیٹمنٹ",
  "document.as.electricity_bill": "بجلی کے بل",
  "document.as.gas_bill": "گیس کے بل",
  "document.as.rent_agreement": "کرایہ کے معاہدے",
  "document.as.bank_statement": "بینک اسٹیٹمنٹ",

  "sample.strong": "نمونہ ڈیٹا۔",
  "sample.note":
    "یہ ایک فرضی بل ہے جو دکھاتا ہے کہ نتائج کیسے نظر آئیں گے۔ یہ آپ کی دستاویز نہیں ہے۔",
  "sample.alt": "نمونہ بجلی کا بل",

  "summary.aria": "دستاویز کا خلاصہ",
  "details.heading": "دستاویز کی تفصیلات",
  "value.notPrinted": "اس بل پر درج نہیں",
  "value.notRead": "نہیں پڑھا جا سکا: {reason}",
  "value.pageLabel": "صفحہ {page}:",

  "findings.heading": "غلط چارج؟ ہم نے کیا جانچا",
  "findings.status.flagged": "براہ کرم جانچیں",
  "findings.status.unsure": "جانچ نہیں ہو سکی",
  "findings.status.ok": "ٹھیک",
  "findings.confidence": "{level} اعتماد",
  "confidence.high": "زیادہ",
  "confidence.medium": "درمیانہ",
  "confidence.low": "کم",
  "findings.unsure": "یہ جانچ نہیں ہو سکی، اس لیے اسے درست تصدیق نہیں کیا گیا۔",
  "findings.missing": "{noun} سے نہیں پڑھا گیا: {fields}",
  "findings.notPrinted": "اس بل پر نہیں (0 شمار کیا گیا): {fields}",
  "findings.earlier": "پچھلا بل",
  "findings.pageLabel": "صفحہ {page}:",
  "findings.previous": "پچھلا بل: {field}",
  "other.fee_lines": "فیس کی لائنیں",
  "other.debit_lines": "ادائیگی کی لائنیں",

  "questions.title": "اس معاہدے کے بارے میں پوچھیں",
  "questions.privacy":
    "آپ کا سوال اور معاہدہ آپ کے سرور پر مقرر کردہ اے آئی سروس کو بھیجے جاتے ہیں۔",
  "questions.label": "آپ کا سوال",
  "questions.ask": "پوچھیں",
  "questions.reading": "معاہدہ پڑھا جا رہا ہے…",
  "questions.notFound": "معاہدے میں نہیں ملا۔",
  "questions.from": "معاہدے سے",
  "questions.error.409": "سوال صرف پڑھے گئے کرایہ معاہدے پر کام کرتے ہیں۔",
  "questions.error.502": "اس وقت سوال کا جواب نہیں دیا جا سکا۔ دوبارہ کوشش کریں۔",

  "urdu.heading": "اردو میں وضاحت",
  "urdu.headingRoman": "رومن اردو میں وضاحت",
  "urdu.roman": "رومن اردو",

  "error.unreachable": "کاغذ سرور تک رسائی نہیں ہو رہی۔",
  "error.network": "کنکشن نہیں ہے۔ اپنا نیٹ ورک جانچ کر دوبارہ کوشش کریں۔",
  "error.config": "سرور درست طریقے سے سیٹ اپ نہیں ہے (API ٹوکن)۔",
  "error.notFound": "یہ دستاویز نہیں ملی۔",
  "error.tooLarge": "فائل بہت بڑی ہے (زیادہ سے زیادہ 10 MB)۔",
  "error.type": "صرف PDF، JPG اور PNG فائلیں قبول ہیں۔",
  "error.storage": "دستاویز اسٹوریج دستیاب نہیں۔ بعد میں دوبارہ کوشش کریں۔",
  "error.generic": "کچھ غلط ہو گیا۔ دوبارہ کوشش کریں۔",

  "field.company": "کمپنی",
  "field.reference_number": "حوالہ نمبر",
  "field.consumer_number": "کنزیومر نمبر",
  "field.billing_month": "بل کا مہینہ",
  "field.issue_date": "جاری ہونے کی تاریخ",
  "field.due_date": "آخری تاریخ",
  "field.units": "یونٹس (kWh)",
  "field.previous_reading": "پچھلی ریڈنگ",
  "field.present_reading": "موجودہ ریڈنگ",
  "field.energy_charges": "توانائی کے چارجز",
  "field.fpa": "ایندھن قیمت ایڈجسٹمنٹ",
  "field.gst": "جی ایس ٹی",
  "field.electricity_duty": "بجلی ڈیوٹی",
  "field.tv_fee": "ٹی وی فیس",
  "field.meter_rent": "میٹر کرایہ",
  "field.arrears": "بقایا جات",
  "field.amount_within_due_date": "آخری تاریخ تک ادائیگی",
  "field.amount_after_due_date": "آخری تاریخ کے بعد ادائیگی",
  "field.energy_mmbtu": "استعمال شدہ توانائی (MMBTU)",
  "field.gross_calorific_value": "مجموعی حرارتی قیمت (GCV)",
  "field.gas_charges": "گیس کے چارجز",
  "field.fixed_charges": "مقررہ چارجز",
  "field.late_payment_surcharge": "تاخیر ادائیگی سرچارج",
  "field.landlord": "مالک مکان",
  "field.tenant": "کرایہ دار",
  "field.rent_amount": "ماہانہ کرایہ",
  "field.rent_payment_day": "ماہانہ ادائیگی کا دن",
  "field.start_date": "آغاز کی تاریخ",
  "field.end_date": "اختتام کی تاریخ",
  "field.deposit": "سکیورٹی ڈپازٹ",
  "field.increase_clause": "کرایہ میں اضافہ",
  "field.notice_clause": "نوٹس کی مدت",
  "field.renewal_clause": "تجدید کی شرائط",
  "field.bank_name": "بینک",
  "field.opening_balance": "ابتدائی بیلنس",
  "field.closing_balance": "آخری بیلنس",
  "field.total_debits": "کل اخراجات",
  "field.total_credits": "کل آمدنی",
  "field.total_fees": "کل فیس",
  "field.debit": "ادائیگی کی لائن",
};

const urLatn: Record<MessageKey, string> = {
  "nav.upload": "Upload",
  "nav.history": "History",
  "nav.main": "Main navigation",
  "footer.storage": "Aap ke kaghazat aap ke Kaghaz server par mehfooz rehte hain.",

  "language.open": "Zaban tabdeel karein",
  "language.title": "Apni zaban muntakhib karein",
  "language.hint": "Poori app aur assistant isi zaban mein honge.",
  "language.selected": "Muntakhib",
  "language.close": "Band karein",
  "language.en.note": "Baayein se daayein",
  "language.ur.note": "Daayein se baayein, Nastaliq rasm-ul-khat",
  "language.urLatn.note": "Urdu angrezi haroof mein",

  "home.tagline": "Apne bill, kiraya ke muahide aur bank statements aasan Urdu mein samjhein.",
  "home.urduTagline": "Apne kaghazat aasan Urdu mein samjhein.",
  "home.upload": "Dastaveez upload karein",
  "home.sample": "Namoona bill dekhein",
  "home.storageNote":
    "Aap ki file aap ke Kaghaz server par mehfooz hoti hai aur parhne ke liye usi server par set AI service ko bheji jati hai.",
  "home.howItWorks": "Yeh kaise kaam karta hai",
  "home.step1.title": "Upload",
  "home.step1.text": "Dastaveez ki qism chunein aur file ya tasveer shamil karein.",
  "home.step2.title": "Parhein aur janchein",
  "home.step2.text": "Ahem tafseelat Urdu mein dekhein aur adaad ko dastaveez se mila kar janchein.",
  "home.step3.title": "Yaad-dehaniyan payein",
  "home.step3.text": "Discord jorne par bill ki adaigi aur kiraya ki yaad-dehaniyan hasil karein.",

  "type.electricity_bill": "Bijli ka bill",
  "type.gas_bill": "Gas ka bill",
  "type.rent_agreement": "Kiraya ka muahida",
  "type.bank_statement": "Bank statement",
  "section.electricity_bill": "Bijli ke bill",
  "section.gas_bill": "Gas ke bill",
  "section.rent_agreement": "Kiraya ke muahide",
  "section.bank_statement": "Bank statements",

  "upload.type": "Dastaveez ki qism",
  "upload.drag": "Dastaveez yahan chhorein",
  "upload.choose": "File muntakhib karein",
  "upload.photo": "Tasveer lein",
  "upload.hint": "PDF, JPG ya PNG, zyada se zyada 10 MB",
  "upload.busy": "Upload ho raha hai…",
  "upload.process": "Dastavez parhein",
  "upload.processing": "Dastavez parhi ja rahi hai…",
  "upload.notUploaded": "Aap ki file upload nahi hui.",
  "upload.fileTooLarge": "File bohat bari hai (zyada se zyada 10 MB).",

  "history.title": "History",
  "history.subtitle": "Aap ki upload karda dastaveezat, nai pehle.",
  "history.loading": "History load ho rahi hai…",
  "history.emptyTitle": "Abhi koi dastaveez nahi",
  "history.emptyLink": "Dastaveez upload karein",
  "history.latest": "Taaza tareen",
  "history.newestUploads": "Nai uploads",
  "history.loadMore": "Mazeed dikhayein",
  "history.loadingMore": "Load ho raha hai…",
  "history.tryAgain": "Dobara koshish karein",
  "history.unavailable": "Is Kaghaz server par History dastiyab nahi.",
  "history.document": "Dastaveez",
  "history.countOne": "{count} dastaveez",
  "history.countMany": "{count} dastaveezat",
  "history.amountPayable": "Qabil adaigi",
  "history.monthlyRent": "Mahana kiraya",
  "history.closingBalance": "Aakhri balance",
  "history.billMonth": "Bill ka mahina",
  "history.statement": "Statement",
  "history.due": "Aakhri tareekh",
  "history.ends": "Ikhtitam",
  "history.uploaded": "Upload {date}",
  "history.pleaseCheck": "Barah-e-karam janchein",
  "status.processing": "Process ho raha hai",
  "status.ready": "Tayyar",
  "status.failed": "Nakaam",

  "document.back": "History par wapas",
  "document.heading": "Dastaveez {id}",
  "document.reading": "Aap ki dastaveez parhi ja rahi hai…",
  "document.failedAs": "Yeh dastaveez {type} ke tor par nahi parhi ja saki.",
  "document.failed.ocr_failed": "Is file se matn nahi parha ja saka.",
  "document.failed.ocr_timeout": "File parhne mein bohat waqt laga.",
  "document.failed.duplicate": "Yeh dastaveez pehle hi upload ho chuki hai.",
  "document.failed.paperless_error": "Dastaveez mehfooz karne mein masla pesh aaya.",
  "document.failed.other": "Yeh dastaveez process nahi ho saki.",
  "document.unsupported": "Is qism ki dastaveez abhi dikhai nahi ja sakti.",
  "document.noDetails": "Aap ki dastaveez mehfooz hai, lekin is mein {noun} ki tafseelat nahi hain.",
  "document.skippedStrong": "Kuch safhat nahi parhe gaye.",
  "document.skippedOne":
    "Is PDF ka 1 safha nahi parha gaya, is liye raqmein ghayab ho sakti hain. {noun} khud janchein.",
  "document.skippedMany":
    "Is PDF ke {count} safhat nahi parhe gaye, is liye raqmein ghayab ho sakti hain. {noun} khud janchein.",
  "document.dropped": "Kuch jaanchein nahi dikhai ja sakin. {noun} khud janchein.",
  "document.noun.electricity_bill": "bill",
  "document.noun.gas_bill": "bill",
  "document.noun.rent_agreement": "muahide",
  "document.noun.bank_statement": "statement",
  "document.as.electricity_bill": "bijli ke bill",
  "document.as.gas_bill": "gas ke bill",
  "document.as.rent_agreement": "kiraya ke muahide",
  "document.as.bank_statement": "bank statement",

  "sample.strong": "Namoona data.",
  "sample.note":
    "Yeh ek farzi bill hai jo dikhata hai ke nataij kaise nazar aayenge. Yeh aap ki dastaveez nahi hai.",
  "sample.alt": "Namoona bijli ka bill",

  "summary.aria": "Dastaveez ka khulasa",
  "details.heading": "Dastaveez ki tafseelat",
  "value.notPrinted": "Is bill par nahi",
  "value.notRead": "Nahi parha ja saka: {reason}",
  "value.pageLabel": "Safha {page}:",

  "findings.heading": "Ghalat charge? Hum ne kya jancha",
  "findings.status.flagged": "Barah-e-karam janchein",
  "findings.status.unsure": "Janch nahi ho saki",
  "findings.status.ok": "Theek",
  "findings.confidence": "{level} aitmaad",
  "confidence.high": "zyada",
  "confidence.medium": "darmiyana",
  "confidence.low": "kam",
  "findings.unsure": "Yeh janch nahi ho saki, is liye ise durust tasdeeq nahi kiya gaya.",
  "findings.missing": "{noun} se nahi parha gaya: {fields}",
  "findings.notPrinted": "Is bill par nahi (0 shumar kiya gaya): {fields}",
  "findings.earlier": "Pichla bill",
  "findings.pageLabel": "safha {page}:",
  "findings.previous": "Pichla bill: {field}",
  "other.fee_lines": "Fees ki lines",
  "other.debit_lines": "Adaigi ki lines",

  "questions.title": "Is muahide ke bare mein poochein",
  "questions.privacy":
    "Aap ka sawal aur muahida aap ke server par set AI service ko bheje jate hain.",
  "questions.label": "Aap ka sawal",
  "questions.ask": "Poochein",
  "questions.reading": "Muahida parha ja raha hai…",
  "questions.notFound": "Muahide mein nahi mila.",
  "questions.from": "Muahide se",
  "questions.error.409": "Sawal sirf parhe gaye kiraya muahide par kaam karte hain.",
  "questions.error.502": "Is waqt sawal ka jawab nahi diya ja saka. Dobara koshish karein.",

  "urdu.heading": "Urdu mein wazahat",
  "urdu.headingRoman": "Roman Urdu mein wazahat",
  "urdu.roman": "Roman Urdu",

  "error.unreachable": "Kaghaz server tak rasai nahi ho rahi.",
  "error.network": "Connection nahi hai. Apna network janch kar dobara koshish karein.",
  "error.config": "Server durust tareeqe se set up nahi hai (API token).",
  "error.notFound": "Yeh dastaveez nahi mili.",
  "error.tooLarge": "File bohat bari hai (zyada se zyada 10 MB).",
  "error.type": "Sirf PDF, JPG aur PNG files qabool hain.",
  "error.storage": "Dastaveez storage dastiyab nahi. Baad mein dobara koshish karein.",
  "error.generic": "Kuch ghalat ho gaya. Dobara koshish karein.",

  "field.company": "Company",
  "field.reference_number": "Reference number",
  "field.consumer_number": "Consumer number",
  "field.billing_month": "Billing month",
  "field.issue_date": "Issue date",
  "field.due_date": "Due date",
  "field.units": "Units (kWh)",
  "field.previous_reading": "Previous reading",
  "field.present_reading": "Present reading",
  "field.energy_charges": "Energy charges",
  "field.fpa": "Fuel price adjustment",
  "field.gst": "GST",
  "field.electricity_duty": "Electricity duty",
  "field.tv_fee": "TV fee",
  "field.meter_rent": "Meter rent",
  "field.arrears": "Arrears",
  "field.amount_within_due_date": "Due date tak adaigi",
  "field.amount_after_due_date": "Due date ke baad adaigi",
  "field.energy_mmbtu": "Energy used (MMBTU)",
  "field.gross_calorific_value": "Gross calorific value (GCV)",
  "field.gas_charges": "Gas charges",
  "field.fixed_charges": "Fixed charges",
  "field.late_payment_surcharge": "Late payment surcharge",
  "field.landlord": "Malik-e-makan",
  "field.tenant": "Kiraya dar",
  "field.rent_amount": "Mahana kiraya",
  "field.rent_payment_day": "Mahana adaigi ka din",
  "field.start_date": "Aaghaz ki tareekh",
  "field.end_date": "Ikhtitam ki tareekh",
  "field.deposit": "Security deposit",
  "field.increase_clause": "Kiraya mein izafa",
  "field.notice_clause": "Notice ki muddat",
  "field.renewal_clause": "Tajdeed ki sharaait",
  "field.bank_name": "Bank",
  "field.opening_balance": "Ibtidai balance",
  "field.closing_balance": "Aakhri balance",
  "field.total_debits": "Kul akhrajat",
  "field.total_credits": "Kul aamadni",
  "field.total_fees": "Kul fees",
  "field.debit": "Adaigi ki line",
};

export const MESSAGES: Record<Locale, Record<MessageKey, string>> = {
  en,
  ur,
  "ur-Latn": urLatn,
};

/** Replace `{name}` placeholders. Unknown placeholders are left untouched. */
export function t(
  locale: Locale,
  key: MessageKey,
  values: Record<string, string | number> = {},
): string {
  const template = MESSAGES[locale][key];
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    Object.hasOwn(values, name) ? String(values[name]) : match,
  );
}

/** The label for a document type, e.g. for a type card or a section heading. */
export function typeLabel(locale: Locale, type: string): string {
  return Object.hasOwn(MESSAGES[locale], `type.${type}`)
    ? t(locale, `type.${type}` as MessageKey)
    : t(locale, "history.document");
}

/** A plural section heading: "Gas bills" / "گیس کے بل". */
export function sectionLabel(locale: Locale, type: string): string {
  return Object.hasOwn(MESSAGES[locale], `section.${type}`)
    ? t(locale, `section.${type}` as MessageKey)
    : typeLabel(locale, type);
}

/** The noun used inside sentences: "bill", "agreement", "statement". */
export function typeNoun(locale: Locale, type: string): string {
  return Object.hasOwn(MESSAGES[locale], `document.noun.${type}`)
    ? t(locale, `document.noun.${type}` as MessageKey)
    : typeLabel(locale, type);
}

/** "an electricity bill", for "could not be read as …". */
export function typeAs(locale: Locale, type: string): string {
  return Object.hasOwn(MESSAGES[locale], `document.as.${type}`)
    ? t(locale, `document.as.${type}` as MessageKey)
    : typeLabel(locale, type);
}

/** A bill field label, falling back to the raw API name if it is new. */
export function fieldLabel(locale: Locale, name: string): string {
  return Object.hasOwn(MESSAGES[locale], `field.${name}`)
    ? t(locale, `field.${name}` as MessageKey)
    : name;
}
