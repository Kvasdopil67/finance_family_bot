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

// простой детерминированный цвет по названию категории
function hashHue(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) {
    h = (h * 31 + s.charCodeAt(i)) >>> 0;
  }
  return h % 360; // 0..359
}
function colorFor(label: string): string {
  const hue = hashHue(label);
  return `hsl(${hue}, 70%, 60%)`;
}

export default function Families() {
  const tg = useMemo(() => (window as any).Telegram?.WebApp, []);
  const [token, setToken] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const [families, setFamilies] = useState<Array<{id:number; name:string}>>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [invite, setInvite] = useState<string | null>(null);
  const [joinCode, setJoinCode] = useState("");
  const [period, setPeriod] = useState<Period>("month");
  const [pieType, setPieType] = useState<"I"|"E">("E");
  const [pie, setPie] = useState<{labels:string[]; values:number[]}>({labels:[], values:[]});
  const [trend, setTrend] = useState<{dates:string[]; balance:number[]}>({dates:[], balance:[]});
  const [summary, setSummary] = useState<{income:number; expense:number; balance:number} | null>(null);
  const [loading, setLoading] = useState(false);

  // auth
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

  // helpers
  async function loadFamilies(tok: string) {
    const list = await fetch(`${API_BASE}/families`, { headers: { Authorization: `Bearer ${tok}` }}).then(r=>r.json());
    setFamilies(list || []);
    if ((list||[]).length && !selected) setSelected(list[0].id);
  }

  // initial load
  useEffect(() => { if (token) loadFamilies(token); }, [token]);

  // load reports (pie + trend + summary)
  useEffect(() => {
    if (!token || !selected) return;
    setLoading(true);
    Promise.all([
      fetch(`${API_BASE}/reports/family/${selected}/pie?period=${period}&tx_type=${pieType}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()),
      fetch(`${API_BASE}/reports/family/${selected}/trend?period=${period}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()),
      fetch(`${API_BASE}/reports/family/${selected}/summary?period=${period}`, { headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json())
    ]).then(([p,t,s])=>{
      setPie({ labels:(p?.data||[]).map((x:any)=>x.label), values:(p?.data||[]).map((x:any)=>x.value) });
      setTrend({ dates:(t?.series||[]).map((x:any)=>x.date), balance:(t?.series||[]).map((x:any)=>x.balance) });
      const inc = Number(s?.income ?? 0), exp = Number(s?.expense ?? 0);
      setSummary({ income: inc, expense: exp, balance: inc - exp });
    }).catch(e=>setMsg(String(e))).finally(()=>setLoading(false));
  }, [token, selected, period, pieType]);

  async function createFamily() {
    if (!token) return;
    const name = prompt("Название семьи:", "Наша семья") || "Наша семья";
    const r = await fetch(`${API_BASE}/families`, {
      method: "POST",
      headers: {"Content-Type":"application/json", Authorization:`Bearer ${token}`},
      body: JSON.stringify({ name })
    });
    const data = await r.json();
    if (!r.ok) { alert(data?.detail || "Ошибка создания семьи"); return; }
    await loadFamilies(token);
    setSelected(data.id);
  }

  async function makeInvite() {
    if (!token || !selected) return;
    const r = await fetch(`${API_BASE}/families/${selected}/invite`, {
      method: "POST",
      headers: {"Content-Type":"application/json", Authorization:`Bearer ${token}`},
      body: JSON.stringify({ ttl_minutes: 1440 })
    });
    const data = await r.json();
    if (!r.ok) { alert(data?.detail || "Ошибка создания инвайта"); return; }
    setInvite(data.invite_id);
  }

  async function acceptInvite() {
    if (!token || !joinCode.trim()) return;
    const r = await fetch(`${API_BASE}/invites/${joinCode.trim()}/accept`, {
      method: "POST",
      headers: {"Content-Type":"application/json", Authorization:`Bearer ${token}`}
    });
    const data = await r.json();
    if (!r.ok) { alert(data?.detail || "Ошибка вступления"); return; }
    await loadFamilies(token);
    if (data?.joined_family_id) setSelected(data.joined_family_id);
    alert("Вы присоединились к семье");
    setJoinCode("");
  }

  async function copyInvite() {
    if (!invite) return;
    try {
      await navigator.clipboard.writeText(invite);
      tg?.showPopup?.({ title: "Скопировано", message: "Код приглашения скопирован в буфер обмена", buttons:[{type:"ok"}] });
    } catch {
      alert(`Код: ${invite}`);
    }
  }

  function shareInvite() {
    if (!invite) return;
    const text = `Присоединиться к нашей семье в Family Finance.\nКод приглашения: ${invite}\nОткрой бота и введи код на экране «Семья».`;
    const shareUrl = `https://t.me/share/url?text=${encodeURIComponent(text)}`;
    if ((window as any).Telegram?.WebApp?.openTelegramLink) {
      (window as any).Telegram.WebApp.openTelegramLink(shareUrl);
    } else {
      window.open(shareUrl, "_blank");
    }
  }

  return (
    <div style={{ fontFamily:"system-ui, sans-serif", padding:16 }}>
      <h3>Семья</h3>
      {msg && <p style={{color:"crimson"}}>{msg}</p>}

      <div style={{display:"grid", gap:8, gridTemplateColumns:"1fr 1fr"}}>
        <button onClick={createFamily} style={btn}>Создать семью</button>
        <button onClick={makeInvite} style={btn} disabled={!selected}>Пригласить</button>
      </div>

      {invite && (
        <div style={noteBox}>
          <div style={{marginBottom:8}}>
            Код приглашения (24ч): <b>{invite}</b>
          </div>
          <div style={{display:"flex", gap:8}}>
            <button onClick={copyInvite} style={btnSmall}>Скопировать код</button>
            <button onClick={shareInvite} style={btnSmall}>Поделиться в Telegram</button>
          </div>
        </div>
      )}

      <div style={{marginTop:12}}>
        <label>Мои семьи:&nbsp;</label>
        <select value={selected ?? ""} onChange={e=>setSelected(Number(e.target.value) || null)}>
          <option value="">—</option>
          {families.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select>
      </div>

      <div style={{display:"flex", gap:8, marginTop:12}}>
        <input value={joinCode} onChange={e=>setJoinCode(e.target.value)} placeholder="Ввести код приглашения" style={input}/>
        <button onClick={acceptInvite} style={btnSmall}>Вступить</button>
      </div>

      <hr style={{margin:"16px 0"}}/>

      <div style={{display:"flex", gap:8, marginBottom:12, flexWrap:"wrap"}}>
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
        <div style={summaryBox}>
          <div><span style={label}>Доход:</span> <b>{summary.income.toFixed(2)} RUB</b></div>
          <div><span style={label}>Расход:</span> <b>{summary.expense.toFixed(2)} RUB</b></div>
          <div><span style={label}>Баланс:</span> <b>{summary.balance.toFixed(2)} RUB</b></div>
        </div>
      )}

      {loading && <p>Загрузка...</p>}

      {selected ? (
        <>
          <section style={{ marginBottom: 24 }}>
            <h4 style={{ marginBottom: 8 }}>По категориям (агрегат семьи)</h4>
            <div style={{ maxWidth: 480 }}>
              <Pie
                data={{
                  labels: pie.labels,
                  datasets: [
                    {
                      data: pie.values,
                      backgroundColor: pie.labels.map((l) => colorFor(l)),
                      borderWidth: 1,
                      borderColor: "#fff",
                    },
                  ],
                }}
                options={{
                  plugins: {
                    legend: { position: "bottom" },
                    tooltip: {
                      callbacks: {
                        label: (ctx) => `${ctx.label}: ${ctx.formattedValue} ₽`,
                      },
                    },
                  },
                  maintainAspectRatio: false,
                }}
                height={280}
              />
            </div>
          </section>
          <section>
            <h4 style={{ marginBottom: 8 }}>Динамика (семейный баланс)</h4>
            <div style={{ maxWidth: 600 }}>
              <Line
                data={{ labels: trend.dates, datasets: [{ label: "Баланс", data: trend.balance }] }}
                options={{ plugins: { legend: { display: false } }, maintainAspectRatio: false }}
                height={300}
              />
            </div>
          </section>
        </>
      ) : (
        <p>Выберите семью или создайте новую.</p>
      )}
    </div>
  );
}

const btn: React.CSSProperties = { padding:"12px 14px", borderRadius:12, border:"1px solid #ddd", background:"#fff", cursor:"pointer" };
const btnSmall: React.CSSProperties = { ...btn, padding:"10px 12px" };
const input: React.CSSProperties = { flex:1, padding:"10px 12px", borderRadius:10, border:"1px solid #ddd" };
const noteBox: React.CSSProperties = { marginTop:12, padding:10, background:"#f6f8ff", border:"1px solid #e0e7ff", borderRadius:10 };
const summaryBox: React.CSSProperties = { display:"grid", gap:6, gridTemplateColumns:"1fr", padding:10, background:"#f8f9fb", border:"1px solid #e8ecf2", borderRadius:10, marginBottom:12 };
const label: React.CSSProperties = { opacity:0.75 };
