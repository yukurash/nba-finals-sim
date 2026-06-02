const FMT = (m, a) => `${m}-${a}`;
let DATA = null;
let selected = null;
let showOfficials = false;

async function boot() {
  try {
    const res = await fetch('data/series.json?_=' + Date.now());
    DATA = await res.json();
  } catch (e) {
    document.getElementById('app').innerHTML =
      `<div class="loading">Could not load data/series.json.<br>Serve this folder: <code>python -m http.server</code></div>`;
    return;
  }
  if (DATA.games.length) selected = DATA.games[DATA.games.length - 1].game_no;
  render();
}

const meta = (tid) => DATA.meta[tid];
const abbr = (tid) => meta(tid).abbr;

function render() {
  const app = document.getElementById('app');
  app.innerHTML = masthead() + champ() + series() + gamesRow() + detail();
  document.querySelectorAll('.pill[data-game]').forEach(el =>
    el.addEventListener('click', () => { selected = +el.dataset.game; render(); }));
  const tg = document.querySelector('.tl-toggle');
  if (tg) tg.addEventListener('click', () => { showOfficials = !showOfficials; render(); });
}

function masthead() {
  return `<div class="masthead">
    <div class="eyebrow">${DATA.title}</div>
    <h1>${meta('SAS').name.split(' ').pop()} <span style="color:var(--muted);font-weight:400">vs</span> ${meta('NYK').name.split(' ').pop()}</h1>
    <div class="sub">Best-of-7 · Home court: ${meta(DATA.home_court).name} (${DATA.home_court_reason})</div>
  </div>`;
}

function champ() {
  if (!DATA.champion) return '';
  const c = DATA.champion, m = DATA.mvp;
  return `<div class="champ">
    <div class="trophy">🏆</div>
    <div>
      <div class="c-title">2026 NBA CHAMPIONS</div>
      <div class="c-team">${meta(c).name}</div>
      <div style="color:var(--muted);font-size:13px;margin-top:4px">Series ${DATA.wins[c]}–${DATA.wins[DATA.champion === 'SAS' ? 'NYK' : 'SAS']}</div>
    </div>
    ${m ? `<div class="c-mvp"><div class="lbl">Finals MVP</div><div class="nm">${m.name}</div>
      <div class="ln">${m.ppg} PPG · ${m.rpg} RPG · ${m.apg} APG</div></div>` : '<div></div>'}
  </div>`;
}

function series() {
  const a = DATA.home_court, b = a === 'SAS' ? 'NYK' : 'SAS';
  const lead = DATA.wins[a] === DATA.wins[b] ? 'Series tied'
    : `${abbr(DATA.wins[a] > DATA.wins[b] ? a : b)} lead${DATA.champion ? 's' : 's'}`;
  const card = (tid, side) => `<div class="team-card ${side}">
      <div class="crest ${tid}">${abbr(tid)}</div>
      <div><div class="nm">${meta(tid).name}</div>
        <div class="meta">${meta(tid).record} · ${meta(tid).seed} · ${meta(tid).coach}</div></div>
    </div>`;
  return `<div class="series">
    ${card(a, 'left')}
    <div class="series-count">
      <div class="val">${DATA.wins[a]} <span style="color:var(--muted)">–</span> ${DATA.wins[b]}</div>
      <div class="lbl">Games</div>
      <div class="lead">${DATA.champion ? '' : lead}</div>
    </div>
    ${card(b, 'right')}
  </div>`;
}

function gamesRow() {
  const byNo = {}; DATA.games.forEach(g => byNo[g.game_no] = g);
  const cells = DATA.schedule.map(s => {
    const g = byNo[s.game];
    if (!g) return `<div class="pill future"><div class="g">G${s.game}</div>
        <div class="host">@${abbr(s.host)}</div><div class="score">—</div></div>`;
    const hs = g.home_pts, as = g.away_pts;
    const active = selected === g.game_no ? 'active' : '';
    return `<div class="pill ${active}" data-game="${g.game_no}">
      ${g.overtime ? '<span class="ot">OT</span>' : ''}
      <div class="g">G${g.game_no}</div><div class="host">@${abbr(g.host)}</div>
      <div class="score">${abbr(g.home)} ${hs}<br>${abbr(g.away)} ${as}</div>
      <div class="win ${g.winner}">${abbr(g.winner)} W</div>
    </div>`;
  }).join('');
  return `<div class="games-row">${cells}</div>`;
}

function detail() {
  const g = DATA.games.find(x => x.game_no === selected);
  if (!g) return `<div class="detail"><div class="loading">Series not started yet.</div></div>`;
  const periods = g.box[g.home].quarter_pts.length;
  const head = ['Team'];
  for (let i = 0; i < periods; i++) head.push(i < 4 ? 'Q' + (i + 1) : 'OT' + (i - 3));
  head.push('F');
  const row = (tid) => {
    const b = g.box[tid];
    const cells = b.quarter_pts.map(p => `<td>${p}</td>`).join('');
    const win = g.winner === tid ? 'winner' : '';
    return `<tr class="${win}"><td class="tm">${meta(tid).name}</td>${cells}<td class="final">${b.points}</td></tr>`;
  };
  const line = `<table class="linescore"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead>
    <tbody>${row(g.home)}${row(g.away)}</tbody></table>`;

  return `<div class="detail">
    <div class="detail-head">
      <h2>Game ${g.game_no} — ${meta(g.winner).name} win ${Math.max(g.home_pts, g.away_pts)}–${Math.min(g.home_pts, g.away_pts)}${g.overtime ? ' (OT)' : ''}</h2>
      <div class="where">@ ${meta(g.host).name}</div>
    </div>
    ${line}
    <div class="cols">${boxScore(g, g.home)}${boxScore(g, g.away)}</div>
    ${tactics(g)}
    ${timeline(g)}
  </div>`;
}

