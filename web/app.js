const FMT = (m, a) => `${m}-${a}`;
let DATA = null;
let selected = null;
let showOfficials = false;
let tacTab = 0;
let LANG = (typeof localStorage !== 'undefined' && localStorage.getItem('lang')) || 'en';

/* ---------- i18n ---------- */
// UI chrome + team names are localized. Player names, coach notes and other
// agent-generated text stay in their original (English) form.
const TEAM_I18N = {
  en: { SAS: { name: 'San Antonio Spurs', short: 'Spurs' }, NYK: { name: 'New York Knicks', short: 'Knicks' } },
  ja: { SAS: { name: 'サンアントニオ・スパーズ', short: 'スパーズ' }, NYK: { name: 'ニューヨーク・ニックス', short: 'ニックス' } },
};
const CONF_I18N = { ja: { West: '西', East: '東' } };
const REASON_I18N = { ja: { 'better regular-season record': 'レギュラーシーズン成績上位' } };
const LABELS = {
  en: { halftime: 'Halftime adjust', clutch: 'Clutch (Q4)', pregame: 'Game plan' },
  ja: { halftime: 'ハーフタイム調整', clutch: 'クラッチ (Q4)', pregame: 'ゲームプラン' },
};
// Japanese renderings of the head-coach notes (agent-generated English text),
// keyed by the exact English string. Falls back to the original when unmapped.
const NOTES_JA = {
  "Towns has fouls -- we go right at him every possession with Wemby post-ups and drive-kicks until he sits, and we bury them in the third.":
    "タウンズはファウルが込んでいる。毎ポゼッション、ウェンビーのポストアップとドライブ＆キックで彼を突き、ベンチに下げさせる。3Qで突き放す。",
  "Get JB downhill off early ball screens before the drop sets; if they wall him up, kick to OG and Mikal and drive the closeout. KAT sits with fouls unless we need a bucket.":
    "ドロップが整う前に、早めのボールスクリーンからブランソンをペイントへ。壁を作られたらOGとマイカルにキックしてクローズアウトを攻める。タウンズはファウルで温存、得点が要る場面以外は下げる。",
  "Wemby is the decoy now -- when they send two, he finds the open man and we make them pay from three every time.":
    "今はウェンビーを囮に使う。ダブルが来たらフリーの味方を見つけ、毎回3Pで仕留める。",
  "KAT sets the screen and POPS -- feed him the roll/pop read every time Wemby cheats to JB, and helpers recover to Fox the second the double breaks.":
    "タウンズがスクリーンからポップ。ウェンビーがブランソンに寄った瞬間にロール／ポップへ合わせる。ダブルが崩れたらすぐフォックスへリカバー。",
  "Fox runs the show late (\"Get me the ball, we runnin' this\") -- Castle secondary off drags, Wemby posts only on clear mismatches.":
    "終盤はフォックスに任せる（「ボールをよこせ、ここは俺が仕切る」）。キャッスルはドラッグスクリーンからのセカンダリー、ウェンビーは明確なミスマッチ時のみポストアップ。",
  "Brunson runs the PnR iso to close (\"Run it through me. Clock hits zero, we're done.\") -- Bridges locked on Fox full court.":
    "締めはブランソンのPnRアイソ（「俺を経由しろ。時計がゼロになれば終わりだ」）。ブリッジズはフルコートでフォックスにロック。",
  "If they re-double Wemby, quick kick-outs to Vassell/Champagnie in the corners and Fox attacks the closeout; bleed clock and protect the road lead.":
    "再びウェンビーにダブルが来たら、コーナーのバセル／シャンパニーへ素早くキックアウト、フォックスがクローズアウトを攻める。時計を使い、アウェイのリードを守る。",
  "Re-establish the double on Wemby immediately with Towns as helper, run Brunson PnR to reset his rhythm, keep feeding the hot Anunoby.":
    "タウンズをヘルプにして、すぐにウェンビーへのダブルを復活。ブランソンのPnRでリズムを取り戻し、当たっているアヌノビーに供給し続ける。",
  "Keep Wemby back in pure drop -- protect the paint, no hedging, stay out of foul trouble; Fox and Vassell run the offense and we ride the cushion.":
    "ウェンビーは純粋なドロップで下げる。ペイントを守り、ヘッジはせず、ファウルを避ける。フォックスとバセルがオフェンスを回し、リードを保って逃げ切る。",
  "Get Brunson downhill at Wemby every possession -- make him foul out or concede layups -- and the paint opens for Towns; we're in the bonus, so attack.":
    "毎ポゼッション、ブランソンをウェンビーに対してペイントへ。ファウルアウトさせるかレイアップを許させる。そうすればタウンズにペイントが開く。ボーナス状態だから攻め続ける。",
  "Run Fox in PnR with Wemby to force Brunson into switches, free Vassell off weak-side flares for rhythm, and front the hot Anunoby.":
    "フォックスとウェンビーのPnRでブランソンにスイッチを強いる。ウィークサイドのフレアスクリーンでバセルを解放してリズムを作り、当たっているアヌノビーはフロントで守る。",
  "Brunson-Towns PnR at Wemby's drop, push pace off every make and miss to beat their set defense, double Wemby and make the role players beat us.":
    "ウェンビーのドロップに対してブランソン＝タウンズのPnR。得点・失点に関わらずペースを上げてセットディフェンスを崩す。ウェンビーにはダブルを当て、ロールプレイヤーに決めさせる。",
  "Wemby refuses to go home (\"Not tonight, not in this building -- give me the ball\"); Fox attacks mismatches, foul late at +3 or less to extend it.":
    "ウェンビーは引き下がらない（「今夜は、この会場では負けられない。ボールをよこせ」）。フォックスがミスマッチを攻め、終盤+3以内ならファウルで試合を延ばす。",
  "Brunson wants the title (\"We've waited 53 years -- I'm not passing it up\"); run his PnR at Wemby, protect the paint, make Fox beat us from mid-range.":
    "ブランソンは王座を欲する（「53年待った。みすみす逃しはしない」）。彼のPnRをウェンビーに当て、ペイントを守り、フォックスにはミッドレンジで決めさせる。",
};

