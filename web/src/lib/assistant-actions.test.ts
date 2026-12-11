import { expect, it } from "vitest";
import { assistantAction } from "./assistant-actions";

it.each([
  ["Show me History", { kind: "history" }],
  ["mujhe history dekhao", { kind: "history" }],
  ["مجھے ہسٹری دکھاؤ", { kind: "history" }],
  ["Upload an electricity bill", { kind: "upload", type: "electricity_bill" }],
  ["Upload gas bill", { kind: "upload", type: "gas_bill" }],
  ["Open the sample bill", { kind: "sample" }],
  ["Open latest document", { kind: "latest" }],
  ["دستاویز نمبر ۱۲ کھولو", { kind: "document", id: "12" }],
  ["Switch to Roman Urdu", { kind: "language", locale: "ur-Latn" }],
  ["What can you do?", { kind: "help" }],
])("handles the app command %s", (question, expected) => {
  expect(assistantAction(question)).toEqual(expected);
});

it.each([
  "What is my bank balance?",
  "Show the due date on my latest electricity bill",
  "Open https://example.test/",
  "What language should a bank statement use?",
])("does not treat %s as an app command", (question) => {
  expect(assistantAction(question)).toBeNull();
});
