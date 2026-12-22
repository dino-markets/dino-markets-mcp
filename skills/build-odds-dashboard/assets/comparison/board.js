const root = document.querySelector('.board')
const $ = (id) => root.querySelector('#' + id)
const icons = Object.fromEntries(
  [...$('board-icons').content.querySelectorAll('svg')].map((svg) => [svg.dataset.name, svg.outerHTML]),
)

// Data is local. The host page contains no credentials, external scripts or asset fetches.
const { db, history } = JSON.parse(document.getElementById('snapshotData').textContent)
setup(db, history)
$('summary').hidden = true
$('browse').hidden = false
$('oddsPanel').hidden = false

function setup(db, history) {
  const { markets: M, names: N, books: B, periods: P, groups: G } = db
  const unique = (a) => [...new Set(a)]
  const esc = (s) =>
    String(s).replace(
      /[&<>"']/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
    )
  let state = { ...db.initial, line: '', format: 0, more: false }
  let data = [],
    sides = [],
    labels = [],
    high = []
  function select(id, options, show = true) {
    const sel = $(id)
    if (!options.some(([v]) => v === state[id])) state[id] = options[0]?.[0] ?? ''
    sel.replaceChildren(...options.map(([v, label]) => new Option(label, v)))
    sel.value = state[id]
    sel.hidden = !show
  }
  const bucket = (k) => (k.startsWith('player_') ? 'players' : k)
  const lineText = (k, v) =>
    v === ''
      ? ''
      : k.startsWith('spread')
        ? db.homeCode + " " + signed(v)
        : k.endsWith('_alternate')
          ? Number(v) + 0.5 + '+'
          : 'Line ' + v
  const signed = (x) => (Number(x) > 0 ? '+' + x : String(x).replace('-', '−'))
  const renderHistory = createChart({ $, db, history, state, unique, esc, signed })
  const title = (k) => (k.startsWith('player_') ? 'Player · ' : '') + N[k]
  const kinds = Object.keys(N).filter((k) => M[k])
  const freq = (a, i) => {
    let c = new Map()
    for (let r of a) c.set(r[i], (c.get(r[i]) || 0) + 1)
    return c
  }
  function pick(k) {
    const prev = state.kind
    state.kind = k
    state.more = false
    state.line = ''
    if (!k.startsWith('player_') || !prev.startsWith('player_')) state.person = ''
    if (!k.endsWith('_lay') && prev.endsWith('_lay')) state.venue = 'Books'
    draw()
  }
  // A single provider can show every player in one table. If other sources are
  // available, keep the player picker and compare the same player across books.
  const firstBasket = () => state.kind === 'player_first_basket' &&
    unique(M[state.kind].filter(r => r[0] === state.period && B[r[3]][1] === state.venue).map(r => r[3])).length === 1
  function draw() {
    let k = state.kind,
      rows = M[k],
      player = k.startsWith('player_'),
      team = k === 'team_total',
      lay = k.endsWith('_lay')
    const opts = [
      ['moneyline', 'Moneyline', 'Trophy'],
      ['spread', 'Spread', 'ArrowLeftRight'],
      ['total', 'Total', 'ChartNoAxesColumn'],
      ['team_total', 'Teams', 'Layers2'],
      ['players', 'Players', 'ChartPie'],
    ].filter(([key]) => kinds.some(k => bucket(k) === key))
    $('tabs').innerHTML = opts
      .map(
        ([key, t, ic]) =>
          '<button data-k="' + key + '" aria-pressed="' + (key === bucket(k)) + '">' + icons[ic] + t + '</button>',
      )
      .join('')
    select(
      'kind',
      kinds.map((v) => [v, title(v)]),
      player || !opts.some((a) => a[0] === k),
    )
    let periods = Object.keys(P).filter((v) => rows.some((r) => r[0] === v))
    select(
      'period',
      periods.map((v) => [v, P[v]]),
    )
    rows = rows.filter((r) => r[0] === state.period)
    const venues = ['Books', 'Exchanges', 'Prediction'].filter((v) => rows.some((r) => B[r[3]][1] === v))
    select(
      'venue',
      venues.map((v) => [v, v === 'Books' ? 'Sportsbooks' : v === 'Prediction' ? 'Predictions' : v]),
      venues.length > 1 || venues[0] !== 'Books',
    )
    rows = rows.filter((r) => B[r[3]][1] === state.venue)
    let counts = freq(rows, 1),
      people = [...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a) || a.localeCompare(b))
    if (!people.includes(state.person)) state.person = people[0]
    select(
      'person',
      people.sort((a, b) => a.localeCompare(b)).map((v) => [v, v]),
      (player && !firstBasket()) || team,
    )
    if (!firstBasket()) rows = rows.filter((r) => r[1] === state.person)
    let main = freq(
        rows.filter((r) => r[6]),
        2,
      ),
      lines = freq(rows, 2),
      ls = [...lines.keys()]
    let orderedLines = ls
      .slice()
      .sort(
        (a, b) => (main.get(b) || 0) - (main.get(a) || 0) || lines.get(b) - lines.get(a) || Number(a) - Number(b),
      )
    if (!ls.includes(state.line)) state.line = orderedLines[0]
    select(
      'line',
      ls
        .sort((a, b) => Number(a) - Number(b))
        .map((v) => [v, lineText(k, v) + ' · ' + lines.get(v) + (lines.get(v) === 1 ? ' source' : ' sources')]),
      ls[0] !== '',
    )
    data = rows.filter((r) => r[2] === state.line).sort((a, b) => a[5] - b[5] || a[3].localeCompare(b[3]))
    const all = unique(data.flatMap((r) => Object.keys(r[7])))
    sides = ['away', 'home', 'draw', 'over', 'under', 'Yes', 'No'].filter((s) => all.includes(s))
    const terms = { away: db.awayLabel, home: db.homeLabel, draw: 'Draw', over: 'Over', under: 'Under' }
    labels = sides.map((s) => {
      let point = data.find((r) => r[7][s])?.[7][s][2]
      if (k.endsWith('_alternate')) return Number(state.line) + 0.5 + '+'
      return (terms[s] || s) + (point == null ? '' : ' ' + (k.startsWith('spread') ? signed(point) : point))
    })
    high = sides.map((s) => Math.max(...data.map((r) => Number(r[7][s]?.[0] || 0))))
    const leaders = lay ? [] : unique(sides.map((s, i) => data.find((r) => Number(r[7][s]?.[0]) === high[i])))
    data = [...leaders, ...data.filter((r) => !leaders.includes(r))]
    prices()
  }
  function prices() {
    $('tableTitle').textContent = data.length === 1 ? 'Prices' : 'Compare prices'
    renderHistory()
    if (firstBasket()) {
      const [name, , slug] = B[data[0][3]],
        logo = Object.prototype.hasOwnProperty.call(db.logos,slug) ? db.logos[slug] : ''
      const players = data.slice().sort((a, b) => a[1].localeCompare(b[1]))
      const body = players
        .map(
          (r) =>
            '<tr><th scope="row"><span class="book">' +
            esc(r[1]) +
            '</span></th><td class="age">' +
            (r[5] < 60 ? r[5] + 's' : Math.floor(r[5] / 60) + 'm') +
            '</td><td>' +
            esc(r[7].Yes?.[state.format] ?? '—') +
            '</td></tr>',
        )
        .join('')
      $('prices').innerHTML =
        '<table class="basket"><thead><tr><th scope="col">' +
        players.length +
        ' players</th><th scope="col" class="age">Age</th><th scope="col">First basket</th></tr></thead><tbody>' +
        body +
        '</tbody></table>'
      $('source').innerHTML =
        (logo ? '<img class="logo" src="' + logo + '" alt="">' : '') + esc(name) + ' · Only source'
      $('source').hidden = false
      $('more').hidden = $('highest').hidden = $('prob').hidden = true
      return
    }
    $('source').hidden = true
    const lay = state.kind.endsWith('_lay'),
      expanded = state.more,
      rows = expanded ? data : data.slice(0, 5)
    const highlight = sides.map((s, i) => !lay && data.filter((r) => r[7][s]).length > 1)
    const dot = (i) => '<i class="dot ' + (i === 1 ? 'north' : i === 2 ? 'neutral' : '') + '"></i>'
    const head = labels.map((t, i) => '<th scope="col">' + dot(i) + esc(t) + '</th>').join('')
    const body = rows
      .map((r) => {
        const [nm, typ, slug] = B[r[3]],
          logo = Object.prototype.hasOwnProperty.call(db.logos,slug) ? db.logos[slug] : ''
        const image = logo
          ? '<img class="logo" src="' + logo + '" alt="">'
          : '<i class="seal">' + esc(nm[0] || '?') + '</i>'
        let row =
          '<tr><th scope="row"><span class="book">' +
          image +
          esc(nm) +
          '</span></th><td class="age" title="Updated ' +
          esc(r[4]) +
          ' UTC">' +
          (r[5] < 60 ? r[5] + 's' : Math.floor(r[5] / 60) + 'm') +
          '</td>'
        sides.forEach((s, i) => {
          const val = r[7][s],
            win = highlight[i] && Number(val?.[0]) === high[i]
          row +=
            '<td>' +
            (val
              ? (win
                  ? '<strong class="best" title="Highest price">' +
                    icons.Trophy +
                    '<span class="reader">Highest price </span>'
                  : '') +
                esc(val[state.format] ?? '—') +
                (win ? '</strong>' : '')
              : '—') +
            '</td>'
        })
        return row + '</tr>'
      })
      .join('')
    const entity = state.venue === 'Books' ? 'book' : state.venue === 'Prediction' ? 'market' : 'exchange'
    $('prices').innerHTML =
      '<table class="s' +
      sides.length +
      '" aria-label="' +
      esc(title(state.kind)) +
      '"><thead><tr><th scope="col">' +
      data.length +
      ' ' +
      entity +
      (data.length > 1 ? 's' : '') +
      '</th><th scope="col" class="age">Age</th>' +
      head +
      '</tr></thead><tbody>' +
      body +
      '</tbody></table>'
    $('highest').hidden = !highlight.some(Boolean)
    $('more').hidden = data.length <= 5
    $('more').innerHTML = (expanded ? 'Show fewer' : 'Show all ' + data.length) + icons.ChevronDown
    $('more').classList.toggle('open', expanded)
    const complete = data.filter((r) => sides.every((s) => r[7][s]))
    const ok = !lay && state.kind !== 'moneyline_3way' && state.kind !== 'player_first_basket' && state.venue === 'Books' && sides.length === 2 && complete.length > 0
    $('prob').hidden = !ok
    if (!ok) return
    let percentages = complete
      .map((r) => {
        const [a, b] = sides.map((s) => +r[7][s][0])
        return (100 * b) / (a + b)
      })
      .sort((a, b) => a - b)
    const mid = percentages.length / 2,
      p = (percentages[Math.ceil(mid) - 1] + percentages[Math.floor(mid)]) / 2
    const pct = Math.round(p * 10) / 10
    $('prob').innerHTML =
      '<div class="cap"><h2>' +
      icons.ChartPie +
      'No-vig split</h2><span class="sub">' +
      (complete.length > 1 ? 'Median · ' + complete.length + ' books' : '1 book') +
      '</span></div><div class="splitlabels"><span>' +
      dot(0) +
      esc(labels[0]) +
      ' <b>' +
      pct.toFixed(1) +
      '%</b></span><span>' +
      esc(labels[1]) +
      ' <b>' +
      (100 - pct).toFixed(1) +
      '%</b> ' +
      dot(1) +
      '</span></div><span class="track"><i style="width:' +
      p +
      '%"></i></span>'
  }
  for (let id of ['period', 'person', 'venue', 'line', 'kind'])
    $(id).onchange = (e) => {
      if (id === 'kind') return pick(e.target.value)
      state[id] = e.target.value
      if (id !== 'line') state.line = ''
      state.more = false
      draw()
    }
  $('tabs').onclick = (e) => {
    const btn = e.target.closest('button')
    if (btn) pick(btn.dataset.k === 'players' ? (M.player_points ? 'player_points' : kinds.find(k => bucket(k) === 'players')) : btn.dataset.k)
  }
  for (let [i, id] of ['dec', 'us'].entries())
    $(id).onclick = () => {
      state.format = i
      $('dec').setAttribute('aria-pressed', !i)
      $('us').setAttribute('aria-pressed', !!i)
      prices()
    }
  $('more').onclick = () => {
    state.more = !state.more
    prices()
    if (!state.more) $('tabs').scrollIntoView({ block: 'nearest' })
  }
  $('browse').onclick = () => {
    $('menu').innerHTML = Object.entries(G).filter(([,keys])=>keys.some(k=>M[k]))
      .map(
        ([name, keys]) =>
          '<h3>' +
          esc(name) +
          '</h3>' +
          keys
            .filter((k) => M[k])
            .map((k) => {
              const n = unique(M[k].map((r) => r[3])).length
              return (
                '<button data-k="' +
                esc(k) +
                '"><span>' +
                esc(N[k].replace(' · Alt', '')) +
                '</span><small>' +
                n +
                ' source' +
                (n === 1 ? '' : 's') +
                '</small>' +
                (k === state.kind ? icons.Check : icons.ChevronRight) +
                '</button>'
              )
            })
            .join(''),
      )
      .join('')
    $('catalog').showModal()
    $('catalog').scrollTop = 0
  }
  $('close').onclick = () => $('catalog').close()
  $('menu').onclick = (e) => {
    const b = e.target.closest('button')
    if (b) {
      $('catalog').close()
      state.period = 'game'
      state.venue = 'Books'
      pick(b.dataset.k)
      $('oddsPanel').scrollIntoView({ block: 'start' })
    }
  }
  draw()
}
