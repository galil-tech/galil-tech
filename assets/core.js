// assets/core.js — גדלים למחר | תשתית משותפת לכל הלומדות
// גרסה 1.0 | RTL | Vanilla JS | localStorage only
'use strict';

// ── NAMESPACE ──────────────────────────────────────────────────────────────
const GC = window.GC || {};
window.GC = GC;

// ── HARD CAP: אין אפשרות לצבור מעבר למקסימום הידוע של שיעור ─────────────────
// עוטף localStorage.setItem גלובלית (לא רק GC.addLeaves) - כי רוב הלומדות (02-17)
// עדיין כותבות ל-ls{N} דרך addLv המקומי שלהן, לא רק דרך GC.addLeaves. בלי זה, אפשר
// לחזור על אותו שיעור שוב ושוב ולצבור עלים ללא הגבלה. הבדיקה מול GC.LESSON_MAX
// נעשית בזמן קריאה (lazy) כדי לא תלוי בסדר טעינה מול assets/points.config.js.
(function () {
  const _origSetItem = localStorage.setItem.bind(localStorage);
  localStorage.setItem = function (key, value) {
    const m = /^ls(\d+)$/.exec(key);
    if (m && GC.LESSON_MAX && GC.LESSON_MAX[m[1]]) {
      const cap = GC.LESSON_MAX[m[1]];
      const num = parseInt(value, 10);
      if (!isNaN(num) && num > cap) value = String(cap);
    }
    return _origSetItem(key, value);
  };
})();

// ── STATE (set by initLesson) ──────────────────────────────────────────────
GC._steps   = 6;
GC._cur     = 1;
GC._maxR    = 1;   // maxReached
GC._lid     = null; // lessonId
GC._lv      = 0;
GC._mascMsg = {};
GC._cascades= {};
GC._mascTimer = null;

// ── DEFAULTS (overridden by points.config.js if loaded) ───────────────────
if (!GC.LEVELS) GC.LEVELS = [
  [0,'🌱 זרע'],[150,'🌿 שתיל'],[400,'🌳 צמח צעיר'],[700,'🌻 פורח'],[1050,'🏆 חקלאי העתיד'],
];
if (!GC.POINTS) GC.POINTS = { quiz_correct:5 };

// ── MSK (Minimum Sensational Kit) ─────────────────────────────────────────
GC._msk = null;
GC._loadMSK = function() {
  if (GC._msk) return GC._msk;
  try { GC._msk = JSON.parse(localStorage.getItem('gc_msk') || '{"K":0,"S":0,"M":0,"streak":0,"combo":0,"lastLesson":0}'); }
  catch(e) { GC._msk = {K:0,S:0,M:0,streak:0,combo:0,lastLesson:0}; }
  return GC._msk;
};
GC._saveMSK = function() {
  localStorage.setItem('gc_msk', JSON.stringify(GC._msk));
};
GC.trackMSK = function(axis) {
  const m = GC._loadMSK();
  if (axis === 'K' || axis === 'S' || axis === 'M') m[axis] = (m[axis]||0) + 1;
  GC._saveMSK();
};
GC.getMSK = function() { return GC._loadMSK(); };

// ── INIT ───────────────────────────────────────────────────────────────────
GC.initLesson = function(opts) {
  const o = opts || {};
  GC._steps   = o.steps    || 6;
  GC._lid     = o.lessonId || null;
  GC._mascMsg = o.mascotMessages || {};
  GC._cascades= o.cascades || {};
  GC._lv      = GC._lid ? parseInt(localStorage.getItem('ls' + GC._lid) || '0') : 0;

  // Build step dots
  const dotsEl = document.getElementById('dots');
  if (dotsEl) {
    dotsEl.innerHTML = '';
    for (let i = 1; i <= GC._steps; i++) {
      const d = document.createElement('div');
      d.className = 'step-dot' + (i === 1 ? ' current' : '');
      d.title = 'שלב ' + i;
      d.onclick = () => { if (i <= GC._maxR) GC.goTo(i); };
      dotsEl.appendChild(d);
    }
  }

  // Initial display
  GC._syncLeafDisplay();
  GC._updateHeader();
  if (GC._mascMsg[1]) GC.mascotSay(GC._mascMsg[1], '🌱');
};

// ── NAVIGATION ─────────────────────────────────────────────────────────────
GC.goTo = function(n) {
  if (n < 1 || n > GC._steps) return;
  const prev = document.getElementById('step-' + GC._cur);
  if (prev) prev.classList.remove('active');
  GC._cur = n;
  if (GC._cur > GC._maxR) GC._maxR = GC._cur;
  const next = document.getElementById('step-' + GC._cur);
  if (next) next.classList.add('active');
  GC._renderDots();
  GC._updateHeader();
  window.scrollTo({ top: 0, behavior: 'smooth' });
  const msg = GC._mascMsg[n];
  if (msg) GC.mascotSay(msg, '🌱');
};

GC._updateHeader = function() {
  const pl = document.getElementById('plabel');
  if (pl) pl.textContent = 'שלב ' + GC._cur + ' מתוך ' + GC._steps;
  const pb = document.getElementById('pbar');
  if (pb) pb.style.width = Math.round((GC._cur / GC._steps) * 100) + '%';
};

GC._renderDots = function() {
  document.querySelectorAll('.step-dot').forEach((d, i) => {
    d.className = 'step-dot' +
      (i + 1 < GC._cur  ? ' done'    : '') +
      (i + 1 === GC._cur ? ' current' : '');
  });
};

// ── LEAVES ─────────────────────────────────────────────────────────────────
GC.addLeaves = function(n, axis) {
  axis = axis || 'K';
  GC._lv += n;
  if (GC._lid) localStorage.setItem('ls' + GC._lid, GC._lv);
  GC._syncLeafDisplay();
  GC._leafBurst(n);
  GC.trackMSK(axis);
};

// Backward compat — called from inline onclick in lesson HTML
function addLv(n) { GC.addLeaves(n, 'K'); }

GC._syncLeafDisplay = function() {
  const lc  = document.getElementById('lc');
  const flv = document.getElementById('final-lv');
  if (lc)  lc.textContent  = GC._lv;
  if (flv) flv.textContent = GC._lv;
};

GC.getLeavesEarned = function() {
  let total = 0;
  for (let i = 1; i <= 17; i++) total += parseInt(localStorage.getItem('ls' + i) || '0');
  total += parseInt(localStorage.getItem('ls55') || '0'); // שיעור 5.5
  return total;
};

GC.getLeavesBalance = function() {
  return Math.max(0, GC.getLeavesEarned() - parseInt(localStorage.getItem('leaves_spent') || '0'));
};

GC._leafBurst = function(n) {
  const count = Math.min(n, 8);
  for (let i = 0; i < count; i++) {
    const el = document.createElement('div');
    el.className = 'leaf-burst';
    el.textContent = '🌿';
    el.style.left = (20 + Math.random() * 60) + 'vw';
    el.style.top  = (15 + Math.random() * 50) + 'vh';
    el.style.setProperty('--tx', (Math.random() * 120 - 60) + 'px');
    el.style.setProperty('--ty', (-80 - Math.random() * 80) + 'px');
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 950);
  }
};

GC.showTotals = function() {
  const earned = GC.getLeavesEarned();
  const lvl = GC.LEVELS.filter(l => earned >= l[0]).pop();
  const elT = document.getElementById('total-leaves-display');
  const elL = document.getElementById('total-level');
  if (elT) elT.textContent = earned;
  if (elL) elL.textContent = lvl[1] + ' (' + earned + ' עלים)';
};

