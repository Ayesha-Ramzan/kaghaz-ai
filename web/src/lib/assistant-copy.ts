import type { Locale } from "./i18n";

type AssistantCopy = Record<
  "title" | "launcher" | "close" | "document" | "choose" | "more" | "loading" | "empty" |
  "message" | "voice" | "question" | "send" | "thinking" | "notFound" | "failed" |
  "startCall" | "endCall" | "calling" | "listening" | "speaking" | "voiceError" | "audioError" | "storageError" |
  "sources" | "privacy" | "voicePrivacy" | "you" | "remember" | "clear" | "placeholder",
  string
>;

export const assistantCopy: Record<Locale, AssistantCopy> = {
  en: {
    title: "Kaghaz Assistant", launcher: "Ask assistant", close: "Close assistant", document: "Document",
    choose: "Choose a document", more: "Load older documents", loading: "Loading documents…",
    empty: "Upload a document and wait until it is ready to ask a question.",
    message: "Messages", voice: "Calls", question: "Your question", send: "Send",
    thinking: "Reading your document…", notFound: "I could not find that in this document.",
    failed: "This document could not be searched. Try again or choose another document.",
    startCall: "Start call", endCall: "End call", calling: "Talk about this document",
    listening: "Listening…", speaking: "Assistant is speaking…",
    voiceError: "Microphone unavailable. You can type your question.",
    audioError: "Audio is unavailable for this language on this device.", storageError: "This browser could not change your saved conversation.", sources: "From the document",
    privacy: "Gemini uses your question and the selected document’s text to answer.",
    voicePrivacy: "Your browser may use a speech service. Kaghaz sends the transcript to Gemini and does not save audio.",
    you: "You", remember: "Remember on this device", clear: "Clear history", placeholder: "Type your question…",
  },
  ur: {
    title: "کاغذ اسسٹنٹ", launcher: "اسسٹنٹ سے پوچھیں", close: "اسسٹنٹ بند کریں", document: "دستاویز",
    choose: "دستاویز منتخب کریں", more: "پرانی دستاویزات دکھائیں", loading: "دستاویزات لوڈ ہو رہی ہیں…",
    empty: "سوال پوچھنے سے پہلے دستاویز اپلوڈ کریں اور اس کے تیار ہونے کا انتظار کریں۔",
    message: "پیغامات", voice: "کالز", question: "آپ کا سوال", send: "بھیجیں",
    thinking: "آپ کی دستاویز پڑھی جا رہی ہے…", notFound: "یہ بات اس دستاویز میں نہیں ملی۔",
    failed: "دستاویز میں تلاش نہیں ہو سکی۔ دوبارہ کوشش کریں یا دوسری دستاویز منتخب کریں۔",
    startCall: "کال شروع کریں", endCall: "کال بند کریں", calling: "اس دستاویز کے بارے میں بات کریں",
    listening: "آپ کی بات سن رہے ہیں…", speaking: "اسسٹنٹ جواب دے رہا ہے…",
    voiceError: "مائیک دستیاب نہیں۔ آپ سوال لکھ سکتے ہیں۔",
    audioError: "اس آلے پر اس زبان کی آواز دستیاب نہیں۔", storageError: "براؤزر گفتگو محفوظ نہیں کر سکا۔", sources: "دستاویز سے اقتباس",
    privacy: "جیمنائی جواب کے لیے آپ کا سوال اور منتخب دستاویز کا متن استعمال کرتا ہے۔",
    voicePrivacy: "براؤزر آواز کی سروس استعمال کر سکتا ہے۔ کاغذ لکھا ہوا سوال جیمنائی کو بھیجتا ہے اور آڈیو محفوظ نہیں کرتا۔",
    you: "آپ", remember: "اس آلے پر گفتگو محفوظ کریں", clear: "گفتگو صاف کریں", placeholder: "اپنا سوال لکھیں…",
  },
  "ur-Latn": {
    title: "Kaghaz Assistant", launcher: "Assistant se poochein", close: "Assistant band karein", document: "Dastavez",
    choose: "Dastavez chunein", more: "Purani dastavezein dekhein", loading: "Dastavezein load ho rahi hain…",
    empty: "Sawal poochne se pehle dastavez upload karein aur uske tayyar hone ka intezar karein.",
    message: "Paigham", voice: "Calls", question: "Aap ka sawal", send: "Bhejein",
    thinking: "Aap ki dastavez parhi ja rahi hai…", notFound: "Yeh baat is dastavez mein nahi mili.",
    failed: "Dastavez mein talash nahi ho saki. Dobara koshish karein ya doosri dastavez chunein.",
    startCall: "Call shuru karein", endCall: "Call band karein", calling: "Is dastavez ke baare mein baat karein",
    listening: "Aap ki baat sun rahe hain…", speaking: "Assistant jawab de raha hai…",
    voiceError: "Mic dastiyab nahi. Aap sawal likh sakte hain.",
    audioError: "Is device par is zaban ki awaaz dastiyab nahi.", storageError: "Browser guftagu save nahi kar saka.", sources: "Dastavez se",
    privacy: "Gemini jawab ke liye aap ka sawal aur chuni hui dastavez ka text use karta hai.",
    voicePrivacy: "Browser awaaz ki service use kar sakta hai. Kaghaz likha hua sawal Gemini ko bhejta hai aur audio save nahi karta.",
    you: "Aap", remember: "Is device par guftagu save karein", clear: "History saaf karein", placeholder: "Apna sawal likhein…",
  },
};
