const apiService = (() => {
  const apiBase = (document.getElementById("app")?.dataset.apiBase || "").replace(/\/$/, "");
  async function request(path, options = {}) {
    const url = `${apiBase}${path}`;
    const response = await fetch(url, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await response.json() : await response.text();
    if (!response.ok) throw new Error((typeof data === "object" && data && (data.detail || data.message)) || `HTTP ${response.status}`);
    return data;
  }
  return {
    checkHealth: () => request("/api/health", { method: "GET" }),
    listUpdates: async () => {
      const data = await request("/api/updates", { method: "GET" });
      return Array.isArray(data) ? data : (data?.updates || data?.data || []);
    },
    createUpdate: (payload) => request("/api/updates", { method: "POST", body: JSON.stringify(payload) }),
    sendChatMessage: (message, history = [], lang = "ar") => request("/api/chat", { method: "POST", body: JSON.stringify({ message, history, lang }) })
  };
})();