// ── QUIZ ───────────────────────────────────────────────────────────────────
// Called from inline onclick: ansQ(this, true/false, 'qid')
function ansQ(el, correct, qid) {
  const container = document.getElementById(qid);
  if (!container || container.dataset.done) return;
  container.dataset.done = '1';
  container.querySelectorAll('.quiz-opt').forEach(o => o.style.pointerEvents = 'none');
  el.classList.add(correct ? 'correct' : 'wrong');
  if (!correct) {
    const c = container.querySelector('[data-correct="true"]');
    if (c) c.classList.add('correct');
  }
  const fb = document.getElementById('fb-' + qid);
  if (fb) {
    fb.className = 'mt-3 rounded-xl p-4 text-sm ' +
      (correct ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-800');
    fb.textContent = correct ? '✅ מצוין! +5 עלים 🌿' : '❌ לא בדיוק – תשובה נכונה מסומנת בירוק';
    fb.classList.remove('hidden');
  }
  if (correct) GC.addLeaves(GC.POINTS.quiz_correct || 5, 'K');
  // Run lesson-registered cascade
  const casc = GC._cascades[qid];
  if (casc) casc(correct);
}

GC.registerCascades = function(cascadesObj) {
  GC._cascades = Object.assign(GC._cascades, cascadesObj);
};

// ── MASCOT ─────────────────────────────────────────────────────────────────
GC.mascotSay = function(msg, emoji) {
  const m = document.getElementById('mascot');
  const b = document.getElementById('mascot-bubble');
  if (!m || !b) return;
  if (emoji) m.textContent = emoji;
  b.textContent = msg;
  b.classList.remove('hidden');
  m.classList.add('mascot-bounce');
  clearTimeout(GC._mascTimer);
  GC._mascTimer = setTimeout(() => {
    b.classList.add('hidden');
    m.classList.remove('mascot-bounce');
  }, 5000);
};

// ── TUTORIAL ───────────────────────────────────────────────────────────────
// מנוע spotlight גנרי מבוסס-מסקוט, לשימוש חוזר בכל פיצ'ר חדש (לא רק שיעור 1).
// לא בונה UI חדש - משתמש ב-#mascot/#mascot-bubble הקיימים, רק מגדיל את הבועה
// ומאפשר בה קליק (pointer-events:auto) בזמן הטutorial. חסימת המסך נעשית ע"י 4
// מלבנים כהים סביב האלמנט המודגש (לא מסכה/clip-path) - כך שהחור עצמו הוא "אין
// שם שום אלמנט", והקליק על האלמנט המודגש עצמו מגיע אליו ישירות בלי יירוט
// (חשוב לצעד wait:'click' על כפתור עם onclick קיים - לא שוברים אותו).
GC.Tutorial = (function () {
  let steps = [], idx = 0, tutId = null, dom = null, resizeHandler = null;
  let curTarget = null, curClickHandler = null;
  let mascotPrevZ = '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[<>&"]/g, c => ({ '<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;' }[c]));
  }

  function buildOverlay() {
    if (dom) return;
    const mk = () => {
      const d = document.createElement('div');
      d.style.cssText = 'position:fixed;background:rgba(0,0,0,.62);z-index:9990;pointer-events:auto;';
      document.body.appendChild(d);
      return d;
    };
    dom = { top: mk(), bottom: mk(), left: mk(), right: mk() };
    dom.ring = document.createElement('div');
    dom.ring.style.cssText = 'position:fixed;z-index:9991;border:3px solid #a3e635;border-radius:14px;box-shadow:0 0 0 4px rgba(163,230,53,.35);pointer-events:none;display:none;';
    document.body.appendChild(dom.ring);
    dom.skip = document.createElement('button');
    dom.skip.type = 'button';
    dom.skip.textContent = 'דלג ✕';
    dom.skip.style.cssText = 'position:fixed;top:14px;left:14px;z-index:9995;background:white;color:#166534;font-family:Heebo,sans-serif;font-weight:800;font-size:.8rem;padding:8px 16px;border:none;border-radius:20px;cursor:pointer;box-shadow:0 2px 10px rgba(0,0,0,.25);';
    dom.skip.onclick = function () { GC.Tutorial.skip(); };
    document.body.appendChild(dom.skip);

    // המסקוט חייב לצייר מעל המלבנים הכהים (שהם z-index:9990) כדי שהבועה תיראה ותהיה לחיצה
    const wrap = document.getElementById('mascot-wrap');
    if (wrap) { mascotPrevZ = wrap.style.zIndex || ''; wrap.style.zIndex = '9996'; }
  }

  function placeHole(rect) {
    const vw = window.innerWidth, vh = window.innerHeight;
    if (!rect) {
      Object.assign(dom.top.style,    { top:'0px', left:'0px', width:vw+'px', height:vh+'px' });
      Object.assign(dom.bottom.style, { width:'0px', height:'0px' });
      Object.assign(dom.left.style,   { width:'0px', height:'0px' });
      Object.assign(dom.right.style,  { width:'0px', height:'0px' });
      dom.ring.style.display = 'none';
      return;
    }
    const pad = 8;
    const t = Math.max(rect.top - pad, 0), b = Math.min(rect.bottom + pad, vh);
    const l = Math.max(rect.left - pad, 0), r = Math.min(rect.right + pad, vw);
    Object.assign(dom.top.style,    { top:'0px', left:'0px', width:vw+'px', height:t+'px' });
    Object.assign(dom.bottom.style, { top:b+'px', left:'0px', width:vw+'px', height:Math.max(vh-b,0)+'px' });
    Object.assign(dom.left.style,   { top:t+'px', left:'0px', width:l+'px', height:(b-t)+'px' });
    Object.assign(dom.right.style,  { top:t+'px', left:r+'px', width:Math.max(vw-r,0)+'px', height:(b-t)+'px' });
    Object.assign(dom.ring.style,   { top:t+'px', left:l+'px', width:(r-l)+'px', height:(b-t)+'px', display:'block' });
  }

  function clearTargetListener() {
    if (curTarget && curClickHandler) curTarget.removeEventListener('click', curClickHandler);
    curTarget = null; curClickHandler = null;
  }

  function renderStep() {
    const step = steps[idx];
    if (!step) { finish(); return; }
    clearTargetListener();
    const target = step.target ? document.querySelector(step.target) : null;
    if (target && target.scrollIntoView) target.scrollIntoView({ block: 'center', behavior: 'auto' });
    placeHole(target ? target.getBoundingClientRect() : null);

    const m = document.getElementById('mascot');
    const b = document.getElementById('mascot-bubble');
    if (m && step.emoji) m.textContent = step.emoji;
    if (b) {
      clearTimeout(GC._mascTimer); // לא לתת ל-mascotSay הרגיל לסגור את הבועה מתחת לרגלינו
      b.style.pointerEvents = 'auto';
      b.style.maxWidth = '260px';
      b.classList.remove('hidden');
      if (m) m.classList.add('mascot-bounce');
      // wait:'click' עם target - חייבים גם כפתור מילוט ("הבנתי, אמשיך לבד"), כדי שתלמיד/ה
      // שלא מוצא/ת את האלמנט (או במורה - שרק סוקר/ת ולא באמת רוצה ללחוץ) לא ייתקע/תיתקע.
      // הכפתור לא מחליף את הקליק על היעד - שניהם מקדמים לצעד הבא, כל אחד בדרכו.
      const isClickWait = step.wait === 'click' && !!target;
      const btnLabel = isClickWait ? 'הבנתי, אמשיך לבד ←' : 'הבנתי ←';
      const btnStyle = isClickWait
        ? 'margin-top:10px;background:transparent;color:#166534;border:1px solid #166534;padding:6px 12px;border-radius:12px;font-weight:800;cursor:pointer;font-size:.72rem;'
        : 'margin-top:10px;background:#166534;color:white;border:none;padding:8px 16px;border-radius:12px;font-weight:800;cursor:pointer;font-size:.85rem;';
      b.innerHTML = '<div>' + esc(step.text) + '</div>' +
        '<button id="gc-tut-next" style="' + btnStyle + '">' + btnLabel + '</button>';
      document.getElementById('gc-tut-next').onclick = function () { next(); };
      if (isClickWait) {
        curClickHandler = function () { next(); };
        curTarget = target;
        target.addEventListener('click', curClickHandler);
      }
    }
  }

  function next() { idx++; renderStep(); }

  function teardown() {
    clearTargetListener();
    if (resizeHandler) {
      window.removeEventListener('resize', resizeHandler);
      window.removeEventListener('scroll', resizeHandler);
      resizeHandler = null;
    }
    if (dom) {
      [dom.top, dom.bottom, dom.left, dom.right, dom.ring, dom.skip].forEach(el => el && el.remove());
      dom = null;
    }
    const wrap = document.getElementById('mascot-wrap');
    if (wrap) wrap.style.zIndex = mascotPrevZ;
    const b = document.getElementById('mascot-bubble');
    if (b) { b.style.pointerEvents = ''; b.style.maxWidth = ''; b.classList.add('hidden'); }
    const m = document.getElementById('mascot');
    if (m) m.classList.remove('mascot-bounce');
  }

  function finish() {
    if (tutId) localStorage.setItem('gc_tutorial_' + tutId, '1');
    teardown();
  }

  return {
    start: function (id, stepList) {
      if (!id || !stepList || !stepList.length) return;
      if (localStorage.getItem('gc_tutorial_' + id) === '1') return;
      tutId = id; steps = stepList; idx = 0;
      buildOverlay();
      resizeHandler = function () {
        const step = steps[idx];
        const target = step && step.target ? document.querySelector(step.target) : null;
        placeHole(target ? target.getBoundingClientRect() : null);
      };
      window.addEventListener('resize', resizeHandler);
      window.addEventListener('scroll', resizeHandler, { passive: true });
      renderStep();
    },
    skip: function () { finish(); },
    done: function () { finish(); },
  };
})();

