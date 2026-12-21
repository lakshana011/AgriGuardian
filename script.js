document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("analysis-form");
  const result = document.getElementById("analysis-result");

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const original = button.innerHTML;
      button.disabled = true;
      button.textContent = "Analyzing…";
      try {
        const response = await fetch("/analyze", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(Object.fromEntries(new FormData(form).entries()))
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Unable to analyze these values.");
        result.hidden = false;
        result.innerHTML = `
          <div class="result-head"><div><p class="eyebrow">ANALYSIS COMPLETE</p><h2>Your field recommendations</h2></div><span class="success-dot">✓ Saved</span></div>
          <div class="result-grid">
            <div><small>Soil condition</small><b>${escapeHTML(data.soil_health)}</b></div>
            <div><small>Suggested crop</small><b>${escapeHTML(data.recommended_crop)}</b></div>
            <div><small>Flood risk</small><b>${escapeHTML(data.flood_risk)}</b></div>
          </div>
          <p><strong>Irrigation:</strong> ${escapeHTML(data.irrigation)}</p>
          <p><strong>Fertilizer:</strong> ${escapeHTML(data.fertilizer)}</p>
          <a class="text-link" href="/crop-report">View saved crop report →</a>`;
        result.scrollIntoView({behavior: "smooth", block: "nearest"});
      } catch (error) {
        result.hidden = false;
        result.innerHTML = `<p class="error-text">${escapeHTML(error.message)}</p>`;
      } finally {
        button.disabled = false;
        button.innerHTML = original;
      }
    });
    form.addEventListener("reset", () => { if (result) result.hidden = true; });
  }

  const sensorIds = ["soil-raw", "water-raw", "soil-moisture", "pump-status",
    "soil-temperature", "air-temperature", "humidity", "updated-at"];
  if (document.getElementById("sensor-status")) {
    async function refreshSensors() {
      try {
        const response = await fetch("/api/latest-sensor-data", {cache: "no-store"});
        const data = await response.json();
        if (!data.available) {
          document.getElementById("sensor-status").textContent = data.message || "Waiting for sensor data…";
          return;
        }
        setText("soil-raw", data.soil_raw);
        setText("water-raw", data.water_raw);
        setText("soil-moisture", data.soil_moisture == null ? "—" : `${data.soil_moisture}%`);
        setText("pump-status", data.pump_status || "OFF");
        setText("soil-temperature", data.soil_temperature == null ? "—" : `${data.soil_temperature} °C`);
        setText("air-temperature", data.air_temperature == null ? "—" : `${data.air_temperature} °C`);
        setText("humidity", data.humidity == null ? "—" : `${data.humidity}%`);
        setText("updated-at", data.created_at || "—");
        document.getElementById("sensor-status").textContent = "Connected · Latest sensor reading received";
      } catch (_) {
        document.getElementById("sensor-status").textContent = "Unable to reach the sensor data endpoint.";
      }
    }
    refreshSensors();
    setInterval(refreshSensors, 2500);
  }
});

function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value == null ? "—" : value;
}
function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  }[char]));
}
