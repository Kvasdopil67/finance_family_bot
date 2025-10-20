import React, { useEffect, useMemo, useState } from "react";
import { Pie, Line } from "react-chartjs-2";
import {
  Chart as ChartJS, ArcElement, Tooltip, Legend,
  CategoryScale, LinearScale, PointElement, LineElement, Filler
} from "chart.js";

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, PointElement, LineElement, Filler);

declare global {
  interface Window { Telegram?: any; }
}

const API_BASE = import.meta.env.VITE_API_BASE || "/api";

type JwtResponse = { access_token: string };
type Family = { id: number; name: string; owner_user_id: number };
type FamiliesResp = Family[];

export default function Family() {
  const tg = useMemo(() => window.Telegram?.WebApp, []);
  const [token, setToken] = useState<string | null>(null);
  const [families, setFamilies] = useState<Family[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string>("");

  // отчёты
  const [sum, setSum] = useState<{income:number, expense:number, balance:number} | null>(null);
  const [pie, setPie] = useState<{data:{label:string,value:number}[]} | null>(null);
  const [trend, setTrend] = useState<{series:{date:string,income:number,expense:number,balance:number}[]} | null>(null);

  // авторизация
  useEffect(() => {
    (async () => {
      try {
        const user = tg?.initDataUnsafe?.user;
        if (!user) { setErr("Открой Mini App из Telegram"); setLoading(false); return; }
        const r = await fetch(`${API_BASE}/auth/telegram`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            tg_user_id: user.id,
            first_name: user.first_name,
            last_name: user.last_name,
            username: user.username,
            init_data: tg?.initData || null
          })
        });
        if (!r.ok) throw new Error(`auth ${r.status}`);
        const data = (await r.json()) as JwtResponse;
        setToken(data.access_token);
      } catch (e:any) {
        setErr(String(e));
      } finally {
        setLoading(false);
      }
    })();
  }, [tg]);

  // загрузка семей и отчётов
  useEffect(() => {
    if (!token) return;
    (async () => {
      try {
        const fams = await fetch(`${API_BASE}/families`, {
          headers: { Authorization: `Bearer ${token}` }
        }).then(r => r.json()) as FamiliesResp;
        setFamilies(fams);

        if (fams.length > 0) {
          const fid = fams[0].id;
          // summary
          fetch(`${API_BASE}/reports/family/summary?period=month&family_id=${fid}`, {
            headers: { Authorization: `Bearer ${token}` }
          }).then(r => r.ok ? r.json() : null).then(setSum).catch(()=>{});
          // pie
          fetch(`${API_BASE}/reports/family/pie?period=month&tx_type=E&family_id=${fid}`, {
            headers: { Authorization: `Bearer ${token}` }
          }).then(r => r.ok ? r.json() : null).then(setPie).catch(()=>{});
          // trend
          fetch(`${API_BASE}/reports/family/trend?period=month&family_id=${fid}`, {
            headers: { Authorization: `Bearer ${token}` }
          }).then(r => r.ok ? r.json() : null).then(setTrend).catch(()=>{});
        } else {
          setSum(null); setPie(null); setTrend(null);
        }
      } catch (e:any) {
        setErr(String(e));
      }
    })();
  }, [token]);

  async function createFamily() {
    if (!token) return;
    const name = prompt("Название семьи") || "Наша семья";
    const fam = await fetch(`${API_BASE}/families`, {
      method: "POST",
      headers: { "Content-Type":"application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ name })
    }).then(r => r.json());
    alert(`Семья создана: ${fam.name} (id=${fam.id})`);
    refresh();
  }

  async function invite() {
    if (!token) return;
    const fid = families[0]?.id;
    if (!fid) { alert("Сначала создайте семью"); return; }
    const inv = await fetch(`${API_BASE}/families/${fid}/invite`, {
      method: "POST",
      headers: { "Content-Type":"application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ ttl_minutes: 1440 })
    }).then(r => r.json());
    alert(`Код приглашения: ${inv.code}\nДействует до: ${inv.expires_at}`);
  }

  async function join() {
    if (!token) return;
    const code = prompt("Введите код приглашения");
    if (!code) return;
    const res = await fetch(`${API_BASE}/invites/${code}/accept`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` }
    }).then(r => r.json());
    if (res.joined_family_id) alert(`Вы вступили в семью id=${res.joined_family_id}`);
    refresh();
  }

  async function refresh() {
    if (!token) return;
    const fams = await fetch(`${API_BASE}/families`, {
      headers: { Authorization: `Bearer ${token}` }
    }).then(r => r.json());
    setFamilies(fams);
    // перезагрузим отчёты
    if (fams.length > 0) {
      const fid = fams[0].id;
      setSum(await fetch(`${API_BASE}/reports/family/summary?period=month&family_id=${fid}`, { headers: { Authorization: `Bearer ${token}` } }).then(r=>r.json()));
      setPie(await fetch(`${API_BASE}/reports/family/pie?period=month&tx_type=E&family_id=${fid}`, { headers: { Authorization: `Bearer ${token}` } }).then(r=>r.json()));
      setTrend(await fetch(`${API_BASE}/reports/family/trend?period=month&family_id=${fid}`, { headers: { Authorization: `Bearer ${token}` } }).then(r=>r.json()));
    } else {
      setSum(null); setPie(null); setTrend(null);
    }
  }

  const pieData = useMemo(() => {
    if (!pie?.data?.length) return null;
    const labels = pie.data.map(d => d.label);
    const values = pie.data.map(d => d.value);
    return {
      labels,
      datasets: [{
        data: values,
        backgroundColor: labels.map((_, i) => `hsl(${(i*65)%360} 70% 60%)`),
        borderWidth: 0
      }]
    };
  }, [pie]);

  const lineData = useMemo(() => {
    if (!trend?.series?.length) return null;
    const labels = trend.series.map(p => p.date.slice(5)); // MM-DD
    return {
      labels,
      datasets: [
        { label: "Доход", data: trend.series.map(p => p.income), fill: false, tension: 0.25 },
        { label: "Расход", data: trend.series.map(p => p.expense), fill: false, tension: 0.25 },
        { label: "Баланс", data: trend.series.map(p => p.balance), fill: true, tension: 0.25 }
      ]
    };
  }, [trend]);

  if (loading) return <div>Загрузка…</div>;
  if (err) return <div style={{color:"#b00"}}>Ошибка: {err}</div>;

  return (
    <div>
      <div style={{ display:"flex", gap:8, flexWrap:"wrap", marginBottom:12 }}>
        <button style={btn} onClick={createFamily}>Создать семью</button>
        <button style={btn} onClick={join}>Вступить</button>
        <button style={btn} onClick={invite}>Код приглашения</button>
        <button style={btn} onClick={refresh}>Обновить</button>
      </div>

      {families.length ? (
        <div style={card}>
          <div style={{fontWeight:600, marginBottom:6}}>{families[0].name}</div>
          <div style={{opacity:.7, fontSize:13}}>ID: {families[0].id}</div>
        </div>
      ) : (
        <div style={{opacity:.8}}>Вы пока не в семье.</div>
      )}

      {sum && (
        <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr 1fr", gap:8, marginTop:12 }}>
          <div style={pill}>Доход: <b>{sum.income.toFixed(2)}</b></div>
          <div style={pill}>Расход: <b>{sum.expense.toFixed(2)}</b></div>
          <div style={pill}>Баланс: <b>{sum.balance.toFixed(2)}</b></div>
        </div>
      )}

      <div style={{ marginTop:16, display:"grid", gap:16 }}>
        <div style={card}>
          <div style={{fontWeight:600, marginBottom:8}}>Круговая (расходы, месяц)</div>
          {pieData ? <Pie data={pieData} /> : <div style={{opacity:.7}}>Нет данных</div>}
        </div>
        <div style={card}>
          <div style={{fontWeight:600, marginBottom:8}}>Динамика (месяц)</div>
          {lineData ? <Line data={lineData} /> : <div style={{opacity:.7}}>Нет данных</div>}
        </div>
      </div>
    </div>
  );
}

const btn: React.CSSProperties = {
  padding: "10px 12px",
  borderRadius: 10,
  border: "1px solid #ddd",
  background: "#fff",
  cursor: "pointer",
  fontSize: 14
};

const card: React.CSSProperties = {
  border: "1px solid #eee",
  borderRadius: 12,
  padding: 12,
  background: "#fff"
};

const pill: React.CSSProperties = {
  background: "#f6f7f9",
  border: "1px solid #eee",
  borderRadius: 12,
  padding: "8px 10px",
  fontSize: 14
};
