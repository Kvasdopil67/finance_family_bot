import React, { useEffect, useState } from "react";

const API_BASE = import.meta.env.VITE_API_BASE || "/api";

type Goal = {
  id: number;
  name: string;
  target_amount: number;
  deadline: string;
  is_family: boolean;
  status: "active" | "completed" | "cancelled";
  contributed: number;
};

export default function Goals({ token }: { token: string }) {
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loading, setLoading] = useState(true);

  async function fetchGoals() {
    try {
      const res = await fetch(`${API_BASE}/goals`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) setGoals(await res.json());
    } finally {
      setLoading(false);
    }
  }

  async function createGoal() {
    const name = prompt("Название цели:")?.trim();
    if (!name) return;
    const targetStr = prompt("Сколько нужно накопить (в рублях)?");
    const target = parseFloat((targetStr || "").replace(",", "."));
    if (!Number.isFinite(target) || target <= 0) return alert("Некорректная сумма");
    const deadline = prompt("К какому сроку? (ГГГГ-ММ-ДД)") || "2026-01-01";

    const res = await fetch(`${API_BASE}/goals`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ name, target_amount: target, deadline, is_family: false }),
    });

    if (!res.ok) return alert("Ошибка при создании цели");
    fetchGoals();
  }

  async function contribute(id: number) {
    const amtStr = prompt("Сколько внести?");
    const amt = parseFloat((amtStr || "").replace(",", "."));
    if (!Number.isFinite(amt) || amt <= 0) return alert("Некорректная сумма");

    const note = prompt("Комментарий (необязательно)") || "";
    const res = await fetch(`${API_BASE}/goals/${id}/contribute`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ amount: amt, note }),
    });
    if (!res.ok) return alert("Ошибка при внесении вклада");
    fetchGoals();
  }

  useEffect(() => { fetchGoals(); }, []);

  if (loading) return <p>Загрузка целей...</p>;

  return (
    <div>
      <h3>🎯 Цели</h3>
      <button onClick={createGoal} style={btn}>+ Добавить цель</button>

      {goals.length === 0 && <p style={{ opacity: 0.7 }}>Целей пока нет</p>}

      {goals.map((g) => {
        const progress = (g.contributed / g.target_amount) * 100;
        return (
          <div key={g.id} style={goalCard}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <strong>{g.name}</strong>
              <span>{progress.toFixed(1)}%</span>
            </div>
            <div style={progressBar}>
              <div style={{ ...progressFill, width: `${Math.min(progress, 100)}%` }}></div>
            </div>
            <p style={{ margin: "4px 0", fontSize: 14 }}>
              {g.contributed} / {g.target_amount} ₽ {g.deadline ? `до ${g.deadline}` : ""}
            </p>
            <button onClick={() => contribute(g.id)} style={btnSmall}>+ Взнос</button>
          </div>
        );
      })}
    </div>
  );
}

const goalCard: React.CSSProperties = {
  border: "1px solid #ddd",
  borderRadius: 12,
  padding: 12,
  marginTop: 10,
  background: "#fff",
};

const progressBar: React.CSSProperties = {
  height: 8,
  background: "#eee",
  borderRadius: 4,
  marginTop: 4,
  marginBottom: 4,
  overflow: "hidden",
};

const progressFill: React.CSSProperties = {
  height: "100%",
  background: "#4caf50",
};

const btn: React.CSSProperties = {
  padding: "10px 16px",
  borderRadius: 8,
  background: "#06c",
  color: "#fff",
  border: "none",
  cursor: "pointer",
  marginBottom: 12,
};

const btnSmall: React.CSSProperties = {
  ...btn,
  background: "#0a84ff",
  padding: "6px 10px",
  fontSize: 14,
};