const I18N = {
  en: {
    best_of: 'Best-of-7', home_court: 'Home court',
    champions: '2026 NBA CHAMPIONS', finals_mvp: 'Finals MVP',
    games: 'Games', series_tied: 'Series tied',
    leads: (ab) => `${ab} leads`, series: (w, l) => `Series ${w}–${l}`,
    not_started: 'Series not started yet.',
    win_short: 'W',
    game_title: (n, team, hi, lo, ot) => `Game ${n} — ${team} win ${hi}–${lo}${ot ? ' (OT)' : ''}`,
    at: '@', team_col: 'Team', final_col: 'F', player_col: 'Player',
    tactics_title: 'Tactics &amp; Adjustments',
    tactics_empty: 'No mid-game adjustments logged for this game.',
    halftime_when: 'Halftime',
    k_def: 'Defense', k_usage: 'Usage', k_emph: 'Emphasis', k_to: 'Timeouts',
    def_on: (t, s, i) => `on <b>${t}</b> — ${s}${i ? ` <span class="mono">×${i}</span>` : ''}`,
    to_run: (n) => `call on a ${n}-0 run`, to_hold: (s) => `hold past ${s}s`,
    no_numeric: 'No numeric changes.',
    key_moments: 'Key Moments', no_events: 'No logged events.',
    show_to: '▸ Show TV/official timeouts', hide_to: '▾ Hide TV/official timeouts',
    doc_title: '2026 NBA Finals — Spurs vs Knicks',
    series_stats_title: 'Series Averages', leaders_title: 'Series Leaders',
    gp_col: 'GP', lead_pts: 'Points', lead_reb: 'Rebounds', lead_ast: 'Assists',
    footer: 'Simulated with a data-grounded engine + orchestrated coach/referee agents (Anthropic orchestrator-workers). Probabilistic — re-run for a different outcome. Player data sourced from real 2025-26 NBA stats.',
  },
  ja: {
    best_of: '7戦4勝制', home_court: 'ホームコート',
    champions: '2026 NBAチャンピオン', finals_mvp: 'ファイナルMVP',
    games: '勝敗', series_tied: 'タイ',
    leads: (ab) => `${ab} リード`, series: (w, l) => `シリーズ ${w}–${l}`,
    not_started: 'シリーズはまだ始まっていません。',
    win_short: '勝',
    game_title: (n, team, hi, lo, ot) => `第${n}戦 — ${team} が ${hi}–${lo} で勝利${ot ? '（OT）' : ''}`,
    at: '＠', team_col: 'チーム', final_col: '計', player_col: '選手',
    tactics_title: '戦術・アジャスト',
    tactics_empty: 'この試合の試合中の調整ログはありません。',
    halftime_when: 'ハーフタイム',
    k_def: 'ディフェンス', k_usage: '起用', k_emph: '強調', k_to: 'タイムアウト',
    def_on: (t, s, i) => `<b>${t}</b> に — ${s}${i ? ` <span class="mono">×${i}</span>` : ''}`,
    to_run: (n) => `${n}-0 のランで切る`, to_hold: (s) => `残り${s}秒までは温存`,
    no_numeric: '数値の変更なし。',
    key_moments: 'キーモーメント', no_events: '記録されたイベントはありません。',
    show_to: '▸ TV・公式タイムアウトを表示', hide_to: '▾ TV・公式タイムアウトを隠す',
    doc_title: '2026 NBAファイナル — スパーズ vs ニックス',
    series_stats_title: 'シリーズ平均', leaders_title: 'シリーズリーダー',
    gp_col: '試合', lead_pts: '得点', lead_reb: 'リバウンド', lead_ast: 'アシスト',
    footer: 'データに基づくエンジン＋コーチ／審判エージェントのオーケストレーション（Anthropic orchestrator-workers）で再現。確率的なので、再実行すると結果が変わります。選手データは実際の2025-26シーズンの成績に基づきます。',
  },
};
const t = (k, ...a) => { const v = I18N[LANG][k]; return typeof v === 'function' ? v(...a) : v; };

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
const tname = (tid) => (TEAM_I18N[LANG] && TEAM_I18N[LANG][tid] ? TEAM_I18N[LANG][tid].name : meta(tid).name);
const tshort = (tid) => (TEAM_I18N[LANG] && TEAM_I18N[LANG][tid] ? TEAM_I18N[LANG][tid].short : meta(tid).name.split(' ').pop());
const logo = (tid) => `<img class="logo" src="logos/${tid}.svg" alt="${abbr(tid)}" />`;
function seedText(tid) {
  const s = meta(tid).seed; // e.g. "2 (West)"
  if (LANG !== 'ja') return s;
  const m = s.match(/^(\d+)\s*\((West|East)\)/);
  if (!m) return s;
  return `${CONF_I18N.ja[m[2]]}カンファレンス${m[1]}位`;
}
function reasonText(r) { return (LANG === 'ja' && REASON_I18N.ja[r]) ? REASON_I18N.ja[r] : r; }

