// ── Tab Switching ──────────────────────────────────────────────
function showTab(name, el) {
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  const target = document.getElementById('tab-' + name);
  if (target) target.classList.add('active');
  if (el) el.classList.add('active');
  if (name === 'progress') initCharts();
}

// ── Charts ─────────────────────────────────────────────────────
let chartsInit = false;

function initCharts() {
  if (chartsInit) return;
  chartsInit = true;

  const noData = !LOG_DATES || LOG_DATES.length === 0;
  const labels = noData ? ['No data yet'] : LOG_DATES.map((d, i) => 'Day ' + (i + 1));

  // Weight Chart
  const wCtx = document.getElementById('weightChart');
  if (wCtx) {
    new Chart(wCtx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [{
          label: 'Weight (kg)',
          data: noData ? [0] : LOG_WEIGHTS,
          borderColor: '#1D9E75',
          backgroundColor: 'rgba(29,158,117,0.12)',
          tension: 0.35,
          pointRadius: 5,
          pointBackgroundColor: '#1D9E75',
          fill: true,
          borderWidth: 2,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: false, grid: { color: 'rgba(0,0,0,0.05)' } },
          x: { grid: { display: false } }
        }
      }
    });
  }

  // Calorie Chart
  const cCtx = document.getElementById('calChart');
  if (cCtx) {
    new Chart(cCtx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Calories Eaten',
            data: noData ? [0] : LOG_CALS,
            backgroundColor: 'rgba(29,158,117,0.7)',
            borderRadius: 6,
          },
          {
            label: 'Target',
            data: labels.map(() => GOAL_CAL),
            type: 'line',
            borderColor: '#E24B4A',
            backgroundColor: 'transparent',
            borderWidth: 2,
            borderDash: [6, 4],
            pointRadius: 0,
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.05)' } },
          x: { grid: { display: false } }
        }
      }
    });
  }
}

// ── Auto-highlight choice cards on register page ───────────────
document.querySelectorAll('.choice-card input[type=radio]').forEach(radio => {
  radio.addEventListener('change', () => {
    const name = radio.getAttribute('name');
    document.querySelectorAll(`.choice-card input[name="${name}"]`).forEach(r => {
      r.closest('.choice-card').style.borderColor = '';
      r.closest('.choice-card').style.background = '';
    });
    if (radio.checked) {
      radio.closest('.choice-card').style.borderColor = '#1D9E75';
      radio.closest('.choice-card').style.background = '#E1F5EE';
    }
  });
});

// ── Auto-dismiss alerts ────────────────────────────────────────
document.querySelectorAll('.alert').forEach(a => {
  setTimeout(() => { a.style.opacity = '0'; a.style.transition = 'opacity 0.5s'; setTimeout(() => a.remove(), 500); }, 4000);
});
