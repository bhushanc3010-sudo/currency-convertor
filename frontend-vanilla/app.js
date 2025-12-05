// const API_BASE = "http://10.29.201.191:5000/api";
const API_BASE = `${window.location.protocol}//${window.location.hostname}:5000/api`;



async function getSupported() {
  try {
    const r = await fetch(`${API_BASE}/supported`);
    const j = await r.json();
    if (j.ok) return j.supported;
    throw new Error(j.error || "Failed to get supported");
  } catch (e) {
    console.error(e);
    // fallback common list
    return ["USD","EUR","GBP","INR","JPY","AUD","CAD","CHF"];
  }
}

function populateSelects(list) {
  const from = document.getElementById("fromCurr");
  const to = document.getElementById("toCurr");
  from.innerHTML = "";
  to.innerHTML = "";
  list.forEach(c => {
    const o1 = document.createElement("option"); o1.value = c; o1.textContent = c; from.appendChild(o1);
    const o2 = document.createElement("option"); o2.value = c; o2.textContent = c; to.appendChild(o2);
  });
  from.value = "USD";
  to.value = "INR";
}

document.getElementById("convForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const amount = parseFloat(document.getElementById("amount").value);
  const from = document.getElementById("fromCurr").value;
  const to = document.getElementById("toCurr").value;
  const preferLive = document.getElementById("preferLive").checked;

  const resEl = document.getElementById("result");
  resEl.classList.remove("hidden");
  resEl.textContent = "Converting...";

  try {
    const resp = await fetch(`${API_BASE}/convert`, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({amount, from, to, prefer_live: preferLive})
    });
    const data = await resp.json();
    if (!data.ok) throw new Error(data.error || "Conversion failed");
    resEl.innerHTML = `<strong>${data.amount} ${data.from} = ${data.result.toFixed(6)} ${data.to}</strong>
      <div class="muted">Source: ${data.source} • base: ${data.rates_meta.base} • date: ${data.rates_meta.date}</div>`;
  } catch (err) {
    resEl.innerHTML = `<strong style="color:crimson">Error: ${err.message}</strong>`;
  }
});

document.getElementById("swapBtn").addEventListener("click", () => {
  const from = document.getElementById("fromCurr");
  const to = document.getElementById("toCurr");
  const tmp = from.value; from.value = to.value; to.value = tmp;
});

(async function init(){
  const supported = await getSupported();
  populateSelects(supported);
})();