// Play-by-play events are template-generated English; localize by pattern.
// Team abbreviations (SAS/NYK) and player names stay as-is.
const EV_COACH_JA = { halftime: 'ハーフタイム', clutch: 'クラッチ', pregame: 'ゲームプラン' };
function localizeEvent(e) {
  const txt = e.text;
  if (LANG !== 'ja') return txt;
  let m;
  switch (e.kind) {
    case 'official':
      return 'TVタイムアウト（公式）。';
    case 'period':
      m = txt.match(/^End (Q\d+|OT\d*): (\w+) (\d+), (\w+) (\d+)\.?$/);
      if (m) return `${m[1]}終了: ${m[2]} ${m[3]}, ${m[4]} ${m[5]}`;
      break;
    case 'run':
      m = txt.match(/^(\w+) on an? (\d+)-0 run\.?$/);
      if (m) return `${m[1]} が ${m[2]}-0 のラン。`;
      break;
    case 'final':
      m = txt.match(/^FINAL: (\w+) win (\d+)-(\d+)\.?$/);
      if (m) return `試合終了: ${m[1]} が ${m[2]}-${m[3]} で勝利。`;
      break;
    case 'coach':
      m = txt.match(/^(\w+) \((.+)\) adjusts: (\w+)$/);
      if (m) return `${m[1]}（${m[2]}）が調整: ${EV_COACH_JA[m[3]] || m[3]}`;
      break;
    case 'foulout':
      m = txt.match(/^(.+) \((\w+)\) fouls out\.?$/);
      if (m) return `${m[1]}（${m[2]}）がファウルアウト（退場）。`;
      break;
    case 'strategy':
      m = txt.match(/^(.+) \((\w+)\) intentional foul, sends (.+) to the line\.?$/);
      if (m) return `${m[1]}（${m[2]}）が意図的ファウル、${m[3]} をフリースローへ。`;
      break;
    case 'timeout':
      m = txt.match(/^(\w+) timeout \((\d+) left\) -- stop a (\d+)-0 run$/);
      if (m) return `${m[1]} タイムアウト（残り${m[2]}）— ${m[3]}-0 のランを止める`;
      break;
  }
  return txt;
}