// ── REVEAL ─────────────────────────────────────────────────────────────────
GC.reveal = function(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('show');
};

// ── DRAG-DROP TOUCH UTILS ──────────────────────────────────────────────────
// Attach touch events to all .drag-item elements in the page
// Each lesson registers its own dropFn(e, zone) and dropZone selector
GC.initTouch = function(dragSelector, dropZoneSelector, dropFn) {
  document.addEventListener('dragstart', e => {
    if (e.target.matches(dragSelector)) GC._dragSrc = e.target;
  });

  document.querySelectorAll(dragSelector).forEach(el => {
    el.addEventListener('touchstart', e => {
      GC._touchSrc = e.currentTarget;
      e.currentTarget.style.opacity = '0.6';
    }, { passive: true });

    el.addEventListener('touchmove', e => {
      e.preventDefault();
      const t = e.touches[0];
      document.querySelectorAll(dropZoneSelector).forEach(z => z.classList.remove('drag-over'));
      const found = document.elementFromPoint(t.clientX, t.clientY);
      if (found) {
        const z = found.closest(dropZoneSelector);
        if (z) z.classList.add('drag-over');
      }
    }, { passive: false });

    el.addEventListener('touchend', e => {
      if (GC._touchSrc) GC._touchSrc.style.opacity = '';
      const t = e.changedTouches[0];
      const found = document.elementFromPoint(t.clientX, t.clientY);
      const zone = found ? found.closest(dropZoneSelector) : null;
      if (zone && dropFn) dropFn({ preventDefault: () => {} }, zone);
      document.querySelectorAll(dropZoneSelector).forEach(z => z.classList.remove('drag-over'));
      GC._touchSrc = null;
    });
  });
};

GC._dragSrc  = null;
GC._touchSrc = null;

// Generic drop helper — handles drag-over cleanup + correct/wrong visual
GC.handleDrop = function(e, zone, correctVal, onCorrect, onWrong) {
  e.preventDefault();
  zone.classList.remove('drag-over');
  if (zone.dataset.filled) return false;
  const src = GC._dragSrc || GC._touchSrc;
  if (!src) return false;
  const val = src.dataset.val;
  const ok = (val === correctVal) || (typeof correctVal === 'function' && correctVal(val, zone));
  if (ok) {
    zone.dataset.filled = '1';
    zone.classList.add('correct-drop');
    if (onCorrect) onCorrect(src, zone, val);
    src.classList.add('used');
  } else {
    zone.classList.add('wrong-drop');
    setTimeout(() => zone.classList.remove('wrong-drop'), 400);
    if (onWrong) onWrong(src, zone, val);
  }
  GC._dragSrc = null;
  GC._touchSrc = null;
  return ok;
};

// ── PASSPORT ───────────────────────────────────────────────────────────────
GC.savePassport = function(key, data) {
  try {
    const p = JSON.parse(localStorage.getItem('passport1') || '{}');
    p[key] = data;
    localStorage.setItem('passport1', JSON.stringify(p));
  } catch(e) {}
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
};

GC.getPassport = function(key) {
  try {
    const p = JSON.parse(localStorage.getItem('passport1') || '{}');
    return key !== undefined ? p[key] : p;
  } catch(e) { return key !== undefined ? null : {}; }
};

// ── OPEN ANSWERS ───────────────────────────────────────────────────────────
// שמירה גנרית לשדות טקסט חופשי (בלי כפתור "שמור" ייעודי) — כתובים ל-passport1
// גם תחת answers[key] (עם timestamp, לתצוגת מורה) וגם כשדה שטוח passport1[key],
// כדי שקוד קיים שכבר קורא p.name/p.why/וכו' ימשיך לעבוד בלי שינוי.
GC.saveOpenAnswer = function(key, text) {
  try {
    const p = JSON.parse(localStorage.getItem('passport1') || '{}');
    if (!p.answers) p.answers = {};
    p.answers[key] = { text: text, ts: Date.now() };
    p[key] = text;
    localStorage.setItem('passport1', JSON.stringify(p));
  } catch(e) {}
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
};

GC.getOpenAnswer = function(key) {
  const p = GC.getPassport();
  if (!p) return '';
  if (p.answers && p.answers[key] && p.answers[key].text) return p.answers[key].text;
  return p[key] || '';
};

// מאתר כל [data-answer-key] בעמוד, ממלא ערך קיים ושומר אוטומטית ב-input (debounce
// 1.2 שניות) וב-blur — כדי שתשובות לא יאבדו גם אם התלמיד/ה לא לוחצ/ת על כפתור "שמור".
GC.bindOpenAnswers = function() {
  document.querySelectorAll('[data-answer-key]').forEach(function(el) {
    const key = el.dataset.answerKey;
    const existing = GC.getOpenAnswer(key);
    if (existing && !el.value) el.value = existing;
    let t = null;
    el.addEventListener('input', function() {
      clearTimeout(t);
      t = setTimeout(function() { GC.saveOpenAnswer(key, el.value.trim()); }, 1200);
    });
    el.addEventListener('blur', function() {
      clearTimeout(t);
      GC.saveOpenAnswer(key, el.value.trim());
    });
  });
};

// Append to array in passport (for measurement history)
GC.pushPassport = function(key, entry) {
  try {
    const p = JSON.parse(localStorage.getItem('passport1') || '{}');
    if (!Array.isArray(p[key])) p[key] = [];
    p[key].push(entry);
    localStorage.setItem('passport1', JSON.stringify(p));
  } catch(e) {}
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
};

// ── STUDENT NAME ───────────────────────────────────────────────────────────
GC.getStudentName = function() {
  return localStorage.getItem('studentName') || GC.getPassport('name') || 'תלמיד';
};

// ── SHOW / HIDE BUTTON ─────────────────────────────────────────────────────
GC.showBtn = function(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('hidden');
};
GC.hideBtn = function(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('hidden');
};

// ────────────────────────────────────────────────────────────────────────────
// ██████████████████████████  P H A S E  2  ████████████████████████████████
// ────────────────────────────────────────────────────────────────────────────

// ── P2.2 · COMBO MULTIPLIER ────────────────────────────────────────────────
GC._combo = 0;
GC._comboMult = function() {
  if (GC._combo >= 5) return 2;
  if (GC._combo >= 3) return 1.5;
  return 1;
};
GC._showComboToast = function(combo, mult) {
  const msgs = { 3:'🔥 Combo ×3! +50%', 4:'🔥🔥 Combo ×4! +50%', 5:'🚀 Combo ×5! DOUBLE!' };
  const colors = { 3:'#f59e0b', 4:'#ef4444', 5:'#7c3aed' };
  const t = document.createElement('div');
  t.style.cssText = `position:fixed;top:80px;left:50%;transform:translateX(-50%);background:${colors[combo]||'#ef4444'};color:white;font-family:Heebo,sans-serif;font-weight:900;font-size:1.1rem;padding:12px 28px;border-radius:24px;z-index:9999;animation:gc-fadeUp .3s ease;box-shadow:0 4px 24px rgba(0,0,0,.25);pointer-events:none;`;
  t.textContent = msgs[combo] || `🔥 Combo ×${combo}! DOUBLE!`;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 1800);
  GC.playSound('combo');
};

