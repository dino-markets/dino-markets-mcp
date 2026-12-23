// The history endpoint records main-line changes as [Unix seconds, point] or
// [Unix seconds, decimal, American]. Never connect them to the later /odds snapshot.
function createChart({ $, db, history: H, state, unique, esc, signed }) {
  const { markets: M, books: B } = db
  const timeStr = (t) => new Date(t * 1000).toISOString(),
    day = (t) => +timeStr(t).slice(8, 10)
  const month = t => new Date(t * 1000).toLocaleString('en-GB', {month:'short', timeZone:'UTC'})
  const date = t => day(t) + ' ' + month(t)
  const prettyTime = t => date(t) + ' · ' + timeStr(t).slice(11, 19)
  const colors = ['var(--accent)', 'var(--chart-3)', 'var(--up)', 'var(--chart-4)']
  const defaults = db.defaults
  const choicesByVenue = { Books: defaults }
  const ordered = ['home', 'away', 'draw', 'over', 'under', 'Yes', 'No']
  const shortNames = { home: db.homeLabel, away: db.awayLabel, draw: 'Draw', over: 'Over', under: 'Under' }

  let outcome = 'home',
    chart = null,
    emphasis = null,
    pending = []
  $('outcome').onchange = (e) => {
    outcome = e.target.value
    renderHistory()
  }
  $('fold').onclick = () => {
    $('graph').hidden = !$('graph').hidden
    $('fold').setAttribute('aria-expanded', !$('graph').hidden)
    if (!$('graph').hidden) plot()
  }
  const brand = (b) =>
    Object.prototype.hasOwnProperty.call(db.logos,B[b][2]) ? '<img width="18" height="18" alt="" src="' + db.logos[B[b][2]] + '">' : ''
  const label = (b) => esc(B[b][0])
  $('changeBooks').onclick = () => {
    pending = chart.series.map((s) => s.b)
    $('findBook').value = ''
    $('pickerTitle').textContent =
      'Compare ' + { Books: 'sportsbooks', Exchanges: 'exchanges', Prediction: 'prediction markets' }[state.venue]
    const sorted = unique([...pending, ...chart.ids])
    $('choices').innerHTML =
      sorted
        .map(
          (b) =>
            '<label><input type="checkbox" value="' +
            esc(b) +
            '">' +
            brand(b) +
            '<span>' +
            label(b) +
            '</span></label>',
        )
        .join('') + '<p id="noMatches" hidden>No matches</p>'
    updatePicker()
    $('picker').showModal()
    $('choices').scrollTop = 0
  }
  function updatePicker() {
    const term = $('findBook').value.trim().toLowerCase()
    let found = 0
    for (const input of $('choices').querySelectorAll('input')) {
      input.checked = pending.includes(input.value)
      input.disabled = !input.checked && pending.length === 4
      input.parentElement.hidden = !B[input.value][0].toLowerCase().includes(term)
      if (!input.parentElement.hidden) found++
    }
    $('noMatches').hidden = !!found
    $('selectionCount').textContent = pending.length + ' of 4 selected'
    $('applyPick').disabled = !pending.length
  }
  $('choices').onchange = (e) => {
    const el = e.target
    pending = el.checked ? [...pending, el.value] : pending.filter((b) => b !== el.value)
    updatePicker()
  }
  $('findBook').oninput = updatePicker
  $('cancelPick').onclick = () => $('picker').close()
  $('applyPick').onclick = () => {
    choicesByVenue[state.venue] = pending.slice()
    $('picker').close()
    if ($('graph').hidden) $('fold').click()
    emphasis = null
    renderHistory()
  }
  $('seriesKeys').onclick = (e) => {
    const btn = e.target.closest('button')
    if (btn) {
      emphasis = emphasis === btn.dataset.book ? null : btn.dataset.book
      highlight()
    }
  }
  function highlight() {
    for (const element of $('history').querySelectorAll('#seriesKeys button, #canvas [data-book]')) {
      const on = element.dataset.book === emphasis
      if (element.tagName === 'BUTTON') element.setAttribute('aria-pressed', String(on))
      element.classList.toggle('quiet', !!emphasis && !on)
    }
    for (const el of $('history').querySelectorAll('#canvas .solid'))
      el.style.display = el.dataset.book === emphasis ? '' : 'none'
  }
  function renderHistory() {
    const { kind, period, person, venue } = state,
      spread = kind === 'spread'
    const map = H.series[[kind, period, person].join('|')] || {}
    const sources = Object.keys(map)
      .filter((b) => B[b]?.[1] === venue)
      .sort((a, b) => B[a][0].localeCompare(B[b][0]))

    $('history').hidden = !sources.length
    if (!sources.length) {
      chart = null
      return
    }
    const keys = ordered.filter((k) => sources.some((b) => map[b][k]))
    if (!keys.includes(outcome)) outcome = keys[0]
    $('outcome').replaceChildren(...keys.map((k) => new Option(shortNames[k] || k, k)))
    $('outcome').value = outcome
    $('outcome').hidden = keys.length === 1
    const ids = sources.filter((b) => map[b][outcome])
    const quotes = M[kind].filter((r) => r[0] === period && r[1] === person && r[6] && r[7][outcome])
    const prefs = choicesByVenue[venue] || defaults
    let selected = prefs.filter((b) => ids.includes(b))
    if (!choicesByVenue[venue] || prefs === defaults || !selected.length)
      selected = unique([
        ...selected,
        'pinnacle',
        'bovada',
        'betmgm',
        ...ids.filter((b) => quotes.some((r) => r[3] === b)),
        ...ids,
      ])
        .filter((b) => ids.includes(b))
        .slice(0, prefs.length)
    if (!selected.includes(emphasis)) emphasis = null
    const isLine = map[selected[0]][outcome][0].length === 2
    const fmt = (v) => (!v ? '—' : isLine ? (spread ? signed(v[1]) : String(v[1])) : (v[1 + state.format] ?? '—'))
    const palette = [...colors]
    const slots = new Map(selected.filter((b) => prefs.includes(b)).map((b) => [b, colors[prefs.indexOf(b)]]))
    const unused = palette.filter((c) => ![...slots.values()].includes(c))
    const series = selected.map((b) => {
      const points = map[b][outcome],
        recs = quotes.filter((r) => r[3] === b)
      let snap = null
      if (recs.length === 1) {
        const r = recs[0],
          v = r[7][outcome],
          stamp = H.captured - r[5]
        if (stamp > H.cut && (!isLine || v[2] != null)) snap = isLine ? [stamp, +v[2]] : [stamp, v[0], v[1]]
      }
      return { b, points, snap, color: slots.get(b) || unused.shift() }
    })
    const word = venue === 'Books' ? 'book' : venue === 'Exchanges' ? 'exchange' : 'market'
    $('howMany').textContent = series.length + ' ' + word + (series.length === 1 ? '' : 's')
    $('hTitle').textContent = isLine
      ? 'Line movement'
      : keys.length === 1
        ? 'Price movement · ' + (shortNames[outcome] || outcome)
        : 'Price movement'
    $('seriesKeys').innerHTML = series
      .map(({ b, points, snap, color }) => {
        const first = points[0],
          last = snap || points.at(-1)
        const title =
          B[b][0] +
          ' · ' +
          fmt(first) +
          ' at ' +
          prettyTime(first[0]) +
          ' → ' +
          fmt(last) +
          ' at ' +
          prettyTime(last[0]) +
          ' UTC' +
          (snap ? '' : ' · History only')
        return (
          '<button title="' +
          esc(title) +
          '" aria-label="Highlight ' +
          esc(title) +
          '" data-book="' +
          esc(b) +
          '" style="--series-color:' +
          color +
          '"><span><i></i>' +
          brand(b) +
          '<b>' +
          label(b) +
          '</b></span><strong>' +
          esc(fmt(first)) +
          '<em>→</em><b>' +
          esc(fmt(last)) +
          '</b>' +
          (!snap ? '<small>Hist.</small>' : '') +
          '</strong></button>'
        )
      })
      .join('')
    const all = series.flatMap((s) => s.points)
    const times = unique(all.map((a) => a[0])).sort((a, b) => a - b)
    const hasSnapshot = series.some((s) => s.snap)
    const first = times[0]
    const days = timeStr(first).slice(0,10) === timeStr(H.cut).slice(0,10) ? date(first) :
      (month(first) === month(H.cut) ? day(first) : date(first)) + '–' + date(H.cut)
    $('histKey').innerHTML = '<i></i>History · ' + days
    $('gapKey').hidden = $('quoteKey').hidden = !hasSnapshot
    chart = { series, ids, fmt, isLine, spread, times, hasSnapshot }
    plot()
  }
  function plot() {
    if (!chart || $('graph').hidden) return
    const { series, fmt, isLine, spread, times, hasSnapshot } = chart
    const samples = series.flatMap((s) => (s.snap ? [...s.points, s.snap] : s.points))
    const el = $('plot'),
      W = el.clientWidth,
      height = el.clientHeight
    if (!W) return
    const narrow = W < 520
    const values = samples.map((v) => +v[1])
    let min = values.reduce((a,b)=>Math.min(a,b)),
      max = values.reduce((a,b)=>Math.max(a,b))
    const end = samples.reduce((t,a)=>Math.max(t,a[0]),times[0])
    const dur = end - times[0]
    const t0 = times[0] - (dur ? 0 : 1800),
      t1 = end + (dur ? 0 : 1800)
    const pow = Math.pow(10, Math.floor(Math.log10((max - min || 1) / 4)))
    const step =
      max === min
        ? isLine
          ? 0.5
          : 0.01
        : [1, 2, 2.5, 5, 10].map((n) => n * pow).find((n) => n >= (max - min) / 4) || 10 * pow
    const tick =
      isLine && max - min >= 4 && max - min <= 6 ? 1 : isLine ? Math.max(0.5, step) : Math.max(0.001, step)
    if (max === min) {
      min -= tick
      max += tick
    }
    let lo = +(Math.floor(min / tick + 1e-7) * tick).toFixed(4),
      hi = +(Math.ceil(max / tick - 1e-7) * tick).toFixed(4)
    if (
      isLine &&
      values.every((v) => Math.abs(v % 1) === 0.5) &&
      (tick === 1 || (max - min <= 6 && max - min >= 4))
    ) {
      lo = min
      hi = max
    }
    const yLabel = (v) =>
      isLine
        ? spread
          ? signed(+v.toFixed(2))
          : String(+v.toFixed(2))
        : state.format
          ? v <= 1
            ? ''
            : signed(v >= 2 ? Math.round((v - 1) * 100) : Math.round(-100 / (v - 1)))
          : v.toFixed(3)
    const top = 17,
      bottom = height - 29,
      left = 12 + Math.max(yLabel(hi).length, yLabel(lo).length, 4) * (narrow ? 6 : 7),
      right = W - 21
    const x = (t) => left + ((t - t0) / (t1 - t0)) * (right - left),
      y = (v) => bottom - ((v - lo) / (hi - lo)) * (bottom - top)
    const dot = (a, r, c) =>
      '<circle cx="' +
      x(a[0]) +
      '" cy="' +
      y(+a[1]) +
      '" r="' +
      r +
      '" fill="' +
      c +
      '" stroke="var(--white)" stroke-width="1.5"/>'
    const line = (x1, y1, x2, y2, c = 'var(--line)') =>
      '<line x1="' +
      x1 +
      '" y1="' +
      y1 +
      '" x2="' +
      x2 +
      '" y2="' +
      y2 +
      '" stroke="' +
      c +
      '" stroke-dasharray="3 4"/>'
    const txt = (xx, yy, str, align = 'middle') =>
      '<text fill="var(--muted)" x="' + xx + '" y="' + yy + '" text-anchor="' + align + '">' + esc(str) + '</text>'
    let html =
      '<defs><pattern id="gap" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M0 6L6 0" stroke="var(--line)" stroke-width="1"/></pattern></defs>'
    for (let v = lo; v <= hi + 0.00001; v += tick)
      html += line(left, y(v), right, y(v)) + txt(left - 9, y(v) + 4, yLabel(v), 'end')
    const stamp = t => dur > 48 * 3600 ? date(t) : timeStr(t).slice(11, 16)
    let ticks = dur ? [t0, t1] : [times[0]]
    const spacing =
      [60, 300, 600, 900, 1800, 3600, 7200, 10800, 14400, 21600, 43200, 86400, 172800, 259200].find(
        (n) => n >= (t1 - t0) / (narrow ? 5 : 9),
      ) || 345600
    for (let t = Math.ceil(t0 / spacing) * spacing; dur && t < t1; t += spacing)
      if (Math.min(x(t) - left, right - x(t)) > (narrow ? 45 : 60)) ticks.push(t)
    for (const t of ticks) html += txt(x(t), height - 6, stamp(t))
    if (hasSnapshot)
      html +=
        '<rect x="' +
        x(H.cut) +
        '" y="' +
        (top - 6) +
        '" width="' +
        (right - x(H.cut)) +
        '" height="' +
        (bottom - top + 6) +
        '" fill="url(#gap)"/>' +
        line(x(H.cut), top - 6, x(H.cut), bottom, 'var(--line-strong)')
    const valueAt = (s, t) => {
      const p = s.points
      if (t < p[0][0] || t > p.at(-1)[0]) return null
      let l = 0,
        r = p.length
      while (l + 1 < r) {
        const mid = (l + r) >> 1
        if (p[mid][0] <= t) l = mid
        else r = mid
      }
      return p[l]
    }
    const attrs = (s) => ' data-book="' + esc(s.b) + '" stroke="' + s.color + '" stroke-width="2.7" fill="none"'
    const diamond = (px, py, c, r = 6) =>
      '<path d="M' +
      px +
      ' ' +
      (py - r) +
      'l' +
      r +
      ' ' +
      r +
      ' -' +
      r +
      ' ' +
      r +
      ' -' +
      r +
      ' -' +
      r +
      'Z" fill="' +
      c +
      '" stroke="var(--white)" stroke-width="1.4"/>'
    // Split horizontal runs only when two or more sources share the exact same value.
    const segments = []
    for (const s of series) {
      let d = ''
      for (let i = 1; i < s.points.length; i++) {
        const a = s.points[i - 1],
          b = s.points[i]
        d += 'M' + x(b[0]) + ' ' + y(+a[1]) + 'V' + y(+b[1])
      }
      html += '<path' + attrs(s) + ' d="' + d + '"/>'
    }
    for (let i = 0; i < times.length - 1; i++) {
      const a = times[i],
        b = times[i + 1],
        groups = new Map()
      for (const s of series) {
        const val = valueAt(s, a)
        if (!val || s.points.at(-1)[0] < b) continue
        const k = +val[1]
        if (!groups.has(k)) groups.set(k, [])
        groups.get(k).push(s)
      }
      for (const [v, set] of groups) {
        const key = set.map((s) => s.b).join('|')
        const last = segments.slice(-series.length).find((e) => e.key === key && e.v === v && e.b === a)
        if (last) last.b = b
        else segments.push({ a, b, v, set, key })
      }
    }
    for (const { a, b, v, set } of segments) {
      const d = 'M' + x(a) + ' ' + y(v) + 'H' + x(b),
        n = set.length,
        len = Math.min(narrow ? 5 : 7, (x(b) - x(a)) / n)
      set.forEach((s, i) => {
        const gaps =
          n > 1 ? ' stroke-dasharray="' + len + ' ' + len * (n - 1) + '" stroke-dashoffset="' + -len * i + '"' : ''
        html += '<path' + attrs(s) + gaps + ' d="' + d + '"/>'
        if (n > 1) html += '<path class="solid"' + attrs(s) + ' d="' + d + '"/>'
      })
    }
    const snaps = []
    for (const s of series) {
      const p = s.points
      html += '<g data-book="' + esc(s.b) + '">'
      for (const [i, a] of p.entries()) {
        const end = i === 0 || i === p.length - 1
        if (end || (p.length < 25 && a[1] !== p[i - 1][1])) html += dot(a, end ? 4 : 3, s.color)
      }
      html += '</g>'
      if (s.snap) {
        const other = snaps.find((v) => Math.abs(x(v.a[0]) - x(s.snap[0])) < 5 && +v.a[1] === +s.snap[1])
        if (other) other.items.push(s)
        else snaps.push({ a: s.snap, items: [s] })
      }
    }
    for (const { items } of snaps)
      items.forEach((s, i) => {
        html +=
          '<g data-book="' +
          esc(s.b) +
          '">' +
          diamond(x(s.snap[0]), y(+s.snap[1]), s.color, 6.5 + 3 * (items.length - i - 1)) +
          '</g>'
      })
    $('canvas').innerHTML = html + '<g id="marker"></g>'
    highlight()
    const card = $('hovercard'),
      marker = $('marker')
    const last = times.length - 1 + Number(hasSnapshot)
    let idx = last
    el.setAttribute('aria-valuemin', '0')
    el.setAttribute('aria-valuemax', last)
    function clear() {
      marker.innerHTML = ''
      card.hidden = true
    }
    function show(i, silent = false, at = times[i]) {
      idx = i
      const isSnap = i === times.length,
        t = at,
        xp = isSnap ? right : x(t)
      const group = series.map((s) => ({ ...s, a: isSnap ? s.snap : valueAt(s, t) }))
      const title = isSnap ? date(H.captured) + ' · Snapshot UTC' : prettyTime(t) + ' UTC'
      el.setAttribute('aria-valuenow', i)
      el.setAttribute('aria-valuetext', title + ' ' + group.map((s) => B[s.b][0] + ' ' + fmt(s.a)).join(', '))
      if (silent) return
      marker.innerHTML = isSnap
        ? ''
        : line(xp, top - 6, xp, bottom, 'var(--muted)') +
          group
            .filter((s) => s.a)
            .map((s) => dot([t, s.a[1]], 4.8, s.color))
            .join('')
      card.hidden = false
      card.innerHTML =
        '<span>' +
        title +
        '</span>' +
        group
          .map(
            (s) =>
              '<div><i style="background:' +
              s.color +
              '"></i>' +
              label(s.b) +
              (isSnap && s.a ? '<time>' + timeStr(s.a[0]).slice(11, 19) + '</time>' : '') +
              '<b>' +
              esc(fmt(s.a)) +
              '</b></div>',
          )
          .join('')
      card.style.left =
        Math.max(0, Math.min(W - card.offsetWidth, xp > W / 2 ? xp - card.offsetWidth - 10 : xp + 10)) + 'px'
    }
    clear()
    show(idx, true)
    el.onpointermove = (e) => {
      const px = e.clientX - el.getBoundingClientRect().left
      if (hasSnapshot && px > x(H.cut)) {
        if (series.some((s) => s.snap && Math.abs(px - x(s.snap[0])) < 11) || px >= right) return show(last)
        clear()
        card.hidden = false
        card.innerHTML = '<span>After ' + timeStr(H.cut).slice(11,16) + ' UTC</span>History unavailable'
        card.style.left = Math.max(0, right - card.offsetWidth - 10) + 'px'
        return
      }
      const when = Math.min(
        times.at(-1),
        Math.max(times[0], Math.round(t0 + ((px - left) * (t1 - t0)) / (right - left))),
      )
      let j = 0
      while (j < times.length - 1 && times[j + 1] <= when) j++
      if (
        j + 1 < times.length &&
        Math.abs(px - x(times[j + 1])) < 3 &&
        Math.abs(px - x(times[j + 1])) < Math.abs(px - x(times[j]))
      )
        j++
      show(j, false, Math.abs(px - x(times[j])) < 3 ? times[j] : when)
    }
    el.onpointerleave = (e) => {
      if (e.pointerType !== 'touch') clear()
    }
    el.onblur = clear
    el.onpointerdown = (e) => {
      el.focus({ preventScroll: true })
      el.onpointermove(e)
    }
    el.onfocus = () => show(idx)
    el.onkeydown = (e) => {
      const dest = { ArrowRight: idx + 1, ArrowLeft: idx - 1, Home: 0, End: last }[e.key]
      if (dest != null) {
        e.preventDefault()
        show(Math.min(last, Math.max(0, dest)))
      }
      if (e.key === 'Escape') clear()
    }
  }
  new ResizeObserver(plot).observe($('plot'))

  return renderHistory
}
