/* Khabar — operator dashboard.
   Polls GET /api/status every 3s. Falls back to the mock file when the
   backend is not running, so the UI never shows an error screen. */
(function () {
  'use strict';

  var POLL_MS = 3000;
  var MOCK_URL = '../static/mock/status.json';
  var usingMock = false;
  var lastLogKey = '';

  var LABEL = {
    idle: 'Not alerted',
    alerted: 'Waiting',
    safe: 'Safe',
    help: 'Needs help',
    silent: 'No reply'
  };
  var ORDER = { help: 0, silent: 1, alerted: 2, safe: 3, idle: 4 };

  var el = {
    gw: document.getElementById('gw'),
    queue: document.getElementById('queue'),
    speed: document.getElementById('speed'),
    clock: document.getElementById('clock'),
    mockchip: document.getElementById('mockchip'),
    band: document.getElementById('band'),
    badge: document.getElementById('badge'),
    bandTitle: document.getElementById('bandTitle'),
    bandSub: document.getElementById('bandSub'),
    actions: document.getElementById('actions'),
    totals: document.getElementById('totals'),
    clusters: document.getElementById('clusters'),
    log: document.getElementById('log'),
    simpanel: document.getElementById('simpanel')
  };

  /* ---------- helpers ---------- */

  function esc(s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function num(v) { return (typeof v === 'number' && isFinite(v)); }
  function hhmm(iso) {
    if (!iso) { return '--:--'; }
    var m = String(iso).match(/T(\d{2}):(\d{2})/);
    return m ? m[1] + ':' + m[2] : '--:--';
  }
  function hhmmss(iso) {
    if (!iso) { return '--:--:--'; }
    var m = String(iso).match(/T(\d{2}):(\d{2}):(\d{2})/);
    return m ? m[1] + ':' + m[2] + ':' + m[3] : '--:--:--';
  }

  /* ---------- fetching ---------- */

  function load() {
    fetch('/api/status', { cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) { throw new Error('bad status'); }
        return r.json();
      })
      .then(function (d) { usingMock = false; paint(d); })
      .catch(function () {
        fetch(MOCK_URL, { cache: 'no-store' })
          .then(function (r) { return r.json(); })
          .then(function (d) { usingMock = true; paint(d); })
          .catch(function () { /* nothing to show; keep last frame */ });
      });
  }

  function post(path, body) {
    return fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    }).then(function (r) { return r.json(); })
      .catch(function () { return { ok: false, error: 'backend not reachable' }; })
      .then(function (res) {
        if (res && res.ok === false) { window.alert('Could not do that: ' + (res.error || 'unknown error')); }
        load();
      });
  }

  /* ---------- painting ---------- */

  function paint(d) {
    d = d || {};
    paintTop(d);
    paintBand(d.alert);
    paintTotals(d.totals);
    paintClusters(d.clusters);
    paintLog(d.log);
  }

  function paintTop(d) {
    var g = d.gateway || {};
    var ok = !!g.connected;
    el.gw.innerHTML = '<span class="dot ' + (ok ? 'dot--ok' : 'dot--bad') + '"></span>' +
      'Gateway: ' + esc(g.mode || '--') + ' &middot; ' + (ok ? 'connected' : 'offline');
    el.queue.textContent = 'Queue ' + (num(g.queue_length) ? g.queue_length : 0);
    el.speed.textContent = 'Speed ×' + (num(d.demo_speed) ? d.demo_speed : 1);
    el.clock.textContent = hhmmss(d.server_time);
    el.mockchip.hidden = !usingMock;
  }

  function paintBand(a) {
    var cls = 'band';
    var title, sub, level = null, state = 'none';

    if (a && a.status && a.status !== 'none' && a.status !== 'ended') {
      state = a.status;
      level = a.level || null;
      if (a.status === 'pending') {
        cls += ' band--pending';
        title = 'Awaiting second confirmation';
        var got = num(a.spotter_reports) ? a.spotter_reports : 0;
        sub = got + (got === 1 ? ' spotter report' : ' spotter reports') +
          (a.sensor_confirmed ? ', sensor confirms' : ', no sensor confirmation') +
          '. Needs a second spotter or a sensor rise. Operator can force the broadcast.';
      } else {
        cls += level ? ' band--' + level.toLowerCase() : '';
        var word = level === 'F3' ? 'danger' : (level === 'F2' ? 'warning' : 'watch');
        title = (level || '--') + ' ' + word + ' · source ' + esc(a.source_place || 'unknown');
        var by = [];
        if (num(a.spotter_reports) && a.spotter_reports > 0) {
          by.push(a.spotter_reports + (a.spotter_reports === 1 ? ' spotter' : ' spotters'));
        }
        if (a.sensor_confirmed) { by.push('sensor rise'); }
        sub = 'Confirmed by ' + (by.length ? by.join(' and ') : 'operator') +
          ' · broadcast ' + hhmm(a.created_at);
      }
    } else {
      title = 'No active alert';
      sub = a && a.status === 'ended'
        ? 'All clear sent. Everyone reset to not alerted.'
        : 'Waiting for a spotter message or an operator trigger.';
    }

    el.band.className = cls;
    el.bandTitle.textContent = title;
    el.bandSub.textContent = sub;

    if (level) {
      el.badge.hidden = false;
      el.badge.textContent = level;
      el.badge.className = 'badge badge--' + level;
    } else {
      el.badge.hidden = true;
    }

    // Primary button depends on the state.
    var primary = state === 'pending' ? 'force' : (state === 'active' ? 'end' : 'trigger');
    var btns = el.actions.querySelectorAll('button');
    for (var i = 0; i < btns.length; i++) {
      var act = btns[i].getAttribute('data-act');
      btns[i].className = 'btn' + (act === primary ? ' btn--primary' : '');
      btns[i].disabled = (act === 'force' && state !== 'pending') ||
                         (act === 'end' && state !== 'active');
    }
  }

  function paintTotals(t) {
    t = t || {};
    var items = [
      ['people', 'people', 'var(--ink)'],
      ['idle', LABEL.idle, 'var(--idle)'],
      ['alerted', LABEL.alerted, 'var(--waiting)'],
      ['safe', LABEL.safe, 'var(--safe)'],
      ['help', LABEL.help, 'var(--help)'],
      ['silent', LABEL.silent, 'var(--silent-text)']
    ];
    var html = '';
    for (var i = 0; i < items.length; i++) {
      var k = items[i][0];
      html += '<div class="totals__item">' +
        '<span class="totals__n" style="color:' + items[i][2] + '">' + (num(t[k]) ? t[k] : 0) + '</span>' +
        '<span class="totals__l">' + esc(items[i][1]) + '</span></div>';
    }
    el.totals.innerHTML = html;
  }

  function paintClusters(list) {
    if (!Array.isArray(list)) { list = []; }
    var sorted = list.slice().sort(function (a, b) {
      return (num(a.order) ? a.order : 99) - (num(b.order) ? b.order : 99);
    });
    var html = '';
    for (var i = 0; i < sorted.length; i++) { html += clusterHtml(sorted[i]); }
    el.clusters.innerHTML = html || '<p class="log__empty">No clusters configured.</p>';
  }

  function clusterHtml(c) {
    c = c || {};
    var counts = c.counts || {};
    var ml = c.minutes_left;

    var countHtml;
    if (!num(ml)) {
      countHtml = '<span class="cluster__min">&mdash;</span><span class="cluster__minlabel">no alert</span>';
    } else if (ml < 0) {
      countHtml = '<span class="cluster__min is-arrived">Arrived</span>';
    } else {
      var cls = ml < 10 ? ' is-urgent' : (ml < 20 ? ' is-soon' : '');
      countHtml = '<span class="cluster__min' + cls + '">' + ml.toFixed(1) + '</span>' +
                  '<span class="cluster__minlabel">min left</span>';
    }

    var keys = ['safe', 'help', 'silent', 'alerted', 'idle'];
    var total = 0, i;
    for (i = 0; i < keys.length; i++) { total += num(counts[keys[i]]) ? counts[keys[i]] : 0; }
    var bar = '';
    if (total > 0) {
      for (i = 0; i < keys.length; i++) {
        var v = num(counts[keys[i]]) ? counts[keys[i]] : 0;
        if (v > 0) {
          var name = keys[i] === 'alerted' ? 'waiting' : keys[i];
          bar += '<i class="bar__' + name + '" style="width:' + ((v / total) * 100) + '%"></i>';
        }
      }
    } else {
      bar = '<i class="bar__idle" style="width:100%"></i>';
    }

    var legend = [];
    if (counts.safe) { legend.push(counts.safe + ' safe'); }
    if (counts.help) { legend.push(counts.help + ' needs help'); }
    if (counts.silent) { legend.push(counts.silent + ' no reply'); }
    if (counts.alerted) { legend.push(counts.alerted + ' waiting'); }
    if (counts.idle) { legend.push(counts.idle + ' not alerted'); }

    var lead = c.lead || {};
    var people = Array.isArray(c.people) ? c.people.slice() : [];
    people.sort(function (a, b) {
      var x = ORDER[a && a.status] === undefined ? 9 : ORDER[a.status];
      var y = ORDER[b && b.status] === undefined ? 9 : ORDER[b.status];
      return x - y;
    });
    var rows = '';
    for (i = 0; i < people.length; i++) { rows += personHtml(people[i]); }

    return '<div class="cluster">' +
      '<div class="cluster__head">' +
        '<div class="cluster__row"><span class="cluster__name">' + esc(c.name || 'Cluster') + '</span>' +
        '<span class="cluster__arr">arrival ' + (num(c.arrival_minutes) ? c.arrival_minutes : '--') + ' min</span></div>' +
        '<div class="cluster__count">' + countHtml + '</div>' +
      '</div>' +
      '<div class="bar">' + bar + '</div>' +
      '<div class="bar__legend">' + esc(legend.join(' · ') || 'no one registered') + '</div>' +
      '<div class="cluster__lead"><b>Lead: ' + esc(lead.name || 'not assigned') + '</b>' +
        (lead.phone ? '<span>' + esc(lead.phone) + '</span>' : '') + '</div>' +
      '<div class="people">' + (rows || '<p class="log__empty">No people in this cluster.</p>') + '</div>' +
      '</div>';
  }

  function personHtml(p) {
    p = p || {};
    var status = LABEL[p.status] ? p.status : 'idle';
    var meta = '';
    if (status === 'help') {
      var n = num(p.help_count) ? p.help_count : null;
      var who = p.assigned_helper;
      meta = '<span class="person__meta' + (who ? '' : ' is-unassigned') + '">' +
        (n ? n + ' people · ' : '') + (who ? esc(who) + ' going' : 'unassigned') + '</span>';
    } else if (status === 'silent') {
      meta = '<span class="person__meta">retry \u00d7' + (num(p.retries) ? p.retries : 0) + '</span>';
    }
    var role = (p.role && p.role !== 'resident') ? '<span class="person__role">' + esc(p.role) + '</span>' : '';
    // When there is extra detail to show, it replaces the phone so the row never overflows.
    var middle = meta || '<span class="person__phone">' + esc(p.phone || '') + '</span>';
    return '<div class="person">' +
      '<span class="person__name">' + esc(p.name || 'Unknown') + role + '</span>' +
      middle +
      '<span class="stat stat--' + status + '">' + LABEL[status] + '</span>' +
      '</div>';
  }

  function paintLog(list) {
    if (!Array.isArray(list)) { list = []; }
    if (!list.length) {
      el.log.innerHTML = '<p class="log__empty">Nothing yet. Events appear here as messages come in.</p>';
      lastLogKey = '';
      return;
    }
    var key = list.length + '|' + (list[0].time || '') + '|' + (list[0].text || '');
    if (key === lastLogKey) { return; }   // nothing new, keep scroll position
    lastLogKey = key;

    var html = '';
    for (var i = 0; i < list.length && i < 50; i++) {
      var e = list[i] || {};
      var type = e.type || 'system';
      html += '<div class="log__item">' +
        '<span class="log__bar log__bar--' + esc(type) + '"></span>' +
        '<span class="log__time">' + hhmm(e.time) + '</span>' +
        '<span class="log__text">' + esc(e.text || '') + '</span>' +
        '</div>';
    }
    el.log.innerHTML = html;
  }

  /* ---------- operator actions ---------- */

  el.actions.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('button') : null;
    if (!btn || btn.disabled) { return; }
    var act = btn.getAttribute('data-act');

    if (act === 'trigger') { post('/api/alert/trigger', { level: 'F3', place: 'Matta' }); }
    else if (act === 'force') {
      if (window.confirm('Broadcast this pending alert to everyone now?')) { post('/api/alert/force', {}); }
    }
    else if (act === 'end') {
      if (window.confirm('Send the all clear and reset everyone to not alerted?')) { post('/api/alert/end', {}); }
    }
    else if (act === 'reset') {
      if (window.confirm('Reset the whole demo state?')) { post('/api/reset', {}); }
    }
    else if (act === 'sim') { el.simpanel.hidden = !el.simpanel.hidden; }
  });

  document.getElementById('simSend').addEventListener('click', function () {
    var phone = document.getElementById('simPhone').value.trim();
    var text = document.getElementById('simText').value.trim();
    if (!phone || !text) { return; }
    post('/api/simulate/reply', { phone: phone, text: text });
  });
  document.getElementById('simClose').addEventListener('click', function () {
    el.simpanel.hidden = true;
  });

  /* ---------- go ---------- */
  load();
  setInterval(load, POLL_MS);
})();