// Override ansQ to apply combo logic
const _ansQBase = ansQ;
ansQ = function(el, correct, qid) {
  // Update combo counter BEFORE base call (which calls addLeaves)
  if (correct) {
    GC._combo++;
    const mult = GC._comboMult();
    // Override points temporarily
    const base = GC.POINTS.quiz_correct || 5;
    const bonus = Math.round(base * mult) - base;
    // Call base — it adds `base` points
    _ansQBase(el, correct, qid);
    // Add bonus on top if combo > 1
    if (bonus > 0) GC.addLeaves(bonus, 'K');
    if (GC._combo >= 3) GC._showComboToast(GC._combo, mult);
  } else {
    GC._combo = 0;
    _ansQBase(el, correct, qid);
  }
  GC._checkAchievements();
};

// ── P2.6 · SOUND (Web Audio API, default OFF) ─────────────────────────────
GC._soundCtx = null;
GC.soundOn = JSON.parse(localStorage.getItem('gc_sound') || 'false');

GC._getAudioCtx = function() {
  if (!GC._soundCtx) {
    try { GC._soundCtx = new (window.AudioContext || window.webkitAudioContext)(); } catch(e) {}
  }
  return GC._soundCtx;
};

GC.playSound = function(type) {
  if (!GC.soundOn) return;
  const ctx = GC._getAudioCtx();
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.connect(gain); gain.connect(ctx.destination);
  const now = ctx.currentTime;
  if (type === 'leaf') {
    osc.frequency.setValueAtTime(523, now);
    osc.frequency.exponentialRampToValueAtTime(880, now + 0.15);
    gain.gain.setValueAtTime(0.18, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
    osc.start(now); osc.stop(now + 0.25);
  } else if (type === 'combo') {
    osc.frequency.setValueAtTime(440, now);
    osc.frequency.setValueAtTime(660, now + 0.08);
    osc.frequency.setValueAtTime(880, now + 0.16);
    gain.gain.setValueAtTime(0.15, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
    osc.start(now); osc.stop(now + 0.35);
  } else if (type === 'achievement') {
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(523, now);
    osc.frequency.setValueAtTime(659, now + 0.1);
    osc.frequency.setValueAtTime(784, now + 0.2);
    osc.frequency.setValueAtTime(1047, now + 0.3);
    gain.gain.setValueAtTime(0.2, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.55);
    osc.start(now); osc.stop(now + 0.55);
  }
};

GC.toggleSound = function() {
  GC.soundOn = !GC.soundOn;
  localStorage.setItem('gc_sound', GC.soundOn);
  const btn = document.getElementById('gc-sound-btn');
  if (btn) btn.textContent = GC.soundOn ? '🔊' : '🔇';
  if (GC.soundOn) GC.playSound('leaf');
};

GC._initSoundBtn = function() {
  const btn = document.createElement('button');
  btn.id = 'gc-sound-btn';
  btn.textContent = GC.soundOn ? '🔊' : '🔇';
  btn.title = 'הפעל/כבה סאונד';
  btn.style.cssText = 'position:fixed;top:68px;left:12px;z-index:60;background:white;border:2px solid #d1fae5;border-radius:50%;width:36px;height:36px;font-size:1rem;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 8px rgba(0,0,0,.1);';
  btn.onclick = GC.toggleSound;
  document.body.appendChild(btn);
};

// ── P2.5 · ACHIEVEMENTS ────────────────────────────────────────────────────
GC._achievementDefs = {
  'first_correct':  { title:'⭐ תשובה ראשונה נכונה!',      desc:'המסע מתחיל', key:'first_correct' },
  'combo_3':        { title:'🔥 Combo ×3!',                desc:'3 ברצף',      key:'combo_3' },
  'level_2':        { title:'🌿 עלית לרמה: שתיל!',         desc:'150+ עלים',   key:'level_2' },
  'level_3':        { title:'🌳 צמח צעיר!',                desc:'400+ עלים',   key:'level_3' },
  'level_4':        { title:'🌻 פורח!',                    desc:'700+ עלים',   key:'level_4' },
  'level_5':        { title:'🏆 חקלאי העתיד!',             desc:'1050+ עלים',  key:'level_5' },
  'all_steps':      { title:'📌 סיימת את כל השלבים!',      desc:'שיעור מלא',   key:'all_steps' },
};

GC._earnedAchievements = function() {
  return JSON.parse(localStorage.getItem('gc_achievements') || '{}');
};

GC._grantAchievement = function(key) {
  const all = GC._earnedAchievements();
  if (all[key]) return;
  all[key] = Date.now();
  localStorage.setItem('gc_achievements', JSON.stringify(all));
  const def = GC._achievementDefs[key];
  if (!def) return;
  GC._showAchievementToast(def);
  GC.playSound('achievement');
};

GC._showAchievementToast = function(def) {
  const t = document.createElement('div');
  t.style.cssText = 'position:fixed;top:16px;left:50%;transform:translateX(-50%) translateY(-80px);background:linear-gradient(135deg,#166534,#15803d);color:white;font-family:Heebo,sans-serif;padding:14px 24px;border-radius:20px;z-index:9999;box-shadow:0 8px 32px rgba(0,0,0,.25);text-align:center;min-width:200px;transition:transform .4s cubic-bezier(.34,1.56,.64,1);pointer-events:none;';
  t.innerHTML = `<div style="font-weight:900;font-size:1rem;">${def.title}</div><div style="font-size:.8rem;opacity:.8;margin-top:2px;">${def.desc}</div>`;
  document.body.appendChild(t);
  requestAnimationFrame(() => { t.style.transform = 'translateX(-50%) translateY(0)'; });
  setTimeout(() => {
    t.style.transform = 'translateX(-50%) translateY(-80px)';
    setTimeout(() => t.remove(), 400);
  }, 2800);
};

GC._checkAchievements = function() {
  const earned = GC.getLeavesEarned();
  const lvlIdx = GC.LEVELS.map(l=>l[0]).filter(t=>earned>=t).length - 1;
  const levelKeys = ['','','level_2','level_3','level_4','level_5'];
  if (levelKeys[lvlIdx]) GC._grantAchievement(levelKeys[lvlIdx]);
  if (GC._combo === 1) GC._grantAchievement('first_correct');
  if (GC._combo >= 3) GC._grantAchievement('combo_3');
  GC._checkStreak();
};

// ── P2.5 · STREAK ─────────────────────────────────────────────────────────
// Counts consecutive lessons (1→N) where ls{N} > 0
GC.getStreak = function() {
  let streak = 0;
  for (let i = 1; i <= 17; i++) {
    if (parseInt(localStorage.getItem('ls' + i) || '0') > 0) streak++;
    else break; // consecutive from the start
  }
  return streak;
};

GC._lastStreakBonus = -1;
GC._checkStreak = function() {
  const streak = GC.getStreak();
  // Bonus every 3 consecutive lessons
  const bonus = Math.floor(streak / 3);
  if (bonus > 0 && bonus !== GC._lastStreakBonus) {
    GC._lastStreakBonus = bonus;
    if (streak % 3 === 0) {
      // Just hit a new multiple of 3
      GC._showAchievementToast({
        title: `🔁 ${streak} שיעורים ברצף!`,
        desc: '+10 עלים בונוס'
      });
      // Add bonus directly (not via addLeaves to avoid recursion)
      if (GC._lid) {
        const cur = parseInt(localStorage.getItem('ls' + GC._lid) || '0');
        localStorage.setItem('ls' + GC._lid, cur + 10);
        GC._syncLeafDisplay();
      }
      GC.playSound('achievement');
    }
  }
};

// ── P2.1 · PLANT TWIN ──────────────────────────────────────────────────────
GC._plantEmojis = ['🌱','🌿','🌳','🌻','🌾'];
GC._plantTwinEl = null;
GC._lastInteraction = Date.now();
GC._inactivityTimer = null;

GC._initPlantTwin = function() {
  const p = GC.getPassport();
  const earned = GC.getLeavesEarned();
  const lvlIdx = Math.min(GC.LEVELS.map(l=>l[0]).filter(t=>earned>=t).length - 1, 4);
  const emoji = GC._plantEmojis[lvlIdx];
  const name = p.plantName || p.name || 'השתיל שלי';

  const wrap = document.createElement('div');
  wrap.id = 'gc-plant-twin';
  wrap.style.cssText = 'position:fixed;bottom:72px;left:8px;z-index:41;';
  wrap.innerHTML = `
    <div id="gc-pt-avatar" style="width:48px;height:48px;border-radius:50%;background:white;border:2.5px solid #d1fae5;display:flex;align-items:center;justify-content:center;font-size:1.6rem;cursor:pointer;box-shadow:0 2px 12px rgba(0,0,0,.1);transition:all .3s;user-select:none;" title="${name}">
      ${emoji}
    </div>
    <div id="gc-pt-tip" style="display:none;position:absolute;bottom:54px;left:0;background:white;border:2px solid #d1fae5;border-radius:14px;padding:10px 14px;min-width:150px;box-shadow:0 4px 20px rgba(0,0,0,.12);font-family:Heebo,sans-serif;">
      <div style="font-weight:900;font-size:.85rem;color:#166534;">${emoji} ${name}</div>
      <div id="gc-pt-earned" style="font-size:.75rem;color:#6b7280;margin-top:4px;">0 עלים 🌿</div>
      <div id="gc-pt-level" style="font-size:.75rem;color:#16a34a;"></div>
    </div>
    <div id="gc-pt-attention" style="display:none;position:absolute;bottom:54px;left:0;background:#fef3c7;border:2px solid #fbbf24;border-radius:12px;padding:8px 12px;min-width:140px;font-family:Heebo,sans-serif;font-size:.75rem;font-weight:700;color:#92400e;">
      💧 הצמח שלך צמא! בוא נמשיך...
    </div>
  `;
  document.body.appendChild(wrap);
  GC._plantTwinEl = wrap;

  const avatar = document.getElementById('gc-pt-avatar');
  const tip = document.getElementById('gc-pt-tip');
  avatar.addEventListener('click', () => {
    const att = document.getElementById('gc-pt-attention');
    if (att) att.style.display = 'none';
    tip.style.display = tip.style.display === 'none' ? 'block' : 'none';
    if (tip.style.display === 'block') GC._updatePlantTwinTip();
  });

  GC._updatePlantTwinTip();
  GC._startInactivityTimer();
};

GC._updatePlantTwinTip = function() {
  const earned = GC.getLeavesEarned();
  const lvlIdx = Math.min(GC.LEVELS.map(l=>l[0]).filter(t=>earned>=t).length - 1, 4);
  const emoji = GC._plantEmojis[lvlIdx];
  const level = GC.LEVELS[lvlIdx];
  const nxt = GC.LEVELS[lvlIdx + 1];

  const av = document.getElementById('gc-pt-avatar');
  if (av) av.textContent = emoji;
  const e = document.getElementById('gc-pt-earned');
  if (e) e.textContent = earned + ' עלים 🌿' + (nxt ? ` · עוד ${nxt[0]-earned} לרמה הבאה` : '');
  const l = document.getElementById('gc-pt-level');
  if (l) l.textContent = level[1];
};

GC._pulsePlantTwin = function() {
  const av = document.getElementById('gc-pt-avatar');
  if (!av) return;
  av.style.transform = 'scale(1.3)';
  av.style.borderColor = '#16a34a';
  setTimeout(() => { av.style.transform = 'scale(1)'; av.style.borderColor = '#d1fae5'; }, 400);
  GC._updatePlantTwinTip();
  GC._lastInteraction = Date.now();
};

GC._startInactivityTimer = function() {
  clearInterval(GC._inactivityTimer);
  GC._inactivityTimer = setInterval(() => {
    if (Date.now() - GC._lastInteraction > 180000) { // 3 minutes
      const att = document.getElementById('gc-pt-attention');
      const tip = document.getElementById('gc-pt-tip');
      if (att && tip && tip.style.display === 'none') {
        att.style.display = 'block';
        setTimeout(() => { if (att) att.style.display = 'none'; }, 5000);
      }
    }
  }, 30000);
};

// ── P2.3 · SIDE QUEST FRAMEWORK ───────────────────────────────────────────
GC._sideQuests = {};

GC.registerSideQuest = function(config) {
  // config: {id, title, description, reward, lessonId}
  GC._sideQuests[config.id] = config;
  const done = GC.getPassport('sideQuests') || {};
  if (!done[config.id]) GC._showSideQuestBanner(config);
};

GC._showSideQuestBanner = function(config) {
  const banner = document.createElement('div');
  banner.id = 'gc-sq-' + config.id;
  banner.style.cssText = 'position:fixed;bottom:130px;left:12px;z-index:42;background:white;border:2px solid #fbbf24;border-radius:14px;padding:10px 14px;max-width:200px;font-family:Heebo,sans-serif;box-shadow:0 4px 16px rgba(0,0,0,.12);cursor:pointer;';
  banner.innerHTML = `<div style="font-weight:900;font-size:.8rem;color:#92400e;">⚡ Side Quest</div><div style="font-size:.8rem;color:#374151;margin-top:2px;">${config.title}</div><div style="font-size:.7rem;color:#6b7280;margin-top:2px;">+${config.reward} עלים</div>`;
  banner.onclick = () => banner.remove();
  document.body.appendChild(banner);
  setTimeout(() => { if (banner.parentNode) banner.remove(); }, 8000);
};

GC.completeSideQuest = function(id) {
  const done = GC.getPassport('sideQuests') || {};
  if (done[id]) return;
  done[id] = Date.now();
  GC.savePassport('sideQuests', done);
  const config = GC._sideQuests[id];
  if (!config) return;
  GC.addLeaves(config.reward || 15, 'M');
  GC._showAchievementToast({ title:'⚡ Side Quest הושלם!', desc: config.title });
};

// ── HOOK: pulse PlantTwin & play sound on every addLeaves call ─────────────
const _addLeavesBase = GC.addLeaves.bind(GC);
GC.addLeaves = function(n, axis) {
  _addLeavesBase(n, axis);
  GC.playSound('leaf');
  GC._pulsePlantTwin();
  GC._checkAchievements();
  GC._lastInteraction = Date.now();
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
};

// ── AUTO-INIT P2 on DOMContentLoaded ──────────────────────────────────────
// Called automatically after initLesson; we hook into initLesson
const _initLessonBase = GC.initLesson.bind(GC);
GC.initLesson = function(opts) {
  _initLessonBase(opts);
  // P2 auto-inits (deferred so lesson HTML is fully ready)
  setTimeout(() => {
    GC._initPlantTwin();
    GC._initSoundBtn();
    // Auto-register side quest if questions.js is loaded
    if (typeof GC._autoRegisterSideQuest === 'function') GC._autoRegisterSideQuest(GC._lid);
  }, 100);
};

// ── P3.3 · ACCESSIBILITY — keyboard navigation for quiz options ────────────
// Called once per lesson page load; makes all .quiz-opt keyboard-accessible
GC._initA11y = function() {
  // Set up keyboard handling on existing quiz options
  document.querySelectorAll('.quiz-opt').forEach(el => {
    if (!el.getAttribute('tabindex')) el.setAttribute('tabindex', '0');
    el.setAttribute('role', 'button');
    el.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        el.click();
      }
    });
  });
  // Watch for new quiz opts added dynamically (e.g., bonus questions)
  const obs = new MutationObserver(muts => {
    muts.forEach(m => m.addedNodes.forEach(node => {
      if (node.nodeType !== 1) return;
      const opts = node.classList && node.classList.contains('quiz-opt') ? [node] : node.querySelectorAll ? node.querySelectorAll('.quiz-opt') : [];
      opts.forEach(el => {
        el.setAttribute('tabindex', '0');
        el.setAttribute('role', 'button');
        el.addEventListener('keydown', e => { if(e.key==='Enter'||e.key===' '){e.preventDefault();el.click();} });
      });
    }));
  });
  obs.observe(document.body, { childList: true, subtree: true });
  // Sound btn accessibility
  const sndBtn = document.getElementById('gc-sound-btn');
  if (sndBtn) { sndBtn.setAttribute('aria-label', 'הפעל/כבה סאונד'); sndBtn.setAttribute('role', 'button'); }
  // Plant twin accessibility
  const ptAvatar = document.getElementById('gc-pt-avatar');
  if (ptAvatar) ptAvatar.setAttribute('aria-label', 'צמח האווטאר שלי — לחץ לפרטים');
};

