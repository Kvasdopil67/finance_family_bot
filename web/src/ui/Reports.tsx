import React, { useEffect, useMemo, useState } from "react";
import { Pie, Line } from "react-chartjs-2";
import {
  Chart as ChartJS,
  ArcElement,
  Tooltip,
  Legend,
  LineElement,
  PointElement,
  LinearScale,
  CategoryScale
} from "chart.js";
ChartJS.register(ArcElement, Tooltip, Legend, LineElement, PointElement, LinearScale, CategoryScale);

type JwtResponse = { access_token: string };
type Period = "month" | "quarter" | "year";

const API_BASE = import.meta.env.VITE_API_BASE || "/api";

function hashHue(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h % 360;
}
function colorFor(label: string) {
  return `hsl(${hashHue(label)}, 70%, 60%)`;
}

export default function Reports() {
  const tg = useMemo(() => (window as any).Telegram?.WebApp, []);
  const [token, setToken] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const [period, setPeriod] = useState<Period>("month");
  const [pieType, setPieType] = useState<"I"|"E">("E");
  const [pie, setPie] = useState<{labels:string[]; values:number[]}>({labels:[], values:[]});
  const [trend, setTrend] = useState<{dates:string[]; balance:number[]}>({dates:[], balance:[]});
  const [summary, setSummary] = useState<{income:number; expense:number; balance:number} | null>(null);

  useEffect(() => {
    tg?.ready?.();
    const u = (tg as any)?.initDataUnsafe?.user;
    if (!u) { setMsg("Открой Mini App из Telegram"); return; }
    fetch(`${API_BASE}/auth/telegram`, {
      method: "POST",
      headers: { "Content-Type":"application/json" },
      body: JSON.stringify({
        tg_user_id: u.id, first_name: u.first_name, last_name: u.last_name, username: u.username,
        init_data: (tg as any)?.initData || null
      })
    }).then(async r => {
      if (!r.ok) throw new Error(`auth ${r.status}`);
      const data = await r.json() as JwtResponse;
      setToken(data.access_token);
    }).catch(e => setMsg(String(e)));
  }, [tg]);

  useEffect(() => {
    if (!token) return;
    Promise.all([
      fetch(`${API_BASE}/reports/me/pie?period=${period}&tx_type=${pieType}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()),
      fetch(`${API_BASE}/reports/me/trend?period=${period}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()),
      fetch(`${API_BASE}/reports/me/summary?period=${period}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()),
    ]).then(([p,t,s])=>{
      setPie({ labels:(p?.data||[]).map((x:any)=>x.label), values:(p?.data||[]).map((x:any)=>x.value) });
      setTrend({ dates:(t?.series||[]).map((x:any)=>x.date), balance:(t?.series||[]).map((x:any)=>x.balance) });
      const inc = Number(s?.income ?? 0), exp = Number(s?.expense ?? 0);
      setSummary({ income: inc, expense: exp, balance: inc - exp });
    }).catch(e=>setMsg(String(e)));
  }, [token, period, pieType]);

  return (
    <div>
      <div style={{display:"flex", gap:8, flexWrap:"wrap"}}>
        <select value={period} onChange={e=>setPeriod(e.target.value as Period)}>
          <option value="month">Месяц</option>
          <option value="quarter">Квартал</option>
          <option value="year">Год</option>
        </select>
        <select value={pieType} onChange={e=>setPieType(e.target.value as "I"|"E")}>
          <option value="E">Расходы</option>
          <option value="I">Доходы</option>
        </select>
      </div>

      {summary && (
        <div style={{ display:"grid", gap:6, gridTemplateColumns:"1fr", padding:10, background:"#f8f9fb", border:"1px solid #e8ecf2", borderRadius:10, margin:"12px 0" }}>
          <div><span style={{opacity:0.75}}>Доход:</span> <b>{summary.income.toFixed(2)} RUB</b></div>
          <div><span style={{opacity:0.75}}>Расход:</span> <b>{summary.expense.toFixed(2)} RUB</b></div>
          <div><span style={{opacity:0.75}}>Баланс:</span> <b>{summary.balance.toFixed(2)} RUB</b></div>
        </div>
      )}

      <section style={{ marginBottom: 24 }}>
        <h4 style={{ marginBottom: 8 }}>По категориям</h4>
        <div style={{ maxWidth: 480 }}>
          <Pie
            data={{
              labels: pie.labels,
              datasets: [{
                data: pie.values,
                backgroundColor: pie.labels.map(l => colorFor(l)),
                borderColor: "#fff",
                borderWidth: 1
              }]
            }}
            options={{
              plugins: {
                legend: { position: "bottom" },
                tooltip: { callbacks: { label: (ctx) => `${ctx.label}: ${ctx.formattedValue} ₽` } }
              },
              maintainAspectRatio: false
            }}
            height={280}
          />
        </div>
      </section>

      <section>
        <h4 style={{ marginBottom: 8 }}>Динамика</h4>
        <div style={{ maxWidth: 600 }}>
          <Line
            data={{ labels: trend.dates, datasets: [{ label: "Баланс", data: trend.balance }] }}
            options={{ plugins: { legend: { display: false } }, maintainAspectRatio: false }}
            height={300}
          />
        </div>
      </section>

      {msg && <p style={{color:"crimson"}}>{msg}</p>}
    </div>
  );
}
