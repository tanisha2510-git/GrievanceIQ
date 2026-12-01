// charts.js — Renders all 4 Chart.js visualizations on the Analytics Dashboard

document.addEventListener("DOMContentLoaded", async () => {
  const noticeEl = document.getElementById("chart-fallback-notice");

  if (typeof Chart === "undefined") {
    if (noticeEl) {
      noticeEl.style.display = "block";
    }
    return;
  }

  let data = null;
  const embeddedEl = document.getElementById("analytics-initial-data");
  if (embeddedEl) {
    try {
      data = JSON.parse(embeddedEl.textContent);
    } catch (e) {
      data = null;
    }
  }

  if (!data || !data.by_category) {
    try {
      const resp = await fetch("/analytics/api/data");
      if (resp.ok) {
        data = await resp.json();
      }
    } catch (err) {
      // Keep null if fetch fails
    }
  }

  if (!data) {
    return;
  }

  const palette = [
    "#2563eb",
    "#0d9488",
    "#d97706",
    "#dc2626",
    "#7c3aed",
    "#0284c7",
    "#16a34a",
    "#db2777",
    "#64748b",
  ];

  // 1. Complaints by Category (Doughnut)
  const catCanvas = document.getElementById("categoryChart");
  if (catCanvas) {
    new Chart(catCanvas, {
      type: "doughnut",
      data: {
        labels: data.by_category.labels,
        datasets: [
          {
            data: data.by_category.counts,
            backgroundColor: palette,
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, padding: 12 } },
        },
      },
    });
  }

  // 2. Complaints by Department (Horizontal Bar)
  const deptCanvas = document.getElementById("departmentChart");
  if (deptCanvas) {
    new Chart(deptCanvas, {
      type: "bar",
      data: {
        labels: data.by_department.labels,
        datasets: [
          {
            label: "Complaints",
            data: data.by_department.counts,
            backgroundColor: "#2563eb",
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0 } },
        },
      },
    });
  }

  // 3. Complaint Status Distribution (Pie)
  const statusCanvas = document.getElementById("statusChart");
  if (statusCanvas) {
    new Chart(statusCanvas, {
      type: "pie",
      data: {
        labels: data.by_status.labels,
        datasets: [
          {
            data: data.by_status.counts,
            backgroundColor: ["#dc2626", "#d97706", "#16a34a"],
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } },
        },
      },
    });
  }

  // 4. Repeat Complaint Statistics (Stacked Bar by Category)
  const repeatCanvas = document.getElementById("repeatChart");
  if (repeatCanvas) {
    new Chart(repeatCanvas, {
      type: "bar",
      data: {
        labels: data.repeat_stats.category_labels,
        datasets: [
          {
            label: "Repeat / Recurring",
            data: data.repeat_stats.repeat_counts,
            backgroundColor: "#dc2626",
            borderRadius: 4,
          },
          {
            label: "Single Occurrence",
            data: data.repeat_stats.single_counts,
            backgroundColor: "#93c5fd",
            borderRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, padding: 12 } },
        },
        scales: {
          x: { stacked: true },
          y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
        },
      },
    });
  }
});
