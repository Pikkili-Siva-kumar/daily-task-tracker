// Daily Task Tracker – front-end behaviour (vanilla JS, no build step).

// ---------- Dark mode (preference stored in localStorage) ----------
const themeBtn = document.getElementById('theme-toggle');
function setThemeIcon() {
  themeBtn.textContent = document.documentElement.dataset.theme === 'dark' ? '☀️' : '🌙';
}
themeBtn.addEventListener('click', () => {
  const dark = document.documentElement.dataset.theme !== 'dark';
  if (dark) document.documentElement.dataset.theme = 'dark';
  else delete document.documentElement.dataset.theme;
  try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch (e) {}
  setThemeIcon();
});
setThemeIcon();

// ---------- Small fetch helper ----------
async function postJSON(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    keepalive: true,   // lets a save finish even if the user navigates away
  });
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
  return res.json();
}

// ---------- Dashboard: AJAX status + step updates ----------
const taskList = document.querySelector('.task-list');
if (taskList) {
  const date = taskList.dataset.date;

  function updateProgress({ done, total, pct }) {
    document.getElementById('progress-text').textContent = `${done}/${total} done – ${pct}%`;
    document.getElementById('progress-fill').style.width = pct + '%';
  }

  function showStatus(card, status) {
    card.className = card.className.replace(/status-\S+/, 'status-' + status);
    card.querySelector('.status-tag').textContent =
      status.replace('_', ' ').replace(/^\w/, c => c.toUpperCase());
    card.querySelector('.task-done').checked = status === 'done';
  }

  async function setStatus(card, status) {
    try {
      const data = await postJSON(`/api/log/${card.dataset.logId}/status`, { status });
      showStatus(card, data.status);
      updateProgress(data);
    } catch (err) {
      alert('Could not save. Please try again.');
      location.reload();   // resync the page with the server
    }
  }

  // One delegated listener handles every card.
  taskList.addEventListener('click', e => {
    const btn = e.target.closest('button[data-status]');
    if (btn) setStatus(btn.closest('.task-card'), btn.dataset.status);
  });

  taskList.addEventListener('change', async e => {
    const card = e.target.closest('.task-card');
    if (e.target.classList.contains('task-done')) {
      setStatus(card, e.target.checked ? 'done' : 'pending');
    } else if (e.target.classList.contains('step-check')) {
      try {
        const data = await postJSON(`/api/step/${e.target.dataset.stepId}/toggle`,
                                    { date, is_done: e.target.checked });
        if (data.status) showStatus(card, data.status);
      } catch (err) {
        e.target.checked = !e.target.checked;   // revert on failure
        alert('Could not save the step.');
      }
    }
  });

  // ---------- Browser notifications at each task's start time ----------
  // Works only while this page is open (no service worker / push server).
  const notifyBtn = document.getElementById('notify-btn');
  function scheduleReminders() {
    const now = new Date();
    document.querySelectorAll('.task-card').forEach(card => {
      if (/status-(done|skipped)/.test(card.className)) return;
      const [h, m] = card.dataset.start.split(':').map(Number);
      const at = new Date(); at.setHours(h, m, 0, 0);
      const ms = at - now;
      if (ms > 0) setTimeout(() => {
        new Notification('⏰ Time to start', { body: `${card.dataset.title} starts now (${card.dataset.start})` });
      }, ms);
    });
  }
  if (notifyBtn && 'Notification' in window) {
    if (Notification.permission === 'granted') scheduleReminders();
    else if (Notification.permission === 'default') {
      notifyBtn.hidden = false;
      notifyBtn.addEventListener('click', async () => {
        if (await Notification.requestPermission() === 'granted') scheduleReminders();
        notifyBtn.hidden = true;
      });
    }
  }
}

// ---------- Work notes & journal: autosave while typing ----------
// Any <textarea data-autosave="URL" data-field="key"> saves itself 700 ms after
// the user stops typing (and immediately on blur). data-date is sent if present.
document.querySelectorAll('textarea[data-autosave]').forEach(box => {
  const status = box.nextElementSibling;
  let timer = null;
  let saved = box.value;

  async function save() {
    clearTimeout(timer);
    if (box.value === saved) return;            // nothing new to save
    const value = box.value;
    const body = { [box.dataset.field]: value };
    if (box.dataset.date) body.date = box.dataset.date;
    try {
      await postJSON(box.dataset.autosave, body);
      saved = value;
      status.textContent = 'Saved ✓';
      status.className = 'save-status ok';
    } catch (err) {
      status.textContent = 'Not saved – check connection';
      status.className = 'save-status error';
    }
  }

  box.addEventListener('input', () => {
    status.textContent = 'Saving…';
    status.className = 'save-status';
    clearTimeout(timer);
    timer = setTimeout(save, 700);
  });
  box.addEventListener('blur', save);
});

// ---------- Task form: dynamic steps + show/hide repeat fields ----------
const stepsBox = document.getElementById('steps');
if (stepsBox) {
  const tpl = document.getElementById('step-template');
  document.getElementById('add-step').addEventListener('click', () => {
    stepsBox.appendChild(tpl.content.cloneNode(true));
    stepsBox.lastElementChild.querySelector('[name=step_text]').focus();
  });
  stepsBox.addEventListener('click', e => {
    if (e.target.classList.contains('remove-step')) e.target.closest('.step-row').remove();
  });

  const repeat = document.getElementById('repeat_type');
  function toggleRepeatFields() {
    document.querySelectorAll('[data-show-for]').forEach(el => {
      el.hidden = el.dataset.showFor !== repeat.value;
    });
  }
  repeat.addEventListener('change', toggleRepeatFields);
  toggleRepeatFields();
}
