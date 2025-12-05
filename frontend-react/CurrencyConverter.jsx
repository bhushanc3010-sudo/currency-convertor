// frontend-react/CurrencyConverter.jsx
import React, { useEffect, useState } from "react";

/**
 * Usage: import CurrencyConverter from './CurrencyConverter.jsx'
 * Then <CurrencyConverter apiBase="http://localhost:5000/api" />
 */

export default function CurrencyConverter({ apiBase = "http://localhost:5000/api" }) {
  const [supported, setSupported] = useState([]);
  const [amount, setAmount] = useState(100);
  const [from, setFrom] = useState("USD");
  const [to, setTo] = useState("INR");
  const [preferLive, setPreferLive] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function loadSupported() {
      try {
        const r = await fetch(`${apiBase}/supported`);
        const j = await r.json();
        if (!j.ok) throw new Error(j.error || "Failed");
        setSupported(j.supported);
        setFrom("USD");
        setTo("INR");
      } catch (e) {
        setSupported(["USD","EUR","GBP","INR","JPY"]);
      }
    }
    loadSupported();
  }, [apiBase]);

  async function doConvert(e) {
    e?.preventDefault();
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await fetch(`${apiBase}/convert`, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({ amount: Number(amount), from, to, prefer_live: preferLive })
      });
      const j = await r.json();
      if (!j.ok) throw new Error(j.error || "Conversion failed");
      setResult(j);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{maxWidth:680,margin:"24px auto",padding:20,background:"#fff",borderRadius:12}}>
      <h2>Currency Converter</h2>
      <form onSubmit={doConvert}>
        <div style={{display:"flex",gap:8,alignItems:"center",marginBottom:8}}>
          <input type="number" value={amount} onChange={e=>setAmount(e.target.value)} style={{flex:1}} />
          <select value={from} onChange={e=>setFrom(e.target.value)}>{supported.map(s=> <option key={s} value={s}>{s}</option>)}</select>
          <span style={{fontWeight:700}}>→</span>
          <select value={to} onChange={e=>setTo(e.target.value)}>{supported.map(s=> <option key={s} value={s}>{s}</option>)}</select>
        </div>
        <div style={{marginBottom:8}}>
          <label><input type="checkbox" checked={preferLive} onChange={e=>setPreferLive(e.target.checked)} /> Prefer live</label>
        </div>
        <div style={{display:"flex",gap:8}}>
          <button type="submit" disabled={loading}>Convert</button>
          <button type="button" onClick={() => { const tmp = from; setFrom(to); setTo(tmp); }}>Swap</button>
        </div>
      </form>

      <div style={{marginTop:12}}>
        {loading && <div>Converting...</div>}
        {error && <div style={{color:"red"}}>{error}</div>}
        {result && result.ok && (
          <div style={{background:"#f5f7fb",padding:12,borderRadius:8}}>
            <div style={{fontSize:18,fontWeight:700}}>
              {result.amount} {result.from} = {Number(result.result).toFixed(6)} {result.to}
            </div>
            <div style={{color:"#666",marginTop:6}}>
              Source: {result.source} • base: {result.rates_meta.base} • date: {result.rates_meta.date}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