function render() {
  document.documentElement.lang = LANG;
  document.title = t('doc_title');
  const app = document.getElementById('app');
  app.innerHTML = langBar() + masthead() + champ() + series() + gamesRow() + detail() + seriesStats();
  document.querySelectorAll('.pill[data-game]').forEach(el =>
    el.addEventListener('click', () => { selected = +el.dataset.game; tacTab = 0; render(); }));
  document.querySelectorAll('.tac-tab[data-idx]').forEach(el =>
    el.addEventListener('click', () => { tacTab = +el.dataset.idx; render(); }));
  document.querySelectorAll('.lang-btn[data-lang]').forEach(el =>
    el.addEventListener('click', () => {
      LANG = el.dataset.lang;
      try { localStorage.setItem('lang', LANG); } catch (e) {}
      render();
    }));
  const tg = document.querySelector('.tl-toggle');
  if (tg) tg.addEventListener('click', () => { showOfficials = !showOfficials; render(); });
  const foot = document.querySelector('.page-foot');
  if (foot) foot.textContent = t('footer');
}

function langBar() {
  const btn = (code, label) =>
    `<button class="lang-btn ${LANG === code ? 'active' : ''}" data-lang="${code}">${label}</button>`;
  return `<div class="lang-bar"><div class="lang-toggle">${btn('en', 'EN')}${btn('ja', '日本語')}</div></div>`;
}

function masthead() {
  return `<div class="masthead">
    <div class="eyebrow">${DATA.title}</div>
    <h1>${tshort('SAS')} <span style="color:var(--muted);font-weight:400">vs</span> ${tshort('NYK')}</h1>
    <div class="sub">${t('best_of')} · ${t('home_court')}: ${tname(DATA.home_court)} (${reasonText(DATA.home_court_reason)})</div>
  </div>`;
}

