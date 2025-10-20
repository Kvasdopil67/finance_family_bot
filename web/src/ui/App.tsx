import React, { useEffect, useMemo, useState } from "react";
import Reports from "./Reports";
import Families from "./Families";
import Goals from "./Goals";

declare global {
  interface Window { Telegram?: any; }
}

type JwtResponse = { access_token: string };
const API_BASE = import.meta.env.VITE_API_BASE || "/api";

type Screen = "home" | "reports" | "family" | "goals";
type TxType = "I" | "E";
type RecentNote = string;

export default function App() {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [msg, setMsg] = useState<string>("");
  const [screen, setScreen] = useState<Screen>("home");

  // Composer (форма добавления операции)
  const [composeOpen, setComposeOpen] = useState(false);
  const [composeType, setComposeType] = useState<TxType>("E");
  const [composeAmount, setComposeAmount] = useState<string>("");
  const [composeNote, setComposeNote] = useState<string>("");
  const [composeCategoryId, setComposeCategoryId] = useState<number | null>(null);
  const [composeLoading, setComposeLoading] = useState(false);
  const [recentChips, setRecentChips] = useState<RecentNote[]>([]);

  const tg = useMemo(() => window.Telegram?.WebApp, []);

  // Авторизация
  useEffect(() => {
    try {
      tg?.ready?.();
      tg?.expand?.();
      const initDataUnsafe = tg?.initDataUnsafe;
      const user = initDataUnsafe?.user;
      if (!user) {
        setMsg("Открой Mini App из Telegram, чтобы авторизоваться.");
        return;
      }
      fetch(`${API_BASE}/auth/telegram`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tg_user_id: user.id,
          first_name: user.first_name,
          last_name: user.last_name,
          username: user.username,
          init_data: tg?.initData || null
        })
      })
        .then(async (r) => {
          if (!r.ok) throw new Error(`auth fail: ${r.status}`);
          const data = (await r.json()) as JwtResponse;
          setToken(data.access_token);
          setReady(true);
          setMsg("Авторизация успешна");
        })
        .catch((e) => setMsg(`Ошибка авторизации: ${e}`));
    } catch (e) {
      setMsg(`Ошибка инициализации: ${e}`);
    }
  }, [tg]);

  async function openComposer(type: TxType) {
    setComposeType(type);
    setComposeAmount("");
    setComposeNote("");
    setComposeCategoryId(null);
    setComposeOpen(true);

    // прокрутка к верху, чтобы форма была над кнопками
    try { setTimeout(() => window.scrollTo({ top: 0, behavior: "smooth" }), 0); } catch {}

    if (!token) return;
    try {
      const recents: RecentNote[] = await fetch(
        `${API_BASE}/transactions/recent_notes?type=${type}&limit=5`,
        { headers: { Authorization: `Bearer ${token}` } }
      ).then(r => r.ok ? r.json() : []);
      setRecentChips(recents || []);
    } catch {
      setRecentChips([]);
    }
  }

  function onChipClick(note: RecentNote) {
    setComposeNote(note);
    setComposeCategoryId(null);
  }

  async function saveCompose() {
    if (!token) return;
    const amount = parseFloat((composeAmount || "").replace(",", "."));
    if (!Number.isFinite(amount) || amount <= 0) {
      alert("Введите корректную сумму");
      return;
    }
    setComposeLoading(true);
    try {
      let categoryId = composeCategoryId;

      const catName = (composeNote || "").trim();
      if (!categoryId && catName) {
        const cats = await fetch(`${API_BASE}/categories`, {
          headers: { Authorization: `Bearer ${token}` }
        }).then(r => r.json());
        const found = cats.find(
          (c: any) => c.type === composeType && c.name.toLowerCase() === catName.toLowerCase()
        );
        if (found) categoryId = found.id;
        else {
          const created = await fetch(`${API_BASE}/categories`, {
            method: "POST",
            headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
            body: JSON.stringify({ name: catName, type: composeType })
          }).then(r => r.json());
          categoryId = created.id;
        }
      }

      await fetch(`${API_BASE}/transactions`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          type: composeType,
          amount,
          category_id: categoryId,
          note: composeNote || ""
        })
      }).then(async (r) => {
        if (!r.ok) {
          const t = await r.text();
          throw new Error(`HTTP ${r.status}: ${t}`);
        }
      });

      setComposeOpen(false);
      setComposeLoading(false);
      alert(`${composeType === "E" ? "Расход" : "Доход"} записан`);
    } catch (e: any) {
      setComposeLoading(false);
      alert(`Ошибка: ${e?.message || e}`);
    }
  }

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: 16 }}>
      <h2>Family Finance</h2>
      <p style={{ opacity: 0.8, fontSize: 14 }}>
        {ready ? "Готово: Mini App подключен" : msg || "Инициализация..."}
      </p>

      {screen === "home" ? (
        <>
          {/* === Композер сверху, sticky === */}
          {composeOpen && (
            <div style={composerSticky}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <b>{composeType === "E" ? "Новый расход" : "Новый доход"}</b>
                <span style={{ opacity: 0.6, fontSize: 12 }}>RUB</span>
              </div>

              <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
                <input
                  type="number"
                  inputMode="decimal"
                  placeholder="Сумма"
                  value={composeAmount}
                  onChange={(e) => setComposeAmount(e.target.value)}
                  style={input}
                />
                <input
                  placeholder="Заметка (например, 'заправка' или 'зарплата')"
                  value={composeNote}
                  onChange={(e) => { setComposeNote(e.target.value); setComposeCategoryId(null); }}
                  style={input}
                />
              </div>

              <div style={{ marginTop: 10 }}>
                <div style={{ opacity: 0.75, fontSize: 13, marginBottom: 6 }}>Подсказки:</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {recentChips.map((n, idx) => (
                    <button key={idx} onClick={() => onChipClick(n)} style={chip}>
                      {n}
                    </button>
                  ))}
                  {composeType === "I" ? (
                    <>
                      <button onClick={() => setComposeNote("зарплата")} style={chip}>зарплата</button>
                      <button onClick={() => setComposeNote("подарок")} style={chip}>подарок</button>
                    </>
                  ) : (
                    <>
                      <button onClick={() => setComposeNote("заправка")} style={chip}>заправка</button>
                      <button onClick={() => setComposeNote("еда")} style={chip}>еда</button>
                      <button onClick={() => setComposeNote("кафе")} style={chip}>кафе</button>
                      <button onClick={() => setComposeNote("дом")} style={chip}>дом</button>
                    </>
                  )}
                </div>
              </div>

              <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                <button onClick={() => setComposeOpen(false)} style={btnLight} disabled={composeLoading}>Отмена</button>
                <button onClick={saveCompose} style={btnPrimary} disabled={composeLoading}>
                  {composeLoading ? "Сохранение..." : "Сохранить"}
                </button>
              </div>
            </div>
          )}

          {/* === Кнопки под композером === */}
          <div style={{ display: "grid", gap: 12, gridTemplateColumns: "1fr 1fr", marginTop: 16 }}>
            <button onClick={() => openComposer("I")} style={btn}>+ Доход</button>
            <button onClick={() => openComposer("E")} style={btn}>+ Расход</button>
            <button onClick={() => setScreen("reports")} style={btnWide}>Отчёты</button>
            <button onClick={() => setScreen("family")} style={btnWide}>Семья</button>
            <button onClick={() => setScreen("goals")} style={btnWide}>Цели</button>
          </div>
        </>
      ) : (
        <>
          <div style={{ marginTop: 8 }}>
            <button onClick={() => setScreen("home")} style={linkBtn}>← Назад</button>
          </div>
          {screen === "reports" && <Reports />}
          {screen === "family" && <Families />}
          {screen === "goals" && token && <Goals token={token} />}
        </>
      )}
    </div>
  );
}

