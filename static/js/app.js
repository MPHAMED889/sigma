(() => {
  const state = { lang: I18N.getLang(), dark: localStorage.getItem("sigma_theme") === "dark", connected: false, updates: [], messages: [], sendingChat: false, submittingUpdate: false };
  const esc = (s = "") => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#039;");
  const replyText = (d) => typeof d === "string" ? d : (d?.reply || d?.response || d?.answer || d?.message || JSON.stringify(d, null, 2));
  function render() {
    I18N.apply(state.lang);
    document.documentElement.classList.toggle("dark", state.dark);
    localStorage.setItem("sigma_theme", state.dark ? "dark" : "light");
    const root = document.getElementById("app") || document.body;
    root.innerHTML = `
      <div class="min-h-screen p-3 sm:p-6 max-w-6xl mx-auto space-y-5">
        <header class="sigma-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div class="flex items-center gap-2.5 flex-wrap">
              <h1 class="text-xl sm:text-2xl font-extrabold">${esc(I18N.t("brandTitle"))}</h1>
              <span class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full border ${state.connected ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-rose-50 text-rose-700 border-rose-200"}">
                <span class="w-2 h-2 rounded-full ${state.connected ? "bg-emerald-500" : "bg-rose-500"}"></span>
                ${esc(state.connected ? I18N.t("connected") : I18N.t("disconnected"))}
              </span>
            </div>
            <p class="text-xs sm:text-sm opacity-75 mt-1">${esc(I18N.t("brandSubtitle"))}</p>
          </div>
          <div class="flex items-center gap-2">
            <button id="theme-toggle" type="button" class="px-3 py-2 rounded-xl text-xs font-bold border border-slate-300 dark:border-slate-700">${esc(state.dark ? I18N.t("themeLight") : I18N.t("themeDark"))}</button>
            <button id="lang-toggle" type="button" class="px-3 py-2 rounded-xl text-xs font-bold bg-slate-900 text-white dark:bg-white dark:text-slate-900">${esc(I18N.t("langBtn"))}</button>
          </div>
        </header>
        <main class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <section class="lg:col-span-7 sigma-card p-4 sm:p-5 flex flex-col h-[500px]">
            <h2 class="text-base sm:text-lg font-bold mb-3">${esc(I18N.t("chatHeading"))}</h2>
            <div id="chat-box" class="flex-1 overflow-y-auto sigma-scroll space-y-3 mb-3">
              ${state.messages.length === 0 ? `<div class="text-center text-sm opacity-70 py-10">${esc(I18N.t("emptyChat"))}</div>` : state.messages.map((m) => `<div class="flex ${m.role === "user" ? "justify-start" : "justify-end"}"><div class="max-w-[85%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${m.role === "user" ? "bg-teal-600 text-white" : "bg-slate-100 dark:bg-slate-800"}">${esc(m.text)}</div></div>`).join("")}
              ${state.sendingChat ? `<div class="text-xs opacity-75">${esc(I18N.t("thinking"))}</div>` : ""}
            </div>
            <form id="chat-form" class="flex gap-2">
              <input id="chat-input" type="text" class="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2.5 text-sm" placeholder="${esc(I18N.t("chatPlaceholder"))}" ${state.sendingChat ? "disabled" : ""} />
              <button type="submit" class="sigma-btn-primary text-sm" ${state.sendingChat ? "disabled" : ""}>${esc(I18N.t("sendBtn"))}</button>
            </form>
          </section>
          <section class="lg:col-span-5 sigma-card p-4 sm:p-5 space-y-4">
            <div class="flex items-center justify-between">
              <h2 class="text-base sm:text-lg font-bold">${esc(I18N.t("updatesHeading"))}</h2>
              <button id="refresh-updates" type="button" class="text-xs font-bold text-teal-700 dark:text-teal-400">${esc(I18N.t("refreshBtn"))}</button>
            </div>
            <form id="update-form" class="space-y-2.5 pb-4 border-b border-slate-200 dark:border-slate-800">
              <input id="upd-title" type="text" class="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm" placeholder="${esc(I18N.t("titlePlaceholder"))}" />
              <div class="grid grid-cols-2 gap-2">
                <input id="upd-course" type="text" class="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm" placeholder="${esc(I18N.t("coursePlaceholder"))}" />
                <select id="upd-category" class="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm">
                  <option value="announcement">${esc(I18N.t("catAnnouncement"))}</option>
                  <option value="schedule">${esc(I18N.t("catSchedule"))}</option>
                  <option value="exam">${esc(I18N.t("catExam"))}</option>
                  <option value="resource">${esc(I18N.t("catResource"))}</option>
                </select>
              </div>
              <textarea id="upd-body" rows="2" class="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm" placeholder="${esc(I18N.t("bodyPlaceholder"))}"></textarea>
              <button type="submit" class="sigma-btn-primary w-full text-sm" ${state.submittingUpdate ? "disabled" : ""}>${esc(state.submittingUpdate ? I18N.t("publishing") : I18N.t("publishBtn"))}</button>
            </form>
            <div id="updates-list" class="max-h-[240px] overflow-y-auto sigma-scroll space-y-2.5">
              ${state.updates.length === 0 ? `<div class="text-center text-sm opacity-70 py-8">${esc(I18N.t("noUpdates"))}</div>` : state.updates.map((u) => `<article class="p-3 rounded-xl border border-slate-200 dark:border-slate-700 space-y-1"><div class="flex items-center justify-between gap-2"><h3 class="font-bold text-sm">${esc(u.title || "")}</h3><span class="text-xs px-2 py-0.5 rounded-full bg-teal-600/15 text-teal-700 dark:text-teal-300">${esc(u.category || "announcement")}</span></div>${u.course ? `<div class="text-xs text-teal-700 dark:text-teal-400">${esc(u.course)}</div>` : ""}<p class="text-xs opacity-85 whitespace-pre-wrap">${esc(u.body || u.content || "")}</p></article>`).join("")}
            </div>
          </section>
        </main>
      </div>`;
    document.getElementById("lang-toggle")?.addEventListener("click", () => { state.lang = state.lang === "ar" ? "en" : "ar"; render(); });
    document.getElementById("theme-toggle")?.addEventListener("click", () => { state.dark = !state.dark; render(); });
    document.getElementById("refresh-updates")?.addEventListener("click", () => loadUpdates());
    document.getElementById("chat-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = (document.getElementById("chat-input")?.value || "").trim();
      if (!q) return alert(I18N.t("errorQuestion"));
      state.messages.push({ role: "user", text: q });
      state.sendingChat = true; render();
      try { const res = await apiService.sendChatMessage(q, state.messages.slice(-8), state.lang); state.connected = true; state.messages.push({ role: "assistant", text: replyText(res) }); }
      catch (err) { state.messages.push({ role: "assistant", text: `${I18N.t("errorNetwork")} (${err.message})` }); }
      finally { state.sendingChat = false; render(); }
    });
    document.getElementById("update-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = (document.getElementById("upd-title")?.value || "").trim();
      const course = (document.getElementById("upd-course")?.value || "").trim();
      const category = document.getElementById("upd-category")?.value || "announcement";
      const body = (document.getElementById("upd-body")?.value || "").trim();
      if (!title || !body) return alert(I18N.t("errorEmpty"));
      state.submittingUpdate = true; render();
      try { await apiService.createUpdate({ title, course, category, body }); state.connected = true; await loadUpdates(); }
      catch (err) { alert(`${I18N.t("errorNetwork")} ${err.message}`); }
      finally { state.submittingUpdate = false; render(); }
    });
    const box = document.getElementById("chat-box"); if (box) box.scrollTop = box.scrollHeight;
  }
  async function loadUpdates() { try { state.updates = await apiService.listUpdates(); state.connected = true; } catch {} render(); }
  async function init() { render(); try { await apiService.checkHealth(); state.connected = true; } catch { state.connected = false; } await loadUpdates(); }
  document.addEventListener("DOMContentLoaded", init);
})();