function champ() {
  if (!DATA.champion) return '';
  const c = DATA.champion, m = DATA.mvp;
  const other = c === 'SAS' ? 'NYK' : 'SAS';
  return `<div class="champ">
    <div class="trophy">🏆</div>
    <div>
      <div class="c-title">${t('champions')}</div>
      <div class="c-team"><span class="crest sm ${c}">${logo(c)}</span> ${tname(c)}</div>
      <div style="color:var(--muted);font-size:13px;margin-top:4px">${t('series', DATA.wins[c], DATA.wins[other])}</div>
    </div>
    ${m ? `<div class="c-mvp"><div class="lbl">${t('finals_mvp')}</div><div class="nm">${m.name}</div>
      <div class="ln">${m.ppg} PPG · ${m.rpg} RPG · ${m.apg} APG${m.ts_pct != null ? ` · ${m.ts_pct} TS%` : ''}</div></div>` : '<div></div>'}
  </div>`;
}

function series() {
  const a = DATA.home_court, b = a === 'SAS' ? 'NYK' : 'SAS';
  const lead = DATA.wins[a] === DATA.wins[b] ? t('series_tied')
    : t('leads', abbr(DATA.wins[a] > DATA.wins[b] ? a : b));
  const card = (tid, side) => `<div class="team-card ${side}">
      <div class="crest ${tid}">${logo(tid)}</div>
      <div><div class="nm">${tname(tid)}</div>
        <div class="meta">${meta(tid).record} · ${seedText(tid)} · ${meta(tid).coach}</div></div>
    </div>`;
  return `<div class="series">
    ${card(a, 'left')}
    <div class="series-count">
      <div class="val">${DATA.wins[a]} <span style="color:var(--muted)">–</span> ${DATA.wins[b]}</div>
      <div class="lbl">${t('games')}</div>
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
        <div class="host">${t('at')}${abbr(s.host)}</div><div class="score">—</div></div>`;
    const hs = g.home_pts, as = g.away_pts;
    const active = selected === g.game_no ? 'active' : '';
    return `<div class="pill ${active}" data-game="${g.game_no}">
      ${g.overtime ? '<span class="ot">OT</span>' : ''}
      <div class="g">G${g.game_no}</div><div class="host">${t('at')}${abbr(g.host)}</div>
      <div class="score">${abbr(g.home)} ${hs}<br>${abbr(g.away)} ${as}</div>
      <div class="win ${g.winner}">${abbr(g.winner)} ${t('win_short')}</div>
    </div>`;
  }).join('');
  return `<div class="games-row">${cells}</div>`;
}

function detail() {
  const g = DATA.games.find(x => x.game_no === selected);
  if (!g) return `<div class="detail"><div class="loading">${t('not_started')}</div></div>`;
  const periods = g.box[g.home].quarter_pts.length;
  const head = [t('team_col')];
  for (let i = 0; i < periods; i++) head.push(i < 4 ? 'Q' + (i + 1) : 'OT' + (i - 3));
  head.push(t('final_col'));
  const row = (tid) => {
    const b = g.box[tid];
    const cells = b.quarter_pts.map(p => `<td>${p}</td>`).join('');
    const win = g.winner === tid ? 'winner' : '';
    return `<tr class="${win}"><td class="tm">${tname(tid)}</td>${cells}<td class="final">${b.points}</td></tr>`;
  };
  const line = `<table class="linescore"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead>
    <tbody>${row(g.home)}${row(g.away)}</tbody></table>`;

  return `<div class="detail">
    <div class="detail-head">
      <h2>${t('game_title', g.game_no, tname(g.winner), Math.max(g.home_pts, g.away_pts), Math.min(g.home_pts, g.away_pts), g.overtime)}</h2>
      <div class="where">${t('at')} ${tname(g.host)}</div>
    </div>
    ${line}
    <div class="cols">${boxScore(g, g.home)}${boxScore(g, g.away)}</div>
    ${tactics(g)}
    ${timeline(g)}
  </div>`;
}

const PCT = (v) => `${v > 0 ? '+' : ''}${Math.round(v * 100)}%`;