const btn: React.CSSProperties = {
  padding: "14px 16px",
  borderRadius: 12,
  border: "1px solid #ddd",
  background: "#fff",
  cursor: "pointer",
  fontSize: 16
};

const btnWide: React.CSSProperties = {
  ...btn,
  gridColumn: "1 / -1"
};

const linkBtn: React.CSSProperties = {
  background: "transparent",
  border: "none",
  color: "#06c",
  padding: 0,
  cursor: "pointer",
  fontSize: 16
};

const input: React.CSSProperties = {
  padding: "12px 12px",
  borderRadius: 10,
  border: "1px solid #ddd",
  fontSize: 16
};

// Sticky композер — всегда над кнопками
const composerSticky: React.CSSProperties = {
  position: "sticky",
  top: 0,
  zIndex: 10,
  marginTop: 0,
  marginBottom: 16,
  padding: 12,
  border: "1px solid #e8ecf2",
  borderRadius: 12,
  background: "#f8f9fb",
  boxShadow: "0 6px 12px rgba(0,0,0,0.06)"
};

const chip: React.CSSProperties = {
  padding: "6px 10px",
  borderRadius: 999,
  border: "1px solid #e0e6ef",
  background: "#fff",
  cursor: "pointer",
  fontSize: 14
};

const btnLight: React.CSSProperties = {
  padding: "12px 14px",
  borderRadius: 12,
  border: "1px solid #e0e6ef",
  background: "#fff",
  cursor: "pointer",
  fontSize: 16
};

const btnPrimary: React.CSSProperties = {
  padding: "12px 14px",
  borderRadius: 12,
  border: "1px solid #1a73e8",
  background: "#1a73e8",
  color: "#fff",
  cursor: "pointer",
  fontSize: 16
};
