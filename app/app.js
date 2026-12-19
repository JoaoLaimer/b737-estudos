/* B737 Estudos — quiz offline. Dados em questions.js (window.QDATA). */
(() => {
  'use strict';

  const { questions: Q, topics: TOPICS, sources: SOURCES } = window.QDATA;
  const BY_ID = Object.fromEntries(Q.map(q => [q.id, q]));
  const TOPIC = Object.fromEntries(TOPICS.map(t => [t.id, t]));
  const SOURCE = Object.fromEntries(SOURCES.map(s => [s.id, s]));
  const KEY = 'b737quiz.v1';
  const DAY = 86400000;
  const INTERVALS = [0, 1, 3, 7, 14, 30]; // dias por caixa (Leitner)
  const $app = document.getElementById('app');

  /* ---------- armazenamento ---------- */
  let store = load();
  function load() {
    let s = {};
    try { s = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { s = {}; }
    s.p = s.p || {};            // progresso por pergunta
    s.ov = s.ov || {};          // resposta escolhida pelo Pedro (override)
    s.f = Object.assign({ topics: [], sources: [], text: '', kind: 'all' }, s.f || {});
    s.opt = Object.assign({ shuffle: true, quizN: 20, simN: 40, simMin: 60 }, s.opt || {});
    return s;
  }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) { /* cheio / privado */ } }

  /* ---------- utilidades ---------- */
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const norm = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const letter = i => 'abcde'[i];
  const now = () => Date.now();
  const pct = (a, b) => b ? Math.round(100 * a / b) : 0;

  function correctIndex(q) {
    if (q.type !== 'mc') return null;
    if (store.ov[q.id] !== undefined) return store.ov[q.id];
    return q.answer;
  }
  const isUnverified = q => q.type === 'mc' && q.answerFrom === 'web';

  // Não embaralhar quando há alternativas que se referem a outras ("All of the answers...", etc.)
  const FIXED = /\b(answers?|above|statements?|all of|none of|both|first|second|third)\b|^(true|false)\.?$/i;
  function canShuffle(q) { return store.opt.shuffle && q.type === 'mc' && !q.opts.some(o => FIXED.test(o)); }

  /* ---------- progresso / repetição espaçada ---------- */
  function rec(id) { return store.p[id] || { s: 0, c: 0, w: 0, b: 0, d: 0, l: null }; }
  function record(id, ok) {
    const before = store.p[id] ? Object.assign({}, store.p[id]) : null;
    const r = rec(id);
    r.s++; r.l = ok ? 1 : 0;
    if (ok) { r.c++; r.b = Math.min(r.b + 1, 5); r.d = now() + INTERVALS[r.b] * DAY; }
    else { r.w++; r.b = 1; r.d = now(); }
    store.p[id] = r; save();
    return before;
  }
  function undoRecord(id, before) { if (before) store.p[id] = before; else delete store.p[id]; save(); }
  const inReview = id => { const r = store.p[id]; return r && r.w > 0 && r.b < 5 && r.d <= now(); };

  /* ---------- filtros ---------- */
  function poolFor(f = store.f) {
    const t = norm(f.text).trim();
    const words = t ? t.split(/\s+/) : [];
    return Q.filter(q => {
      if (f.topics.length && !f.topics.includes(q.topic)) return false;
      if (f.sources.length && !q.src.some(s => f.sources.includes(s.pdf))) return false;
      if (f.kind === 'mc' && q.type !== 'mc') return false;
      if (f.kind === 'open' && q.type !== 'open') return false;
      if (words.length) {
        const hay = q._hay || (q._hay = norm([q.q, ...(q.opts || []), q.answerText || '', q.ref || ''].join(' ')));
        if (!words.every(w => hay.includes(w))) return false;
      }
      return true;
    });
  }

  /* ---------- estado de tela ---------- */
  let S = null; // sessão atual

  function render() {
    if (!S) return renderHome();
    if (S.mode === 'sim' && S.finished) return renderSimResult();
    if (S.mode === 'sim') return renderSim();
    if (S.finished) return renderResult();
    return renderQuiz();
  }

  /* ===================== HOME ===================== */
  function renderHome() {
    stopTimer();
    const f = store.f;
    const pool = poolFor();
    const seen = Q.filter(q => store.p[q.id]).length;
    let c = 0, w = 0;
    Q.forEach(q => { const r = store.p[q.id]; if (r) { c += r.c; w += r.w; } });
    const review = Q.filter(q => inReview(q.id)).length;
    const reviewInPool = pool.filter(q => inReview(q.id)).length;
    const mcInPool = pool.filter(q => q.type === 'mc').length;

    // contagens por tema/fonte respeitando os outros filtros
    const tCount = id => poolFor(Object.assign({}, f, { topics: [id] })).length;
    const sCount = id => poolFor(Object.assign({}, f, { sources: [id] })).length;

    $app.innerHTML = `
    <div class="wrap">
      <div class="top">
        <div class="logo">737</div>
        <div><h1>B737 Estudos</h1><div class="sub">${Q.length} perguntas · 3 fontes</div></div>
      </div>

      <div class="card">
        <div class="stats">
          <div class="stat"><b>${seen}</b><span>vistas de ${Q.length}</span></div>
          <div class="stat"><b>${pct(c, c + w)}%</b><span>acertos</span></div>
          <div class="stat"><b>${review}</b><span>para revisar</span></div>
        </div>
      </div>

      <details class="card" ${f.topics.length || f.sources.length || f.text || f.kind !== 'all' ? 'open' : ''} id="filters">
        <summary>Filtros</summary>
        <input class="search" id="q" type="search" placeholder="Buscar palavra (ex.: APU, bleed, 14,000)" value="${esc(f.text)}" autocomplete="off">
        <div class="filter-head"><span>Fonte (PDF)</span></div>
        <div class="chips">
          ${SOURCES.map(s => `<button class="chip ${f.sources.includes(s.id) ? 'on' : ''}" data-src="${s.id}">${esc(s.label)} <span class="n">${sCount(s.id)}</span></button>`).join('')}
        </div>
        <div class="filter-head"><span>Tema</span><button class="linkbtn" id="alltopics">${f.topics.length ? 'Limpar temas' : ''}</button></div>
        <div class="chips">
          ${TOPICS.map(t => { const n = tCount(t.id); return n || f.topics.includes(t.id) ? `<button class="chip ${f.topics.includes(t.id) ? 'on' : ''}" data-topic="${t.id}">${esc(t.label)} <span class="n">${n}</span></button>` : ''; }).join('')}
        </div>
        <div class="filter-head"><span>Tipo</span></div>
        <div class="seg">
          ${[['all', 'Todas'], ['mc', 'Múltipla escolha'], ['open', 'Abertas']].map(([k, l]) => `<button class="chip ${f.kind === k ? 'on' : ''}" data-kind="${k}">${l}</button>`).join('')}
        </div>
        <div class="filter-head"><span></span><button class="linkbtn" id="clear">Limpar todos os filtros</button></div>
      </details>

      <div class="pool"><b>${pool.length}</b> perguntas no filtro atual${f.topics.length || f.sources.length || f.text || f.kind !== 'all' ? '' : ' (todas)'}</div>

      <div class="card mode">
        <h2>Quiz <span class="hint">correção na hora</span></h2>
        <p>Prioriza as que você ainda não viu. Abertas e Recall Items: você vê a resposta e marca se acertou.</p>
        <div class="seg" style="margin-bottom:10px">
          ${[10, 20, 50, 0].map(n => `<button class="chip ${store.opt.quizN === n ? 'on' : ''}" data-quizn="${n}">${n || 'Todas'}</button>`).join('')}
        </div>
        <button class="btn primary" id="startQuiz" ${pool.length ? '' : 'disabled'}>Começar quiz</button>
      </div>

      <div class="card mode">
        <h2>Simulado <span class="hint">nota só no final</span></h2>
        <p>Só múltipla escolha (${mcInPool} no filtro), com cronômetro.</p>
        <div class="seg" style="margin-bottom:8px">
          ${[20, 40, 60].map(n => `<button class="chip ${store.opt.simN === n ? 'on' : ''}" data-simn="${n}">${n} perguntas</button>`).join('')}
        </div>
        <div class="seg" style="margin-bottom:10px">
          ${[30, 60, 90, 0].map(n => `<button class="chip ${store.opt.simMin === n ? 'on' : ''}" data-simmin="${n}">${n ? n + ' min' : 'Sem tempo'}</button>`).join('')}
        </div>
        <button class="btn primary" id="startSim" ${mcInPool ? '' : 'disabled'}>Começar simulado</button>
      </div>

      <div class="card mode">
        <h2>Revisar erros <span class="hint">repetição espaçada</span></h2>
        <p>${review ? `${review} pergunta(s) que você errou estão prontas para revisão${reviewInPool !== review ? ` (${reviewInPool} no filtro atual)` : ''}. Errou de novo? Ela volta mais vezes. Acertou? Ela volta em 1, 3, 7, 14 e 30 dias.` : 'Nada para revisar agora. As perguntas que você errar aparecem aqui.'}</p>
        <button class="btn primary" id="startReview" ${review ? '' : 'disabled'}>Revisar ${review ? `(${Math.min(reviewInPool || review, 30)})` : ''}</button>
      </div>

      ${topicProgressHTML()}

      <details class="card">
        <summary>Opções</summary>
        <label class="toggle">Embaralhar alternativas <input type="checkbox" id="optShuffle" ${store.opt.shuffle ? 'checked' : ''}></label>
        <p class="small muted">Alternativas do tipo "All of the answers are correct" nunca são embaralhadas.</p>
        <p class="small muted">Respostas marcadas como <b>não confirmadas</b> foram pesquisadas por IA (internet e referências do 737) porque o PDF não trazia gabarito. Em qualquer pergunta você pode escolher qual é a resposta certa; sua escolha passa a valer no app.</p>
        <p class="small muted">Seu progresso fica salvo só neste aparelho.</p>
        <button class="btn" id="reset" style="margin-top:8px">Zerar progresso</button>
      </details>
    </div>`;

    const rerender = () => { save(); renderHome(); };
    const qi = $app.querySelector('#q');
    let tmo;
    qi.addEventListener('input', () => {
      clearTimeout(tmo);
      tmo = setTimeout(() => {
        f.text = qi.value; save();
        const pos = qi.selectionStart;
        renderHome();
        const n = $app.querySelector('#q'); n.focus(); try { n.setSelectionRange(pos, pos); } catch (e) { }
      }, 250);
    });
    $app.querySelectorAll('[data-src]').forEach(b => b.onclick = () => { toggle(f.sources, b.dataset.src); rerender(); });
    $app.querySelectorAll('[data-topic]').forEach(b => b.onclick = () => { toggle(f.topics, b.dataset.topic); rerender(); });
    $app.querySelectorAll('[data-kind]').forEach(b => b.onclick = () => { f.kind = b.dataset.kind; rerender(); });
    $app.querySelector('#alltopics').onclick = () => { f.topics = []; rerender(); };
    $app.querySelector('#clear').onclick = () => { store.f = { topics: [], sources: [], text: '', kind: 'all' }; rerender(); };
    $app.querySelectorAll('[data-quizn]').forEach(b => b.onclick = () => { store.opt.quizN = +b.dataset.quizn; rerender(); });
    $app.querySelectorAll('[data-simn]').forEach(b => b.onclick = () => { store.opt.simN = +b.dataset.simn; rerender(); });
    $app.querySelectorAll('[data-simmin]').forEach(b => b.onclick = () => { store.opt.simMin = +b.dataset.simmin; rerender(); });
    $app.querySelector('#optShuffle').onchange = e => { store.opt.shuffle = e.target.checked; save(); };
    $app.querySelector('#reset').onclick = () => {
      if (confirm('Apagar todo o progresso (acertos, erros, revisões)? As respostas que você escolheu como certas são mantidas.')) { store.p = {}; save(); renderHome(); }
    };
    $app.querySelector('#startQuiz').onclick = () => startQuiz(pool);
    $app.querySelector('#startSim').onclick = () => startSim(pool);
    $app.querySelector('#startReview').onclick = () => startReview(pool);
  }

  function toggle(arr, v) { const i = arr.indexOf(v); if (i >= 0) arr.splice(i, 1); else arr.push(v); }

  function topicProgressHTML() {
    const rows = TOPICS.map(t => {
      const qs = Q.filter(q => q.topic === t.id);
      if (!qs.length) return '';
      let ok = 0, ko = 0, seen = 0;
      qs.forEach(q => { const r = store.p[q.id]; if (r) { seen++; if (r.l) ok++; else ko++; } });
      return `<div class="tp"><span>${esc(t.label)}</span><span class="muted small">${seen}/${qs.length}${seen ? ` · ${pct(ok, seen)}%` : ''}</span>
        <div class="bar"><i class="ok" style="width:${pct(ok, qs.length)}%"></i><i class="ko" style="width:${pct(ko, qs.length)}%"></i></div></div>`;
    }).join('');
    return `<details class="card"><summary>Progresso por tema</summary>${rows}<p class="small muted">Verde: última resposta certa. Vermelho: última resposta errada.</p></details>`;
  }

  /* ===================== QUIZ / REVISÃO ===================== */
  function makeItem(q) {
    const order = q.type === 'mc' ? (canShuffle(q) ? shuffle(q.opts.map((_, i) => i)) : q.opts.map((_, i) => i)) : null;
    return { id: q.id, order, chosen: null, revealed: false, result: null, before: undefined, picking: false };
  }

  function startQuiz(pool) {
    const unseen = shuffle(pool.filter(q => !store.p[q.id]));
    const wrong = shuffle(pool.filter(q => store.p[q.id] && !store.p[q.id].l));
    const rest = shuffle(pool.filter(q => store.p[q.id] && store.p[q.id].l));
    let list = unseen.concat(wrong, rest);
    if (store.opt.quizN) list = list.slice(0, store.opt.quizN);
    S = { mode: 'quiz', items: list.map(makeItem), i: 0, finished: false };
    render(); scrollTop();
  }

  function startReview(pool) {
    let list = pool.filter(q => inReview(q.id));
    if (!list.length) list = Q.filter(q => inReview(q.id));
    list.sort((a, b) => store.p[a.id].d - store.p[b.id].d);
    list = shuffle(list.slice(0, 30));
    S = { mode: 'review', items: list.map(makeItem), i: 0, finished: false, requeued: {} };
    render(); scrollTop();
  }

  function sourceTags(q) {
    return q.src.map(s => `<span class="tag">${esc(SOURCE[s.pdf].short)}${s.label ? ' · ' + esc(s.label) : ''}</span>`).join('');
  }

  function renderQuiz() {
    const it = S.items[S.i];
    const q = BY_ID[it.id];
    const total = S.items.length;
    const done = S.items.filter(x => x.result !== null).length;
    const okN = S.items.filter(x => x.result === true).length;
    const ci = correctIndex(q);
    const answered = it.result !== null;

    let body = '';
    if (q.type === 'mc') {
      body = `<div class="opts">${it.order.map((oi, pos) => {
        let cls = '';
        if (it.picking) cls = 'pick';
        else if (answered) {
          if (oi === ci) cls = 'ok';
          else if (oi === it.chosen) cls = 'ko';
        }
        return `<button class="opt ${cls}" data-oi="${oi}" ${answered && !it.picking ? 'disabled' : ''}><span class="k">${letter(pos)}</span><span>${esc(q.opts[oi])}</span></button>`;
      }).join('')}</div>`;
      if (it.picking) {
        body += `<div class="warn">Toque na alternativa que você considera <b>correta</b>. Ela passa a ser o gabarito desta pergunta no app. <br><button class="linkbtn" id="cancelPick">Cancelar</button></div>`;
      } else if (answered) {
        const pos = it.order.indexOf(ci);
        body += ci === null
          ? `<div class="feedback ko"><b>Sem gabarito</b>Esta pergunta não tem resposta definida. Use o botão abaixo para escolher a correta.</div>`
          : `<div class="feedback ${it.result ? 'ok' : 'ko'}"><b>${it.result ? 'Correto!' : 'Errado'}</b>${it.result ? '' : `Resposta certa: <b style="display:inline">${letter(pos)})</b> ${esc(q.opts[ci])}`}</div>`;
        body += explainHTML(q);
        body += overrideHTML(q);
      }
    } else {
      body = it.revealed
        ? `<div class="answer">${esc(q.answerText)}</div>${explainHTML(q)}`
        : `<p class="muted small">Pense na resposta (ou fale em voz alta, como no oral) e depois toque em <b>Ver resposta</b>.</p>`;
      if (it.revealed && answered) body += `<div class="feedback ${it.result ? 'ok' : 'ko'}"><b>${it.result ? 'Marcada como certa' : 'Marcada como errada'}</b></div>`;
    }

    let action;
    if (q.type === 'mc') {
      action = answered && !it.picking ? `<button class="btn primary" id="next">${S.i + 1 < total ? 'Próxima' : 'Ver resultado'}</button>` : `<button class="btn" id="skip">Pular</button>`;
    } else if (!it.revealed) {
      action = `<button class="btn" id="skip">Pular</button><button class="btn primary" id="reveal">Ver resposta</button>`;
    } else if (!answered) {
      action = `<button class="btn bad" data-self="0">Errei</button><button class="btn good" data-self="1">Acertei</button>`;
    } else {
      action = `<button class="btn primary" id="next">${S.i + 1 < total ? 'Próxima' : 'Ver resultado'}</button>`;
    }

    $app.innerHTML = `
    <div class="wrap">
      <div class="qtop">
        <button class="iconbtn" id="close" aria-label="Sair">✕</button>
        <div class="progress">
          <div class="lbl"><span>${S.mode === 'review' ? 'Revisão · ' : ''}${S.i + 1} de ${total}</span><span>${okN}/${done} certas</span></div>
          <div class="track"><i style="width:${pct(S.i + (answered ? 1 : 0), total)}%"></i></div>
        </div>
      </div>
      <div class="meta"><span class="tag topic">${esc(TOPIC[q.topic].label)}</span>${sourceTags(q)}${q.ref ? `<span class="tag">${esc(q.ref)}</span>` : ''}</div>
      <div class="qtext">${esc(q.q)}</div>
      ${q.ctx ? `<div class="ctx">${esc(q.ctx)}</div>` : ''}
      ${body}
    </div>
    <div class="bottom"><div class="inner">${action}</div></div>`;

    $app.querySelector('#close').onclick = () => { if (done === 0 || confirm('Sair desta sessão? O que você já respondeu fica salvo.')) { S = null; render(); } };
    $app.querySelectorAll('.opt').forEach(b => b.onclick = () => {
      const oi = +b.dataset.oi;
      if (it.picking) return setOverride(q, it, oi);
      if (answered) return;
      it.chosen = oi;
      it.result = ci === null ? false : oi === ci;
      it.before = ci === null ? undefined : record(q.id, it.result);
      if (ci !== null && !it.result) requeue(it);
      render();
    });
    const on = (sel, fn) => { const el = $app.querySelector(sel); if (el) el.onclick = fn; };
    on('#next', next);
    on('#skip', next);
    on('#reveal', () => { it.revealed = true; render(); });
    on('#pickBtn', () => { it.picking = true; render(); });
    on('#cancelPick', () => { it.picking = false; render(); });
    on('#undoOv', () => { delete store.ov[q.id]; save(); rescore(q, it); render(); });
    $app.querySelectorAll('[data-self]').forEach(b => b.onclick = () => {
      it.result = b.dataset.self === '1';
      record(q.id, it.result);
      if (!it.result) requeue(it);
      render();
    });
  }

  function explainHTML(q) {
    return q.note ? `<div class="note">${esc(q.note)}</div>` : '';
  }

  function overrideHTML(q) {
    const mine = store.ov[q.id] !== undefined;
    if (mine) {
      return `<div class="warn">✔ Você definiu a resposta certa desta pergunta${q.answer !== null && q.answer !== undefined ? ` (o ${q.answerFrom === 'web' ? 'gabarito pesquisado' : 'gabarito do PDF'} dizia: ${esc(q.opts[q.answer])})` : ''}.<br><button class="linkbtn" id="pickBtn">Escolher outra</button> · <button class="linkbtn" id="undoOv">Voltar ao gabarito original</button></div>`;
    }
    if (isUnverified(q)) {
      return `<div class="warn">⚠ <b>Resposta não confirmada no PDF.</b> O PDF não trazia gabarito; esta resposta foi pesquisada por IA (internet e referências do 737) e pode estar errada. Confira no FCOM/QRH.<br><button class="linkbtn" id="pickBtn">Escolher a resposta certa</button></div>`;
    }
    return `<div class="override-link"><button class="linkbtn" id="pickBtn">Acha que o gabarito está errado?</button></div>`;
  }

  function setOverride(q, it, oi) {
    if (oi === q.answer && q.answerFrom !== 'web') delete store.ov[q.id];
    else store.ov[q.id] = oi;
    save();
    it.picking = false;
    rescore(q, it);
    render();
  }

  // Recalcula o acerto desta tentativa depois que o gabarito muda
  function rescore(q, it) {
    if (it.chosen === null) return;
    if (it.before !== undefined) undoRecord(q.id, it.before);
    const ci = correctIndex(q);
    it.result = ci === null ? false : it.chosen === ci;
    it.before = ci === null ? undefined : record(q.id, it.result);
  }

  function requeue(it) {
    if (S.mode !== 'review' || S.requeued[it.id]) return;
    S.requeued[it.id] = true;
    S.items.push(makeItem(BY_ID[it.id]));
  }

  function next() {
    if (S.i + 1 < S.items.length) { S.i++; render(); scrollTop(); }
    else { S.finished = true; render(); scrollTop(); }
  }

  function renderResult() {
    const answered = S.items.filter(x => x.result !== null);
    const ok = answered.filter(x => x.result).length;
    const wrongs = answered.filter(x => !x.result);
    const p = pct(ok, answered.length);
    $app.innerHTML = `
    <div class="wrap">
      <div class="card score">
        <div class="muted">${S.mode === 'review' ? 'Revisão concluída' : 'Quiz concluído'}</div>
        <div class="big ${p >= 70 ? 'good' : 'bad'}">${p}%</div>
        <div>${ok} de ${answered.length} certas${S.items.length > answered.length ? ` · ${S.items.length - answered.length} puladas` : ''}</div>
      </div>
      ${wrongs.length ? `<div class="card"><h2>Para revisar</h2>${wrongs.map(x => reviewItemHTML(BY_ID[x.id], x.chosen)).join('')}</div>` : ''}
    </div>
    <div class="bottom"><div class="inner"><button class="btn primary" id="home">Voltar ao início</button></div></div>`;
    $app.querySelector('#home').onclick = () => { S = null; render(); scrollTop(); };
  }

  function reviewItemHTML(q, chosen) {
    const ci = correctIndex(q);
    if (q.type !== 'mc') return `<div class="review-item"><div class="q">${esc(q.q)}</div><div class="ok">${esc(q.answerText).slice(0, 400)}</div></div>`;
    return `<div class="review-item"><div class="q">${esc(q.q)}</div>
      ${chosen !== null && chosen !== undefined && chosen !== ci ? `<div class="ko">✗ ${esc(q.opts[chosen])}</div>` : ''}
      ${ci !== null ? `<div class="ok">✓ ${esc(q.opts[ci])}${isUnverified(q) && store.ov[q.id] === undefined ? ' <span class="muted">(não confirmada)</span>' : ''}</div>` : ''}</div>`;
  }

  /* ===================== SIMULADO ===================== */
  let timerId = null;
  function stopTimer() { if (timerId) { clearInterval(timerId); timerId = null; } }

  function startSim(pool) {
    const mc = pool.filter(q => q.type === 'mc' && correctIndex(q) !== null);
    const list = shuffle(mc).slice(0, store.opt.simN);
    S = { mode: 'sim', items: list.map(makeItem), i: 0, finished: false, start: now(), limit: store.opt.simMin ? store.opt.simMin * 60000 : 0, showGrid: false };
    render(); scrollTop();
  }

  function timeLeft() { return S.limit ? Math.max(0, S.limit - (now() - S.start)) : 0; }
  function fmt(ms) { const s = Math.round(ms / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; }

  function renderSim() {
    const it = S.items[S.i];
    const q = BY_ID[it.id];
    const total = S.items.length;
    const answered = S.items.filter(x => x.chosen !== null).length;
    $app.innerHTML = `
    <div class="wrap">
      <div class="qtop">
        <button class="iconbtn" id="close" aria-label="Sair">✕</button>
        <div class="progress">
          <div class="lbl"><span>Simulado · ${S.i + 1} de ${total}</span><span class="timer" id="timer">${S.limit ? fmt(timeLeft()) : answered + ' respondidas'}</span></div>
          <div class="track"><i style="width:${pct(answered, total)}%"></i></div>
        </div>
        <button class="iconbtn" id="gridBtn" aria-label="Mapa de questões">▦</button>
      </div>
      ${S.showGrid ? `<div class="card"><div class="small muted">Toque para ir à questão. Azul = respondida.</div><div class="grid">${S.items.map((x, i) => `<button data-go="${i}" class="${x.chosen !== null ? 'done' : ''} ${i === S.i ? 'cur' : ''}">${i + 1}</button>`).join('')}</div></div>` : ''}
      <div class="meta"><span class="tag topic">${esc(TOPIC[q.topic].label)}</span>${sourceTags(q)}</div>
      <div class="qtext">${esc(q.q)}</div>
      ${q.ctx ? `<div class="ctx">${esc(q.ctx)}</div>` : ''}
      <div class="opts">${it.order.map((oi, pos) => `<button class="opt ${it.chosen === oi ? 'sel' : ''}" data-oi="${oi}"><span class="k">${letter(pos)}</span><span>${esc(q.opts[oi])}</span></button>`).join('')}</div>
    </div>
    <div class="bottom"><div class="inner">
      <button class="btn" id="prev" ${S.i === 0 ? 'disabled' : ''}>Anterior</button>
      ${S.i + 1 < total ? `<button class="btn primary" id="nextSim">Próxima</button>` : `<button class="btn primary" id="finish">Entregar</button>`}
    </div></div>`;

    $app.querySelector('#close').onclick = () => { if (confirm('Abandonar o simulado? Nada será salvo.')) { S = null; render(); } };
    $app.querySelector('#gridBtn').onclick = () => { S.showGrid = !S.showGrid; render(); };
    $app.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { S.i = +b.dataset.go; S.showGrid = false; render(); scrollTop(); });
    $app.querySelectorAll('.opt').forEach(b => b.onclick = () => { const oi = +b.dataset.oi; it.chosen = it.chosen === oi ? null : oi; render(); });
    const on = (sel, fn) => { const el = $app.querySelector(sel); if (el) el.onclick = fn; };
    on('#prev', () => { S.i--; render(); scrollTop(); });
    on('#nextSim', () => { S.i++; render(); scrollTop(); });
    on('#finish', () => {
      const left = S.items.filter(x => x.chosen === null).length;
      if (!left || confirm(`Ainda há ${left} sem resposta. Entregar mesmo assim?`)) finishSim();
    });

    if (S.limit && !timerId) {
      timerId = setInterval(() => {
        const t = timeLeft();
        const el = document.getElementById('timer');
        if (el) { el.textContent = fmt(t); el.classList.toggle('low', t < 5 * 60000); }
        if (t <= 0) { finishSim(); alert('Tempo esgotado! O simulado foi entregue.'); }
      }, 1000);
    }
  }

  function finishSim() {
    stopTimer();
    S.items.forEach(x => {
      const q = BY_ID[x.id];
      x.result = x.chosen !== null && x.chosen === correctIndex(q);
      if (x.chosen !== null) record(q.id, x.result);
    });
    S.finished = true; S.elapsed = now() - S.start;
    render(); scrollTop();
  }

  function renderSimResult() {
    const ok = S.items.filter(x => x.result).length;
    const total = S.items.length;
    const p = pct(ok, total);
    const byTopic = {};
    S.items.forEach(x => { const t = BY_ID[x.id].topic; byTopic[t] = byTopic[t] || [0, 0]; byTopic[t][1]++; if (x.result) byTopic[t][0]++; });
    const wrong = S.items.filter(x => !x.result);
    $app.innerHTML = `
    <div class="wrap">
      <div class="card score">
        <div class="muted">Simulado entregue · ${fmt(S.elapsed)}</div>
        <div class="big ${p >= 70 ? 'good' : 'bad'}">${p}%</div>
        <div>${ok} de ${total} certas</div>
      </div>
      <div class="card"><h2>Por tema</h2>
        ${Object.entries(byTopic).sort((a, b) => a[1][0] / a[1][1] - b[1][0] / b[1][1]).map(([t, [o, n]]) => `<div class="tp"><span>${esc(TOPIC[t].label)}</span><span class="muted small">${o}/${n}</span><div class="bar"><i class="ok" style="width:${pct(o, n)}%"></i><i class="ko" style="width:${pct(n - o, n)}%"></i></div></div>`).join('')}
      </div>
      <div class="card"><h2>Gabarito</h2>
        <div class="grid">${S.items.map((x, i) => `<button data-see="${i}" class="${x.result ? 'ok' : 'ko'}">${i + 1}</button>`).join('')}</div>
      </div>
      ${wrong.length ? `<div class="card"><h2>Erros e em branco (${wrong.length})</h2>${wrong.map(x => reviewItemHTML(BY_ID[x.id], x.chosen)).join('')}</div>` : ''}
    </div>
    <div class="bottom"><div class="inner"><button class="btn primary" id="home">Voltar ao início</button></div></div>`;
    $app.querySelector('#home').onclick = () => { S = null; render(); scrollTop(); };
    $app.querySelectorAll('[data-see]').forEach(b => b.onclick = () => {
      // abre a questão em modo quiz já respondida, para ver detalhes
      const x = S.items[+b.dataset.see];
      const back = S;
      S = { mode: 'quiz', items: [Object.assign(makeItem(BY_ID[x.id]), { order: x.order, chosen: x.chosen, result: x.result, before: undefined })], i: 0, finished: false, back };
      render(); scrollTop();
      const close = $app.querySelector('#close');
      const goBack = () => { S = back; render(); scrollTop(); };
      close.onclick = goBack;
      const nx = $app.querySelector('#next'); if (nx) { nx.textContent = 'Voltar ao resultado'; nx.onclick = goBack; }
    });
  }

  function scrollTop() { window.scrollTo(0, 0); }

  render();
})();
