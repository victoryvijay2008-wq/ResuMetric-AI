/* ResuMetric AI — Chart.js Dashboard Visualizations */

document.addEventListener("DOMContentLoaded", () => {
  if (typeof Chart === "undefined") {
    return;
  }

  Chart.defaults.color = "#cbd5e1";
  Chart.defaults.borderColor = "rgba(148, 163, 184, 0.14)";
  Chart.defaults.font.family = '"Segoe UI Variable Display", "Segoe UI", system-ui, -apple-system, sans-serif';

  // 1. Results Page: ATS Criteria Breakdown & Score Composition
  const atsChartCanvas = document.getElementById("atsCriteriaChart");
  const resultsPayloadEl = document.getElementById("analysisResultJson");

  if (atsChartCanvas && resultsPayloadEl) {
    const analysis = JSON.parse(resultsPayloadEl.textContent || "{}");
    const criteria = (analysis.ats && analysis.ats.criteria) || [];

    new Chart(atsChartCanvas, {
      type: "bar",
      data: {
        labels: criteria.map((c) => c.name.replace(" & ", "\n& ")),
        datasets: [
          {
            label: "Score Achieved (%)",
            data: criteria.map((c) => c.percentage),
            backgroundColor: criteria.map((c) =>
              c.percentage >= 78
                ? "rgba(52, 211, 153, 0.78)"
                : c.percentage >= 52
                ? "rgba(34, 211, 238, 0.78)"
                : "rgba(251, 113, 133, 0.78)"
            ),
            borderColor: criteria.map((c) =>
              c.percentage >= 78 ? "#34d399" : c.percentage >= 52 ? "#22d3ee" : "#fb7185"
            ),
            borderWidth: 1.5,
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            max: 100,
            ticks: { callback: (v) => `${v}%` },
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const c = criteria[ctx.dataIndex];
                return `${c.earned} / ${c.max} pts (${c.percentage}%)`;
              },
            },
          },
        },
      },
    });
  }

  // 2. Results Page: Match Metrics Doughnut
  const matchDonutCanvas = document.getElementById("matchCompositionChart");
  if (matchDonutCanvas && resultsPayloadEl) {
    const analysis = JSON.parse(resultsPayloadEl.textContent || "{}");
    const jm = analysis.job_match || {};
    const matchedCount = (jm.matched_technical_skills || []).length;
    const missingCore = (jm.missing_core_skills || []).length;
    const missingSec = (jm.missing_secondary_skills || []).length;

    new Chart(matchDonutCanvas, {
      type: "doughnut",
      data: {
        labels: ["Matched Target Skills", "Missing Core Skills", "Missing Secondary Skills"],
        datasets: [
          {
            data: [matchedCount, missingCore, missingSec],
            backgroundColor: [
              "rgba(34, 211, 238, 0.85)",
              "rgba(251, 113, 133, 0.85)",
              "rgba(251, 191, 36, 0.82)",
            ],
            borderColor: "#0a1024",
            borderWidth: 3,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: { position: "bottom", labels: { padding: 16, usePointStyle: true } },
        },
      },
    });
  }

  // 3. Skills Gap Dashboard: Radar + Category Grouped Bar
  const radarCanvas = document.getElementById("skillsRadarChart");
  const gapBarCanvas = document.getElementById("skillsGapBarChart");
  const gapPayloadEl = document.getElementById("skillsGapDataJson");

  if (gapPayloadEl) {
    const gap = JSON.parse(gapPayloadEl.textContent || "{}");
    const categories = Object.keys(gap);

    if (radarCanvas && categories.length > 0) {
      const isCompact = window.innerWidth < 520;
      const wrappedLabels = categories.map((cat) => {
        if (cat.includes(" & ")) {
          const parts = cat.split(" & ");
          return [`${parts[0]} &`, parts[1]];
        }
        if (cat.includes(" ") && cat.length > 13) {
          const idx = cat.lastIndexOf(" ");
          return [cat.slice(0, idx), cat.slice(idx + 1)];
        }
        return cat;
      });
      new Chart(radarCanvas, {
        type: "radar",
        data: {
          labels: wrappedLabels,
          datasets: [
            {
              label: "Category Readiness (%)",
              data: categories.map((cat) => gap[cat].coverage_pct),
              backgroundColor: "rgba(34, 211, 238, 0.2)",
              borderColor: "#22d3ee",
              pointBackgroundColor: "#8b5cf6",
              pointBorderColor: "#fff",
              borderWidth: 2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          layout: {
            padding: isCompact ? { left: 6, right: 6, top: 4, bottom: 4 } : 8,
          },
          scales: {
            r: {
              min: 0,
              max: 100,
              ticks: { stepSize: 25, backdropColor: "transparent", color: "#94a3b8" },
              grid: { color: "rgba(148, 163, 184, 0.16)" },
              angleLines: { color: "rgba(148, 163, 184, 0.16)" },
              pointLabels: { color: "#e2e8f0", font: { size: isCompact ? 10 : 12, weight: "600" } },
            },
          },
          plugins: {
            legend: { display: false },
          },
        },
      });
    }

    if (gapBarCanvas && categories.length > 0) {
      new Chart(gapBarCanvas, {
        type: "bar",
        data: {
          labels: categories,
          datasets: [
            {
              label: "Matched Skills",
              data: categories.map((cat) => gap[cat].matched.length),
              backgroundColor: "rgba(52, 211, 153, 0.8)",
              borderRadius: 6,
            },
            {
              label: "Missing Skills",
              data: categories.map((cat) => gap[cat].missing.length),
              backgroundColor: "rgba(251, 113, 133, 0.78)",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          indexAxis: "y",
          scales: {
            x: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
            y: { stacked: true },
          },
          plugins: {
            legend: { position: "bottom", labels: { usePointStyle: true } },
          },
        },
      });
    }
  }

  // 4. History Page: Score Trend Line Chart
  const historyTrendCanvas = document.getElementById("historyTrendChart");
  const historyPayloadEl = document.getElementById("historyDataJson");

  if (historyTrendCanvas && historyPayloadEl) {
    const records = JSON.parse(historyPayloadEl.textContent || "[]").slice().reverse();
    if (records.length > 0) {
      new Chart(historyTrendCanvas, {
        type: "line",
        data: {
          labels: records.map((r) => `#${r.id} (${r.target_role_title.split(" ")[0]})`),
          datasets: [
            {
              label: "Est. ATS Score",
              data: records.map((r) => r.ats_score),
              borderColor: "#22d3ee",
              backgroundColor: "rgba(34, 211, 238, 0.16)",
              fill: true,
              tension: 0.35,
              pointRadius: 4,
            },
            {
              label: "Role Match %",
              data: records.map((r) => r.match_score),
              borderColor: "#a78bfa",
              backgroundColor: "rgba(139, 92, 246, 0.12)",
              fill: true,
              tension: 0.35,
              pointRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { min: 0, max: 100 },
          },
          plugins: {
            legend: { position: "bottom", labels: { usePointStyle: true } },
          },
        },
      });
    }
  }
});
