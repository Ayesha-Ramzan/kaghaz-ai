import type { Locale } from "./i18n";

type AssistantCopy = Record<
  "title" | "close" | "document" | "choose" | "more" | "loading" | "empty" |
  "message" | "voice" | "question" | "send" | "thinking" | "notFound" | "failed" |
  "mic" | "stopMic" | "listen" | "stopAudio" | "voiceError" | "audioError" |
  "sources" | "privacy" | "voicePrivacy",
  string
>;

export const assistantCopy: Record<Locale, AssistantCopy> = {
  en: {
    title: "Kaghaz Assistant", close: "Close assistant", document: "Document",
    choose: "Choose a document", more: "Load older documents", loading: "Loading documents…",
    empty: "Upload a document and wait until it is ready to ask a question.",
    message: "Message", voice: "Voice", question: "Your question", send: "Send",
    thinking: "Reading your document…", notFound: "I could not find that in this document.",
    failed: "This document could not be searched. Try again or choose another document.",
    mic: "Start microphone", stopMic: "Stop microphone", listen: "Read aloud", stopAudio: "Stop audio",
    voiceError: "Microphone unavailable. You can type your question.",
    audioError: "Audio is unavailable for this language on this device.", sources: "From the document",
    privacy: "Gemini uses your question and the selected document’s text to answer.",
    voicePrivacy: "Your browser may use a speech service. Review the transcript before sending.",
  },
  ur: {
    title: "کاغذ اسسٹنٹ", close: "اسسٹنٹ بند کریں", document: "دستاویز",
    choose: "دستاویز منتخب کریں", more: "پرانی دستاویزات دکھائیں", loading: "دستاویزات لوڈ ہو رہی ہیں…",
    empty: "سوال پوچھنے سے پہلے دستاویز اپلوڈ کریں اور اس کے تیار ہونے کا انتظار کریں۔",
    message: "پیغام", voice: "آواز", question: "آپ کا سوال", send: "بھیجیں",
    thinking: "آپ کی دستاویز پڑھی جا رہی ہے…", notFound: "یہ بات اس دستاویز میں نہیں ملی۔",
    failed: "دستاویز میں تلاش نہیں ہو سکی۔ دوبارہ کوشش کریں یا دوسری دستاویز منتخب کریں۔",
    mic: "مائیک شروع کریں", stopMic: "مائیک بند کریں", listen: "جواب سنیں", stopAudio: "آواز بند کریں",
    voiceError: "مائیک دستیاب نہیں۔ آپ سوال لکھ سکتے ہیں۔",
    audioError: "اس آلے پر اس زبان کی آواز دستیاب نہیں۔", sources: "دستاویز سے اقتباس",
    privacy: "جیمنائی جواب کے لیے آپ کا سوال اور منتخب دستاویز کا متن استعمال کرتا ہے۔",
    voicePrivacy: "آپ کا براؤزر آواز کی سروس استعمال کر سکتا ہے۔ بھیجنے سے پہلے لکھا ہوا سوال دیکھ لیں۔",
  },
  "ur-Latn": {
    title: "Kaghaz Assistant", close: "Assistant band karein", document: "Dastavez",
    choose: "Dastavez chunein", more: "Purani dastavezein dekhein", loading: "Dastavezein load ho rahi hain…",
    empty: "Sawal poochne se pehle dastavez upload karein aur uske tayyar hone ka intezar karein.",
    message: "Paigham", voice: "Awaaz", question: "Aap ka sawal", send: "Bhejein",
    thinking: "Aap ki dastavez parhi ja rahi hai…", notFound: "Yeh baat is dastavez mein nahi mili.",
    failed: "Dastavez mein talash nahi ho saki. Dobara koshish karein ya doosri dastavez chunein.",
    mic: "Mic shuru karein", stopMic: "Mic band karein", listen: "Jawab sunein", stopAudio: "Awaaz band karein",
    voiceError: "Mic dastiyab nahi. Aap sawal likh sakte hain.",
    audioError: "Is device par is zaban ki awaaz dastiyab nahi.", sources: "Dastavez se",
    privacy: "Gemini jawab ke liye aap ka sawal aur chuni hui dastavez ka text use karta hai.",
    voicePrivacy: "Browser awaaz ki service use kar sakta hai. Bhejne se pehle likha hua sawal dekh lein.",
  },
};
