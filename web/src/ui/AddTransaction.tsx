import React, { useEffect, useMemo, useState } from "react";

type Props = {
  type: "income" | "expense";
  onDone: () => void;
  onCancel: () => void;
};

type TxTypeAPI = "I" | "E";
const API_BASE = import.meta.env.VITE_API_BASE || "/api";

// локальное хранилище для последних заметок (подсказок)
const LS_KEY = "last_notes_v1";

function loadLastNotes(): string[] {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return [];
    const arr = JSON.parse(raw);
    if (!Array.isArray(arr)) return [];
    return arr.slice(0, 5).map((s) => String(s));
  } catch {
    return [];
  }
}

function pushLastNote(note: string) {
  if (!note) return;
  const arr = loadLastNotes();
  const exists = arr.find((n) => n.toLowerCase() === note.toLowerCase());
  const next = [note, ...arr.filter((n) => n !== exists)].slice(0, 5);
  localStorage.setItem(LS_KEY, JSON.stringify(next));
}

export default function AddTransaction({ type, onDone, onCancel }: Props) {
  const [amount, setAmount] = useState<string>("");
  const [note, setNote] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>("");

  const isExpense = type === "expense";
  const typeApi: TxTypeAPI = isExpense ? "E" : "I";
  const title = isExpense ? "Новый расход" : "Новый доход";

  // Telegram WebApp init
  const tg = useMemo(() => (window as any)?.Telegram?.WebApp, []);
  useEffect(() => {
    tg?.ready?.();
    tg?.expand?.();
  }, [tg]);

  // получить JWT из /auth/telegram
  async function getToken(): Promise<string> {
    const initDataUnsafe = (window as any)?.Telegram?.WebApp?.initDataUnsafe;
    const user = initDataUnsafe?.user;
    const body: any = user
      ? {
          tg_user_id: user.id,
          first_name: user.first_name,
          last_name: user.last_name,
          username: user.username,
          init_data: (window as any)?.Telegram?.WebApp?.initData || null,
        }
      : {
          tg_user_id: 0,
          first_name: "Web",
          last_name: "User",
          username: "web",
        };

    const r = await fetch(`${API_BASE}/auth/telegram`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error(`auth ${r.status}`);
    const data = await r.json();
    return data.access_token as string;
  }

  async function submit() {
    setError("");
    if (!amount.trim()) {
      setError("Введите сумму");
      return;
    }
    const value = parseFloat(amount.replace(",", "."));
    if (!Number.isFinite(value) || value <= 0) {
      setError("Некорректная сумма");
      return;
    }

    setBusy(true);
    try {
      const token = await getToken();

      // простая эвристика: категория по первому слову заметки (если есть)
      const firstWord = (note || "").trim().split(/\s+/)[0] || "";
      let categoryId: number | null = null;

      if (firstWord) {
        // 1) получить список категорий
        const catsRes = await fetch(`${API_BASE}/categories`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (catsRes.ok) {
          const cats = await catsRes.json();
          const found = cats.find(
            (c: any) =>
              c.type === typeApi &&
              String(c.name).toLowerCase() === firstWord.toLowerCase()
          );
          if (found) {
            categoryId = found.id;
          } else {
            // 2) создать категорию по первому слову
            const createRes = await fetch(`${API_BASE}/categories`, {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
              },
              body: JSON.stringify({ name: firstWord, type: typeApi }),
            });
            if (createRes.ok) {
              const created = await createRes.json();
              categoryId = created.id;
            }
          }
        }
      }

      // 3) создать транзакцию
      const txRes = await fetch(`${API_BASE}/transactions`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          type: typeApi,
          amount: value,
          category_id: categoryId,
          note: note || null,
        }),
      });
      if (!txRes.ok) {
        const t = await txRes.text();
        throw new Error(`save ${txRes.status}: ${t}`);
      }

      // сохранить заметку в подсказки
      if (note) pushLastNote(note);

      onDone();
    } catch (e: any) {
      setError(e?.message || String(e));
    } finally {
      setBusy(false);
    }
  }

  const lastNotes = loadLastNotes();

  return (
    <div
      style={{
        background: "#ffffff",
        borderRadius: 12,
        padding: 12,
        boxShadow: "0 1px 4px rgba(0,0,0,0.06)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", marginBottom: 8 }}>
        <button
          onClick={onCancel}
          style={{
            marginRight: 8,
            padding: "6px 10px",
            borderRadius: 8,
            background: "#e5e7eb",
            border: "1px solid #d1d5db",
            cursor: "pointer",
          }}
        >
          ← Назад
        </button>
        <h3 style={{ margin: 0 }}>{title}</h3>
      </div>

      <label style={{ display: "block", fontSize: 13, color: "#6b7280" }}>
        Сумма (RUB)
      </label>
      <input
        inputMode="decimal"
        placeholder="0"
        value={amount}
        onChange={(e) => setAmount(e.target.value)}
        style={{
          width: "100%",
          margin: "6px 0 10px",
          padding: "10px 12px",
          borderRadius: 10,
          border: "1px solid #d1d5db",
          fontSize: 16,
          outline: "none",
        }}
      />

      <label style={{ display: "block", fontSize: 13, color: "#6b7280" }}>
        Заметка (напр. «зарплата», «заправка»)
      </label>
      <input
        placeholder="текст..."
        value={note}
        onChange={(e) => setNote(e.target.value)}
        style={{
          width: "100%",
          margin: "6px 0 10px",
          padding: "10px 12px",
          borderRadius: 10,
          border: "1px solid #d1d5db",
          fontSize: 16,
          outline: "none",
        }}
      />

      {lastNotes.length > 0 && (
        <div style={{ marginBottom: 10 }}>
          <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 6 }}>
            Быстрые подсказки:
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {lastNotes.map((n) => (
              <button
                key={n}
                onClick={() => setNote(n)}
                style={{
                  padding: "6px 10px",
                  borderRadius: 999,
                  border: "1px solid #e5e7eb",
                  background: "#f3f4f6",
                  cursor: "pointer",
                  fontSize: 13,
                }}
              >
                {n}
              </button>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div
          style={{
            background: "#FEF2F2",
            color: "#991B1B",
            padding: "8px 10px",
            borderRadius: 8,
            border: "1px solid #FECACA",
            marginBottom: 8,
            fontSize: 13,
          }}
        >
          {error}
        </div>
      )}

      <button
        onClick={submit}
        disabled={busy}
        style={{
          width: "100%",
          padding: "12px 0",
          borderRadius: 10,
          background: isExpense ? "#F43F5E" : "#10B981",
          color: "white",
          fontSize: 16,
          cursor: "pointer",
          opacity: busy ? 0.7 : 1,
        }}
      >
        {busy ? "Сохранение..." : "Сохранить"}
      </button>
    </div>
  );
}