function tactics(g) {
  const decs = g.decisions || [];
  if (!decs.length) return `<div class="tactics"><h3>${t('tactics_title')}</h3>
    <div class="tac-empty">${t('tactics_empty')}</div></div>`;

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
      rows.push(`<div class="tac-row"><span class="k">${t('k_def')}</span>
        <span class="v">${t('def_on', f.target, f.scheme, f.intensity)}</span></div>`);
    }
    if (x.usage_boost && Object.keys(x.usage_boost).length) {
      const chips = Object.entries(x.usage_boost)
        .sort((a, b) => b[1] - a[1])
        .map(([n, v]) => `<span class="chip ${v >= 0 ? 'up' : 'down'}">${n} <b>${PCT(v)}</b></span>`)
        .join('');
      rows.push(`<div class="tac-row"><span class="k">${t('k_usage')}</span><span class="v chips">${chips}</span></div>`);
    }
    const emph = [];
    if (x.three_emphasis != null) emph.push(`3PT <span class="mono">×${x.three_emphasis}</span>`);
    if (x.pace != null) emph.push(`Pace <span class="mono">×${x.pace}</span>`);
    if (emph.length) rows.push(`<div class="tac-row"><span class="k">${t('k_emph')}</span><span class="v">${emph.join(' · ')}</span></div>`);

    if (x.timeout_policy) {
      const tp = x.timeout_policy;
      const parts = [];
      if (tp.run_threshold != null) parts.push(t('to_run', tp.run_threshold));
      if (tp.min_clock_sec != null) parts.push(t('to_hold', tp.min_clock_sec));
      if (parts.length) rows.push(`<div class="tac-row"><span class="k">${t('k_to')}</span><span class="v">${parts.join(' · ')}</span></div>`);
    }

    const noteText = (LANG === 'ja' && NOTES_JA[x.notes]) ? NOTES_JA[x.notes] : x.notes;
    const note = x.notes ? `<div class="tac-note">“${noteText}”</div>` : '';
    return `<div class="tac-card ${d.team}">
      <div class="tac-head"><span class="crest sm ${d.team}">${logo(d.team)}</span>
        <span class="tac-coach">${meta(d.team).coach}</span></div>
      <div class="tac-body">${rows.join('') || `<div class="tac-row"><span class="v" style="color:var(--muted)">${t('no_numeric')}</span></div>`}</div>
      ${note}
    </div>`;
  };

  const idx = Math.min(tacTab, order.length - 1);
  const lblOf = (key) => { const l = key.split('|')[0]; return (LABELS[LANG] && LABELS[LANG][l]) || l; };
  const tabs = order.map((key, i) =>
    `<button class="tac-tab ${i === idx ? 'active' : ''}" data-idx="${i}">${lblOf(key)}</button>`).join('');

  const sel = order[idx];
  const [label, period, clock] = sel.split('|');
  const when = label === 'halftime' ? t('halftime_when') : `${period} ${clock}`.trim();
  const cards = byMoment[sel].map(card).join('');

  return `<div class="tactics"><h3>${t('tactics_title')}</h3>
    <div class="tac-tabs">${tabs}</div>
    <div class="tac-moment">
      <div class="tac-when"><span class="at">${when}</span></div>
      <div class="tac-cards">${cards}</div>
    </div>
  </div>`;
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
  return `<div class="box ${tid}"><h3><span class="crest sm ${tid}">${logo(tid)}</span> ${tname(tid)} — ${b.points}</h3>
    <div class="box-scroll"><table class="box-t"><thead><tr>
      <th>${t('player_col')}</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th>
      <th>FG</th><th>3P</th><th>FT</th><th>S</th><th>B</th><th>TO</th><th>PF</th>
    </tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

function timeline(g) {
  let items = g.pbp || [];
  if (!showOfficials) items = items.filter(e => e.kind !== 'official');
  const li = items.map(e => `<div class="tl-item ${e.kind}">
      <div class="when">${e.period} ${e.clock}</div>
      <div class="what">${localizeEvent(e)}</div></div>`).join('');
  const off = g.pbp.some(e => e.kind === 'official');
  return `<div class="timeline"><h3>${t('key_moments')}</h3>
    <div class="tl-list">${li || `<div class="tl-item"><div class="what">${t('no_events')}</div></div>`}</div>
    ${off ? `<div class="tl-toggle">${showOfficials ? t('hide_to') : t('show_to')}</div>` : ''}
  </div>`;
}

/* ---------- 選手のシリーズ平均（集計） ---------- */
function aggSeries() {
  const acc = {};
  DATA.games.forEach(g => {
    ['home', 'away'].forEach(side => {
      const tid = g[side];
      g.box[tid].players.forEach(p => {
        const a = acc[p.name] || (acc[p.name] = {
          tid, name: p.name, gp: 0, pts: 0, reb: 0, ast: 0, secs: 0,
          fgm: 0, fga: 0, tpm: 0, ftm: 0, fta: 0,
        });
        a.gp += 1; a.pts += p.pts; a.reb += p.reb; a.ast += p.ast; a.secs += p.secs;
        a.fgm += p.fgm; a.fga += p.fga; a.tpm += p.tpm; a.ftm += p.ftm; a.fta += p.fta;
      });
    });
  });
  return Object.values(acc).map(a => {
    const gp = Math.max(1, a.gp);
    const efg = a.fga ? (a.fgm + 0.5 * a.tpm) / a.fga : 0;
    const tsa = a.fga + 0.44 * a.fta;
    const ts = tsa ? a.pts / (2 * tsa) : 0;
    return Object.assign(a, {
      ppg: a.pts / gp, rpg: a.reb / gp, apg: a.ast / gp,
      mpg: a.secs / 60 / gp, efg, ts,
    });
  });
}

function seriesStats() {
  if (!DATA.games || !DATA.games.length) return '';
  const all = aggSeries();
  if (!all.length) return '';
  const leader = (key, label) => {
    const top = all.slice().sort((x, y) => y[key] - x[key])[0];
    return `<div class="lead-card ${top.tid}">
      <div class="lead-lbl">${label}</div>
      <div class="lead-val">${top[key].toFixed(1)}</div>
      <div class="lead-nm">${top.name} <span class="lead-tm">${abbr(top.tid)}</span></div>
    </div>`;
  };
  const teamTable = (tid) => {
    const rows = all.filter(p => p.tid === tid).sort((x, y) => y.ppg - x.ppg).map(p =>
      `<tr><td>${p.name}</td><td>${p.gp}</td><td>${p.mpg.toFixed(1)}</td>
        <td class="pts-hi">${p.ppg.toFixed(1)}</td><td>${p.rpg.toFixed(1)}</td><td>${p.apg.toFixed(1)}</td>
        <td>${Math.round(p.efg * 100)}%</td><td>${Math.round(p.ts * 100)}%</td></tr>`).join('');
    return `<div class="box ${tid}"><h3><span class="crest sm ${tid}">${logo(tid)}</span> ${tname(tid)}</h3>
      <div class="box-scroll"><table class="box-t"><thead><tr>
        <th>${t('player_col')}</th><th>${t('gp_col')}</th><th>MIN</th><th>PPG</th><th>RPG</th><th>APG</th><th>eFG%</th><th>TS%</th>
      </tr></thead><tbody>${rows}</tbody></table></div></div>`;
  };
  const a = DATA.home_court, b = a === 'SAS' ? 'NYK' : 'SAS';
  return `<div class="detail series-stats">
    <div class="detail-head"><h2>${t('series_stats_title')}</h2></div>
    <div class="leaders">
      <div class="lead-lead">${t('leaders_title')}</div>
      ${leader('ppg', t('lead_pts'))}${leader('rpg', t('lead_reb'))}${leader('apg', t('lead_ast'))}
    </div>
    <div class="cols">${teamTable(a)}${teamTable(b)}</div>
  </div>`;
}

boot();