// Hook a11y init into initLesson
const _initLessonForA11y = GC.initLesson.bind(GC);
GC.initLesson = function(opts) {
  _initLessonForA11y(opts);
  setTimeout(() => GC._initA11y(), 200);
};

// ── GLOBAL WRAPPERS (backward compat for inline onclick handlers) ──────────
// These allow lesson HTML to keep: onclick="goTo(2)", onclick="mascotSay(...)", etc.
function goTo(n)               { GC.goTo(n); }
function mascotSay(msg, emoji) { GC.mascotSay(msg, emoji); }
// addLv and ansQ are already defined as globals above

// ── LESSON COMPLETION TRACKING (index.html sequential unlock, requested by user) ──
// רוב הלומדות (02-17) לא משתמשות ב-GC.goTo/GC._cur בפועל (יש להן goTo() מקומי משלהן,
// שדורס את זה של core.js) - לכן א"א להסתמך על state פנימי של core.js לדעת מתי לומדה
// "הסתיימה". הפתרון הגנרי שעובד לכל 17 הקבצים בלי לגעת בהם: כולם חולקים את אותה
// קונבנציית HTML (<div class="step-panel" id="step-N">, מחלקת .active על השלב הנוכחי,
// ראה build-lesson skill) - אז צופים ב-DOM עצמו, לא בקוד JS של כל שיעור.
(function () {
  const m = location.pathname.match(/lesson-0*(\d+)\.html/);
  if (!m) return;
  const lessonNum = parseInt(m[1], 10);

  function lastStepPanel() {
    let max = 0, maxEl = null;
    document.querySelectorAll('.step-panel[id^="step-"]').forEach((el) => {
      const n = parseInt(el.id.slice(5), 10);
      if (!isNaN(n) && n > max) { max = n; maxEl = el; }
    });
    return maxEl;
  }
  function showSessionEndBanner() {
    if (document.getElementById('gc-session-end-banner')) return;
    if (!(window.GC_ID && GC_ID.getIdentity && GC_ID.getIdentity())) return;
    const earned = parseInt(localStorage.getItem('ls' + lessonNum) || '0', 10);
    const isElTrack = /\/elementary(-bilingual)?\//.test(location.pathname);
    const tgt = window.GC && GC.LESSON_TARGET && GC.LESSON_TARGET[isElTrack ? 'elementary' : 'middle'];
    const max = (tgt && tgt[lessonNum]) || (window.GC && GC.LESSON_MAX && GC.LESSON_MAX[lessonNum]);
    const mastered = !max || earned >= max; // בלי GC.LESSON_MAX טעון - לא חוסמים, רק לא בודקים
    const b = document.createElement('div');
    b.id = 'gc-session-end-banner';
    b.style.cssText = 'position:fixed;bottom:60px;right:10px;z-index:9998;background:linear-gradient(135deg,#166534,#15803d);color:white;font-family:Heebo,sans-serif;font-size:.78rem;padding:10px 14px;border-radius:16px;box-shadow:0 4px 20px rgba(0,0,0,.2);direction:rtl;max-width:220px;line-height:1.5;';
    // השיעור הבא כבר נפתח (ראה check למטה). מקסימום העלים = גיימיפיקציה בלבד, לא חסם.
    // elementary/lessons/ יושב שתי רמות מתחת לשורש (lessons/ - רמה אחת).
    // השיעור הבא נפתח רק ע"י המדריך/ה (לוח המורה), לא בסיום השיעור.
    const isElementary = /\/elementary(-bilingual)?\//.test(location.pathname); // כולל המסלול הדו-לשוני
    const homeLink = '<a href="' + (isElementary ? '../../' : '../') + 'index.html#lessons-section" style="color:#d9f99d;font-weight:900;">לדף השיעורים ←</a>';
    const nextLine = lessonNum < 17
      ? '🔒 המורה יפתח את השיעור הבא. ' + homeLink
      : homeLink;
    const head = mastered
      ? '🏆 <b>כל הכבוד, עשיתם את המקסימום!</b>'
      : '🏁 <b>סיימתם את השיעור!</b><br>צברתם ' + earned + '/' + max + ' עלים - אפשר לחזור ולהשלים מתי שרוצים.';
    b.innerHTML = '<span id="gc-se-close" style="float:left;cursor:pointer;opacity:.7;padding-inline-start:6px;">✕</span>' +
      head + '<br>' + nextLine +
      '<br><span id="gc-se-btn" style="text-decoration:underline;cursor:pointer;opacity:.85;">🔄 לפנות את המחשב לתלמיד/ה הבא/ה</span>';
    document.body.appendChild(b);
    document.getElementById('gc-se-btn').onclick = function () {
      if (window.GC_ID && typeof GC_ID.logout === 'function') GC_ID.logout();
    };
    document.getElementById('gc-se-close').onclick = function () { b.remove(); };
  }
  function readPassport() {
    try { return JSON.parse(localStorage.getItem('passport1') || '{}') || {}; } catch (e) { return {}; }
  }
  function activeStep() {
    const el = document.querySelector('.step-panel.active[id^="step-"]');
    return el ? parseInt(el.id.slice(5), 10) || 0 : 0;
  }
  function check() {
    if (window.GC_LESSON_LOCKED) return; // כניסה ישירה לשיעור שעוד לא נפתח (sheets-sync.js)
    const el = lastStepPanel();
    if (el && el.classList.contains('active')) {
      const already = localStorage.getItem('lesson' + lessonNum + '_completed') === '1';
      localStorage.setItem('lesson' + lessonNum + '_completed', '1');
      // done נשמר גם ב-passport1 (מסונכרן) - כדי שבמחשב אחר השיעור ייחשב הושלם (pullMine)
      const p = readPassport();
      if (!(p.done && p.done[lessonNum])) {
        p.done = Object.assign({}, p.done, { [lessonNum]: 1 });
        localStorage.setItem('passport1', JSON.stringify(p));
      }
      // מסנכרן לגיליון (עלים/תשובות). לא פותח את השיעור הבא - רק המדריך/ה פותח/ת מלוח המורה.
      if (!already && window.GC_SYNC && typeof GC_SYNC.scheduleSync === 'function') GC_SYNC.scheduleSync();
      showSessionEndBanner();
    }
  }

  // ── מיקום אחרון: passport1.resume = {lesson, step, steps, ts} ──
  // נרשם מכל מעבר שלב (GC.goTo או goTo מקומי של הלומדה - צופים ב-.step-panel.active, כמו check).
  // נקרא כאן בטעינת הסקריפט, לפני שהלומדה מתחילה לזוז, כדי לשחזר את השלב פעם אחת.
  const resumeAtLoad = readPassport().resume || null;
  function recordResume() {
    if (window.GC_LESSON_LOCKED) return;
    const step = activeStep();
    const last = lastStepPanel();
    if (!step || !last) return;
    const p = readPassport();
    const r = p.resume;
    if (r && r.lesson === lessonNum && r.step === step) return;
    p.resume = { lesson: lessonNum, step: step, steps: parseInt(last.id.slice(5), 10), ts: Date.now() };
    localStorage.setItem('passport1', JSON.stringify(p));
    if (window.GC_SYNC && typeof GC_SYNC.scheduleSync === 'function') GC_SYNC.scheduleSync();
  }
  // שיעור שהושלם נפתח מההתחלה (לשיפור); שיעור באמצע - חוזרים לשלב שבו עצרו
  function restoreResume(tries) {
    const r = resumeAtLoad;
    if (!r || r.lesson !== lessonNum || !(r.step > 1)) return;
    if (localStorage.getItem('lesson' + lessonNum + '_completed') === '1') return;
    if (window.GC_LESSON_LOCKED) { // ממתינים להכרעת נעילת המורה (sheets-sync.js)
      if (tries < 16) setTimeout(function () { restoreResume(tries + 1); }, 500);
      return;
    }
    if (!document.getElementById('step-' + r.step) || activeStep() === r.step) return;
    if (typeof window.goTo === 'function') window.goTo(r.step); // goTo של הלומדה, או העוטף של GC.goTo
  }

  function start() {
    check(); // כבר על השלב האחרון בטעינה (למשל חוזרים אחרי שסיימו)
    const obs = new MutationObserver(function () { check(); recordResume(); });
    document.querySelectorAll('.step-panel').forEach((el) => {
      obs.observe(el, { attributes: true, attributeFilter: ['class'] });
    });
    // אחרי שהלומדה סיימה init (סקריפטים בסוף body רצים לפני load)
    const restore = function () { setTimeout(function () { restoreResume(0); }, 0); };
    if (document.readyState === 'complete') restore();
    else window.addEventListener('load', restore);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();

// ── PLANT PASSPORT · MEASUREMENTS (passport.html + "📔 מדידה לדרכון" בכל לומדה) ──
// כל המדידות במערך אחד passport1.measurements (אותו מבנה שהלומדות כבר כותבות:
// {lesson, height, leaves, color, obs, ph, ec, ts}). מדידה מהדרכון מוסיפה date (YYYY-MM-DD,
// אפשר רטרואקטיבית) ו-src:'passport'. ts = מזהה ייחודי. מחיקה רק למדידה מהדרכון, דרך
// passport1.measurements_del (מצבה) - כדי שהאיחוד בין מחשבים (mergePassport) לא יחזיר אותה.
// אין עלים על מדידה מהדרכון (החלטת בן 28.12.2026 - העלים מנותקים מהמדידה).
GC._readPassportObj = function () {
  try { return JSON.parse(localStorage.getItem('passport1') || '{}') || {}; } catch (e) { return {}; }
};
GC.isoDate = function (d) {
  d = d || new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
};
GC.measureDate = function (m) { return (m && m.date) || (m && m.ts ? GC.isoDate(new Date(m.ts)) : ''); };
GC.getMeasurements = function () {
  const p = GC._readPassportObj();
  const del = p.measurements_del || {};
  return (Array.isArray(p.measurements) ? p.measurements : [])
    .filter(function (m) { return m && !del[m.ts]; })
    .slice()
    .sort(function (a, b) { return GC.measureDate(a).localeCompare(GC.measureDate(b)) || (a.ts || 0) - (b.ts || 0); });
};
GC.addMeasurement = function (m) {
  m.ts = Date.now();
  m.src = 'passport';
  GC.pushPassport('measurements', m);
  return m;
};
// force = מדריך/ה (מחובר/ת במחשב הזה) - מותר למחוק גם מדידה מתוך לומדה
GC.deleteMeasurement = function (ts, force) {
  const p = GC._readPassportObj();
  const arr = Array.isArray(p.measurements) ? p.measurements : [];
  const m = arr.find(function (x) { return x && x.ts === ts; });
  if (!m || (m.src !== 'passport' && !force)) return false; // מדידה מתוך לומדה לא נמחקת
  p.measurements = arr.filter(function (x) { return !x || x.ts !== ts; });
  p.measurements_del = Object.assign({}, p.measurements_del, { [ts]: 1 });
  localStorage.setItem('passport1', JSON.stringify(p));
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
  return true;
};
// תיקון מדידה (מדריך/ה במחשב של התלמיד/ה): ets = זמן העריכה - גובר באיחוד בין מחשבים
GC.updateMeasurement = function (ts, fields) {
  const p = GC._readPassportObj();
  const arr = Array.isArray(p.measurements) ? p.measurements : [];
  const i = arr.findIndex(function (x) { return x && x.ts === ts; });
  if (i === -1) return false;
  arr[i] = Object.assign({}, arr[i], fields, { ets: Date.now(), by: 'teacher' });
  p.measurements = arr;
  localStorage.setItem('passport1', JSON.stringify(p));
  if (window.GC_SYNC) GC_SYNC.scheduleSync();
  return true;
};
GC.PLANT_LOOKS = [
  { val: 'green',  label: '🟢 ירוק ובריא' },
  { val: 'light',  label: '🟡 ירוק בהיר' },
  { val: 'yellow', label: '🔴 מצהיב' },
  { val: 'spots',  label: '🟠 יש כתמים' },
];
GC.lookLabel = function (v) {
  if (!v) return '';
  const f = GC.PLANT_LOOKS.find(function (x) { return x.val === v; });
  return f ? f.label : String(v); // ביסודי הערכים נשמרו כטקסט עברי
};
GC.lessonLabel = function (l) { return l ? 'שיעור ' + l : 'בלי שיעור'; };

GC._pmCss = function () {
  if (document.getElementById('gc-pm-css')) return;
  const s = document.createElement('style');
  s.id = 'gc-pm-css';
  s.textContent =
    '#gc-pm-ov{position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:10000;display:flex;align-items:center;justify-content:center;padding:12px;direction:rtl;font-family:Heebo,sans-serif}' +
    '#gc-pm{background:#fff;border-radius:20px;max-width:440px;width:100%;max-height:92vh;overflow:auto;padding:20px 22px;box-shadow:0 12px 40px rgba(0,0,0,.3)}' +
    '#gc-pm h2{font-weight:900;font-size:1.3rem;color:#166534;margin:0 0 4px}' +
    '#gc-pm .sub{font-size:.8rem;color:#6b7280;margin-bottom:12px}' +
    '#gc-pm label{display:block;font-weight:700;font-size:.85rem;color:#374151;margin:10px 0 4px}' +
    '#gc-pm input,#gc-pm select,#gc-pm textarea{width:100%;border:2px solid #d1fae5;border-radius:12px;padding:8px 10px;font:inherit;font-size:1rem;box-sizing:border-box}' +
    '#gc-pm input:focus,#gc-pm select:focus,#gc-pm textarea:focus{outline:none;border-color:#16a34a}' +
    '#gc-pm .row{display:flex;gap:10px}#gc-pm .row>div{flex:1}' +
    '#gc-pm .looks{display:flex;flex-wrap:wrap;gap:6px}' +
    '#gc-pm .look{border:2px solid #e5e7eb;background:#fff;border-radius:999px;padding:6px 10px;font:inherit;font-size:.85rem;cursor:pointer}' +
    '#gc-pm .look.on{border-color:#16a34a;background:#dcfce7;font-weight:800}' +
    '#gc-pm details{margin-top:10px;font-size:.85rem}#gc-pm summary{cursor:pointer;color:#15803d;font-weight:700}' +
    '#gc-pm .err{color:#b91c1c;font-size:.85rem;min-height:1.2em;margin-top:8px}' +
    '#gc-pm .btns{display:flex;gap:8px;margin-top:10px}' +
    '#gc-pm .save{flex:1;background:#15803d;color:#fff;border:0;border-radius:14px;padding:12px;font:inherit;font-weight:900;font-size:1.05rem;cursor:pointer}' +
    '#gc-pm .cancel{background:#f3f4f6;color:#374151;border:0;border-radius:14px;padding:12px 16px;font:inherit;font-weight:700;cursor:pointer}' +
    '#gc-pm .full{display:block;text-align:center;margin-top:10px;font-size:.85rem;color:#15803d;font-weight:700}';
  document.head.appendChild(s);
};

// חלון "מדידה חדשה" - משותף לדף הדרכון ולכפתור בלומדות.
// opts: { lesson (מספר/5.5/0), passportHref (קישור לדרכון המלא, אופציונלי), onSaved(m),
//         initial (מדידה קיימת לעריכה), title, onSubmit(fields) - במקום הוספה מקומית; מחזיר
//         true / Promise של {ok} (שמירה בשרת). כישלון משאיר את החלון פתוח עם הודעה }
GC.openMeasureForm = function (opts) {
  opts = opts || {};
  GC._pmCss();
  const old = document.getElementById('gc-pm-ov');
  if (old) old.remove();
  const lessons = [1, 2, 3, 4, 5, 5.5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17];
  const ini = opts.initial || null;
  const cur = ini ? (Number(ini.lesson) || 0) : (opts.lesson || 0);
  if (cur && lessons.indexOf(cur) === -1) lessons.push(cur);
  const today = GC.isoDate();
  const iniDate = ini ? (GC.measureDate(ini) || today) : today;
  const val = function (v) { return v === null || v === undefined || v === '' ? '' : String(v).replace(/"/g, '&quot;'); };
  const ov = document.createElement('div');
  ov.id = 'gc-pm-ov';
  ov.innerHTML =
    '<div id="gc-pm" role="dialog" aria-modal="true" aria-labelledby="gc-pm-title">' +
    '<h2 id="gc-pm-title"></h2>' +
    '<div class="sub">' + (ini ? 'התיקון נשמר בדרכון של התלמיד/ה.' : 'אפשר למלא גם מדידה מיום אחר – רק לבחור את התאריך.') + '</div>' +
    '<div class="row"><div><label for="gc-pm-date">תאריך המדידה</label><input type="date" id="gc-pm-date" max="' + today + '" value="' + iniDate + '"></div>' +
    '<div><label for="gc-pm-lesson">שייכת לשיעור</label><select id="gc-pm-lesson"><option value="0">בלי שיעור מסוים</option>' +
    lessons.map(function (l) { return '<option value="' + l + '"' + (l === cur ? ' selected' : '') + '>שיעור ' + l + '</option>'; }).join('') +
    '</select></div></div>' +
    '<div class="row"><div><label for="gc-pm-h">גובה (ס"מ)</label><input type="number" id="gc-pm-h" min="0" max="300" step="0.1" inputmode="decimal" value="' + val(ini && ini.height) + '"></div>' +
    '<div><label for="gc-pm-n">מספר עלים</label><input type="number" id="gc-pm-n" min="0" max="300" step="1" inputmode="numeric" value="' + val(ini && ini.leaves) + '"></div></div>' +
    '<label>איך הצמח נראה?</label><div class="looks">' +
    GC.PLANT_LOOKS.map(function (x) { return '<button type="button" class="look" data-val="' + x.val + '" aria-pressed="false">' + x.label + '</button>'; }).join('') +
    '</div>' +
    '<details' + (ini && (val(ini.ph) || val(ini.ec)) ? ' open' : '') + '><summary>מדדתי גם pH / EC</summary><div class="row">' +
    '<div><label for="gc-pm-ph">pH</label><input type="number" id="gc-pm-ph" min="0" max="14" step="0.1" inputmode="decimal" value="' + val(ini && ini.ph) + '"></div>' +
    '<div><label for="gc-pm-ec">EC</label><input type="number" id="gc-pm-ec" min="0" max="20" step="0.01" inputmode="decimal" value="' + val(ini && ini.ec) + '"></div></div></details>' +
    '<label for="gc-pm-obs">מה שמתי לב?</label><textarea id="gc-pm-obs" rows="2" maxlength="300" placeholder="עלה חדש, שורשים ארוכים, נקודה צהובה..."></textarea>' +
    '<div class="err" id="gc-pm-err" aria-live="polite"></div>' +
    '<div class="btns"><button type="button" class="cancel" id="gc-pm-cancel">ביטול</button><button type="button" class="save" id="gc-pm-save">💾 שמירה בדרכון</button></div>' +
    (opts.passportHref ? '<a class="full" href="' + opts.passportHref + '">לדרכון המלא – כל המדידות והגרף ←</a>' : '') +
    '</div>';
  document.body.appendChild(ov);
  document.getElementById('gc-pm-title').textContent = opts.title || '📔 מדידה חדשה לדרכון';
  if (ini && ini.obs) document.getElementById('gc-pm-obs').value = ini.obs;
  let look = (ini && ini.color) || ''; // ערך עברי מהיסודי נשמר כמו שהוא אם לא בוחרים אחר
  function paintLooks() {
    ov.querySelectorAll('.look').forEach(function (x) {
      const on = x.dataset.val === look;
      x.classList.toggle('on', on);
      x.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  ov.querySelectorAll('.look').forEach(function (b) {
    b.onclick = function () { look = look === b.dataset.val ? '' : b.dataset.val; paintLooks(); };
  });
  paintLooks();
  function close() { ov.remove(); document.removeEventListener('keydown', onKey); }
  function onKey(e) { if (e.key === 'Escape') close(); }
  document.addEventListener('keydown', onKey);
  ov.addEventListener('click', function (e) { if (e.target === ov) close(); });
  document.getElementById('gc-pm-cancel').onclick = close;
  function num(id) {
    const v = document.getElementById(id).value.trim();
    if (v === '') return null;
    const n = parseFloat(v);
    return isNaN(n) ? NaN : n;
  }
  document.getElementById('gc-pm-save').onclick = function () {
    const err = document.getElementById('gc-pm-err');
    const date = document.getElementById('gc-pm-date').value || today;
    const h = num('gc-pm-h'), n = num('gc-pm-n'), ph = num('gc-pm-ph'), ec = num('gc-pm-ec');
    const obs = document.getElementById('gc-pm-obs').value.trim();
    if ([h, n, ph, ec].some(function (x) { return Number.isNaN(x); })) { err.textContent = 'אחד המספרים לא נראה תקין.'; return; }
    if (date > today) { err.textContent = 'אי אפשר לבחור תאריך עתידי.'; return; }
    if (h !== null && (h < 0 || h > 300)) { err.textContent = 'הגובה צריך להיות בין 0 ל-300 ס"מ.'; return; }
    if (ph !== null && (ph < 0 || ph > 14)) { err.textContent = 'pH הוא מספר בין 0 ל-14.'; return; }
    if (h === null && n === null && ph === null && ec === null && !look && !obs) { err.textContent = 'צריך למלא לפחות דבר אחד – גובה, עלים, מראה או הערה.'; return; }
    const lessonVal = parseFloat(document.getElementById('gc-pm-lesson').value) || 0;
    const fields = {
      date: date, lesson: lessonVal, height: h, leaves: n === null ? null : Math.round(n),
      color: look, ph: ph, ec: ec, obs: obs,
    };
    if (typeof opts.onSubmit === 'function') {
      const btn = document.getElementById('gc-pm-save');
      btn.disabled = true; btn.textContent = 'שומר...';
      Promise.resolve(opts.onSubmit(fields)).then(function (r) {
        if (r === true || (r && r.ok)) { close(); return; }
        btn.disabled = false; btn.textContent = '💾 שמירה בדרכון';
        err.textContent = (r && r.message) || 'השמירה נכשלה. נסו שוב.';
      }, function () {
        btn.disabled = false; btn.textContent = '💾 שמירה בדרכון';
        err.textContent = 'השמירה נכשלה. בדקו חיבור לאינטרנט.';
      });
      return;
    }
    const m = GC.addMeasurement(fields);
    close();
    if (typeof GC.mascotSay === 'function' && document.getElementById('mascot-bubble')) GC.mascotSay('המדידה נכנסה לדרכון! 📔', '🌱');
    if (typeof opts.onSaved === 'function') opts.onSaved(m);
  };
  setTimeout(function () { const h = document.getElementById('gc-pm-h'); if (h) h.focus(); }, 50);
};

// כפתור "📔 מדידה לדרכון" בכל לומדה (שני המסלולים + 5.5). נכנס לבד מכאן - בלי לגעת ב-40 קבצי לומדה.
// שייך לחלק "נתונים + Teaser" שבסוף כל שיעור, אבל זמין לאורך כל הלומדה.
(function () {
  const m = location.pathname.match(/\/lesson-(\d+)(-5)?(?:-basic)?\.html$/);
  if (!m) return;
  const lesson = m[2] ? 5.5 : parseInt(m[1], 10);
  const root = /\/elementary(-bilingual)?\//.test(location.pathname) ? '../../' : '../';
  function add() {
    if (document.getElementById('gc-passport-btn')) return;
    const b = document.createElement('button');
    b.type = 'button';
    b.id = 'gc-passport-btn';
    b.textContent = '📔 מדידה לדרכון';
    b.setAttribute('aria-label', 'הכנסת מדידה של השתיל לדרכון החקלאי');
    b.style.cssText = 'position:fixed;bottom:14px;right:12px;z-index:45;background:#fff;color:#166534;border:2px solid #86efac;border-radius:999px;padding:8px 14px;font-family:Heebo,sans-serif;font-weight:800;font-size:.85rem;cursor:pointer;box-shadow:0 2px 12px rgba(0,0,0,.12);';
    b.onclick = function () { GC.openMeasureForm({ lesson: lesson, passportHref: root + 'passport.html' }); };
    document.body.appendChild(b);
    // היכרות ראשונה (פעם אחת). לא בשיעור 1 - שם רצה היכרות משלו; צריך את בועת גרגיר.
    if (lesson !== 1 && document.getElementById('mascot-bubble') && localStorage.getItem('gc_tutorial_passport_btn') !== '1') {
      setTimeout(function () {
        GC.Tutorial.start('passport_btn', [
          { target: '#gc-passport-btn', emoji: '📔', text: 'חדש! מכאן מכניסים מדידה של השתיל שלך לדרכון – בכל שיעור, מתי שרוצים.' },
          { emoji: '📈', text: 'שכחת למדוד פעם? בדרכון המלא אפשר להכניס גם מדידה מיום אחר ולראות גרף של הצמיחה.' },
        ]);
      }, 2500);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add);
  else add();
})();