const PCT = (v) => `${v > 0 ? '+' : ''}${Math.round(v * 100)}%`;
const LABELS = { halftime: 'Halftime adjust', clutch: 'Clutch (Q4)', pregame: 'Game plan' };

function tactics(g) {
  const decs = g.decisions || [];
  if (!decs.length) return `<div class="tactics"><h3>Tactics &amp; Adjustments</h3>
    <div class="tac-empty">No mid-game adjustments logged for this game.</div></div>`;

  // group by moment (label + period + clock), preserving order
  const order = [];
  const byMoment = {};
  decs.forEach(d => {
    const key = `${d.label}|${d.period}|${d.clock}`;
    if (!byMoment[key]) { byMoment[key] = []; order.push(key); }
    byMoment[key].push(d);
  });

  const card = (d) => {
    const x = d.delta || {};
    const rows = [];

    if (x.defense_focus) {
      const f = x.defense_focus;
      rows.push(`<div class="tac-row"><span class="k">Defense</span>
        <span class="v">on <b>${f.target}</b> — ${f.scheme}${f.intensity ? ` <span class="mono">×${f.intensity}</span>` : ''}</span></div>`);
    }
    if (x.usage_boost && Object.keys(x.usage_boost).length) {
      const chips = Object.entries(x.usage_boost)
        .sort((a, b) => b[1] - a[1])
        .map(([n, v]) => `<span class="chip ${v >= 0 ? 'up' : 'down'}">${n} <b>${PCT(v)}</b></span>`)
        .join('');
      rows.push(`<div class="tac-row"><span class="k">Usage</span><span class="v chips">${chips}</span></div>`);
    }
    const emph = [];
    if (x.three_emphasis != null) emph.push(`3PT <span class="mono">×${x.three_emphasis}</span>`);
    if (x.pace != null) emph.push(`Pace <span class="mono">×${x.pace}</span>`);
    if (emph.length) rows.push(`<div class="tac-row"><span class="k">Emphasis</span><span class="v">${emph.join(' · ')}</span></div>`);

    if (x.timeout_policy) {
      const t = x.timeout_policy;
      const parts = [];
      if (t.run_threshold != null) parts.push(`call on a ${t.run_threshold}-0 run`);
      if (t.min_clock_sec != null) parts.push(`hold past ${t.min_clock_sec}s`);
      if (parts.length) rows.push(`<div class="tac-row"><span class="k">Timeouts</span><span class="v">${parts.join(' · ')}</span></div>`);
    }

    const note = x.notes ? `<div class="tac-note">“${x.notes}”</div>` : '';
    return `<div class="tac-card ${d.team}">
      <div class="tac-head"><span class="crest sm ${d.team}">${abbr(d.team)}</span>
        <span class="tac-coach">${meta(d.team).coach}</span></div>
      <div class="tac-body">${rows.join('') || '<div class="tac-row"><span class="v" style="color:var(--muted)">No numeric changes.</span></div>'}</div>
      ${note}
    </div>`;
  };

  const moments = order.map(key => {
    const [label, period, clock] = key.split('|');
    const when = label === 'halftime' ? 'Halftime' : `${period} ${clock}`.trim();
    return `<div class="tac-moment">
      <div class="tac-when"><span class="tag">${LABELS[label] || label}</span><span class="at">${when}</span></div>
      <div class="tac-cards">${byMoment[key].map(card).join('')}</div>
    </div>`;
  }).join('');

  return `<div class="tactics"><h3>Tactics &amp; Adjustments</h3>${moments}</div>`;
}

function boxScore(g, tid) {
  const b = g.box[tid];
  const starters = [...b.players].sort((x, y) => y.secs - x.secs).slice(0, 5).map(p => p.name);
  const top = Math.max(...b.players.map(p => p.pts));
  const rows = b.players.map(p => {
    const st = starters.includes(p.name) ? 'starter' : '';
    const hi = p.pts === top ? 'pts-hi' : '';
    return `<tr class="${st}"><td>${p.name}</td>
      <td>${p.min}</td><td class="${hi}">${p.pts}</td><td>${p.reb}</td><td>${p.ast}</td>
      <td>${FMT(p.fgm, p.fga)}</td><td>${FMT(p.tpm, p.tpa)}</td><td>${FMT(p.ftm, p.fta)}</td>
      <td>${p.stl}</td><td>${p.blk}</td><td>${p.tov}</td><td>${p.pf}</td></tr>`;
  }).join('');
  return `<div class="box ${tid}"><h3>${meta(tid).name} — ${b.points}</h3>
    <table class="box-t"><thead><tr>
      <th>Player</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th>
      <th>FG</th><th>3P</th><th>FT</th><th>S</th><th>B</th><th>TO</th><th>PF</th>
    </tr></thead><tbody>${rows}</tbody></table></div>`;
}

function timeline(g) {
  let items = g.pbp || [];
  if (!showOfficials) items = items.filter(e => e.kind !== 'official');
  const li = items.map(e => `<div class="tl-item ${e.kind}">
      <div class="when">${e.period} ${e.clock}</div>
      <div class="what">${e.text}</div></div>`).join('');
  const off = g.pbp.some(e => e.kind === 'official');
  return `<div class="timeline"><h3>Key Moments</h3>
    <div class="tl-list">${li || '<div class="tl-item"><div class="what">No logged events.</div></div>'}</div>
    ${off ? `<div class="tl-toggle">${showOfficials ? '▾ Hide' : '▸ Show'} TV/official timeouts</div>` : ''}
  </div>`;
}

boot();
