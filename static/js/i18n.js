const I18N = (() => {
  const dict = {
    ar: {
      brandTitle: "سيجما — مساعدك الجامعي",
      brandSubtitle: "منصة التحديثات الأكاديمية والمساعد الذكي للطلاب",
      connected: "متصل بالخادم",
      disconnected: "غير متصل بالخادم",
      langBtn: "English",
      themeLight: "نهاري",
      themeDark: "ليلي",
      chatHeading: "اسأل سيجما الأكاديمي",
      chatPlaceholder: "اكتب سؤالك عن المحاضرات، الجداول، أو المواد...",
      sendBtn: "إرسال",
      thinking: "سيجما يكتب الرد...",
      emptyChat: "ابدأ بسؤال سيجما عن أي مقرر أو تنبيه جامعي.",
      updatesHeading: "التحديثات والتنبيهات الجامعية",
      addUpdateTitle: "إضافة تحديث جديد",
      titlePlaceholder: "عنوان التحديث",
      coursePlaceholder: "المادة أو القسم",
      categoryLabel: "النوع",
      catAnnouncement: "إعلان",
      catSchedule: "جدول",
      catExam: "امتحان",
      catResource: "ملف/مصدر",
      bodyPlaceholder: "تفاصيل التحديث...",
      publishBtn: "نشر التحديث",
      publishing: "جاري النشر...",
      noUpdates: "لا توجد تحديثات منشورة حتى الآن.",
      refreshBtn: "تحديث القائمة",
      errorNetwork: "تعذر الاتصال بالخادم.",
      errorEmpty: "من فضلك اكتب العنوان والمحتوى.",
      errorQuestion: "من فضلك اكتب سؤالك أولاً."
    },
    en: {
      brandTitle: "Sigma — University Assistant",
      brandSubtitle: "Academic updates hub & smart student assistant",
      connected: "Server Connected",
      disconnected: "Server Disconnected",
      langBtn: "العربية",
      themeLight: "Light",
      themeDark: "Dark",
      chatHeading: "Ask Sigma Assistant",
      chatPlaceholder: "Ask about lectures, schedules, courses, or announcements...",
      sendBtn: "Send",
      thinking: "Sigma is thinking...",
      emptyChat: "Ask Sigma a question about your courses or campus updates.",
      updatesHeading: "Academic Updates & Notices",
      addUpdateTitle: "Post a New Update",
      titlePlaceholder: "Update title",
      coursePlaceholder: "Course or track",
      categoryLabel: "Category",
      catAnnouncement: "Announcement",
      catSchedule: "Schedule",
      catExam: "Exam",
      catResource: "Resource",
      bodyPlaceholder: "Write the update details...",
      publishBtn: "Publish Update",
      publishing: "Publishing...",
      noUpdates: "No academic updates posted yet.",
      refreshBtn: "Refresh",
      errorNetwork: "Could not reach the server.",
      errorEmpty: "Please fill in both title and details.",
      errorQuestion: "Please enter a question first."
    }
  };

  let currentLang = localStorage.getItem("sigma_lang") || "ar";

  function getLang() {
    return currentLang;
  }

  function t(key) {
    return (dict[currentLang] && dict[currentLang][key]) || dict.ar[key] || key;
  }

  function apply(lang) {
    currentLang = lang === "en" ? "en" : "ar";
    localStorage.setItem("sigma_lang", currentLang);
    document.documentElement.lang = currentLang;
    document.documentElement.dir = currentLang === "ar" ? "rtl" : "ltr";
    document.title = t("brandTitle");
  }

  return { getLang, t, apply };
})();
