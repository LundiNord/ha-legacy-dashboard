/* Legacy Dashboard client. ES5 only: it has to run on iOS 9 Safari and
 * Android 4.4 WebView. No arrow functions, let/const, template strings,
 * Promise or fetch. The page works without this file (forms POST and the
 * server redirects back); this adds live refresh, the clock and relative times. */
(function () {
  'use strict';
  var body = document.body;
  var ver = body.getAttribute('data-ver');
  var rev = parseInt(body.getAttribute('data-rev'), 10) || 0;
  var dash = body.getAttribute('data-d');
  var view = body.getAttribute('data-v');
  var more = body.getAttribute('data-e') || '';
  /* The demo site (tools/demo) is static: no live updates, buttons only explain. */
  var demo = body.getAttribute('data-demo') === '1';
  var I18N = parse(body.getAttribute('data-i18n')) || {};
  function T(k, d) { return I18N[k] || d; }
  var DAYS = I18N.daysShort || ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  var MONTHS = I18N.monthsShort || ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var loading = false, again = false, lastSeen = new Date().getTime();

  function xhr(method, url, data, cb) {
    var x = new XMLHttpRequest();
    x.open(method, url, true);
    x.setRequestHeader('X-Requested-With', 'XMLHttpRequest');
    if (data) { x.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded'); }
    x.onreadystatechange = function () {
      if (x.readyState === 4) { cb(x.status, x.responseText); }
    };
    x.send(data || null);
  }

  function parse(t) { try { return JSON.parse(t); } catch (e) { return null; } }
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function hasClass(el, c) { return (' ' + el.className + ' ').indexOf(' ' + c + ' ') >= 0; }
  function addClass(el, c) { if (!hasClass(el, c)) { el.className += ' ' + c; } }
  function rmClass(el, c) { el.className = (' ' + el.className + ' ').replace(' ' + c + ' ', ' ').replace(/^\s+|\s+$/g, ''); }

  function setOffline(off) {
    var el = document.getElementById('offline');
    if (el) { if (off) { addClass(el, 'show'); } else { rmClass(el, 'show'); } }
  }

  /* ---- clock and relative times ---- */
  function relText(sec) {
    var s = Math.abs(sec), n, unit;
    if (s < 60) { return T('now', 'now'); }
    if (s >= 86400) { n = Math.floor(s / 86400); unit = T(n === 1 ? 'day' : 'days', 'day'); }
    else if (s >= 3600) { n = Math.floor(s / 3600); unit = T(n === 1 ? 'hour' : 'hours', 'hour'); }
    else { n = Math.round(s / 60); unit = T(n === 1 ? 'minute' : 'minutes', 'minute'); }
    var w = n + ' ' + unit;
    return sec > 0 ? T('inFmt', 'in %s').replace('%s', w) : T('agoFmt', '%s ago').replace('%s', w);
  }

  function tick() {
    var now = new Date(), i, els, el;
    els = document.querySelectorAll('[data-clock]');
    for (i = 0; i < els.length; i++) {
      el = els[i];
      var t = pad(now.getHours()) + ':' + pad(now.getMinutes());
      if (el.getAttribute('data-clock') === '1') { t += ':' + pad(now.getSeconds()); }
      if (el.textContent !== t) { el.textContent = t; }
    }
    els = document.querySelectorAll('[data-date]');
    for (i = 0; i < els.length; i++) {
      els[i].textContent = DAYS[now.getDay()] + ' ' + now.getDate() + ' ' + MONTHS[now.getMonth()];
    }
    els = document.querySelectorAll('svg[data-analog]');
    for (i = 0; i < els.length; i++) {
      el = els[i];
      var hh = el.querySelector('.ahh'), mm = el.querySelector('.ahm'), ss = el.querySelector('.ahs');
      if (hh) { hh.setAttribute('transform', 'rotate(' + ((now.getHours() % 12 + now.getMinutes() / 60) * 30) + ' 50 50)'); }
      if (mm) { mm.setAttribute('transform', 'rotate(' + (now.getMinutes() * 6) + ' 50 50)'); }
      if (ss) { ss.setAttribute('transform', 'rotate(' + (now.getSeconds() * 6) + ' 50 50)'); }
    }
    els = document.querySelectorAll('.rt');
    for (i = 0; i < els.length; i++) {
      var ts = parseInt(els[i].getAttribute('data-t'), 10);
      if (ts) { els[i].textContent = relText(ts - now.getTime() / 1000); }
    }
  }

  /* ---- screen conditions (visibility with a media query) ---- */
  function applyMq() {
    if (!window.matchMedia) { return; }
    var els = document.querySelectorAll('[data-mq]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i], show = window.matchMedia(el.getAttribute('data-mq')).matches;
      var box = (el.parentNode && hasClass(el.parentNode, 'cw')) ? el.parentNode : el;
      box.style.display = show ? '' : 'none';
    }
  }

  /* ---- masonry view: cards go into columns, each into the shortest one ----
   * Same rule as Home Assistant: columns by width (300/600/900/1200px), and
   * a card goes to the first column under 5 units, else the shortest. The
   * server sends each card's size (data-sz). Without this script the cards
   * simply wrap in rows. */
  var masonryCards = null, masonryN = 0;
  function layoutMasonry() {
    var m = document.querySelector('.masonry[data-cols]');
    if (!m) { return; }
    var i, w = window.innerWidth || document.documentElement.clientWidth, n = 0, bps = [300, 600, 900, 1200];
    for (i = 0; i < bps.length; i++) { if (w >= bps[i]) { n++; } }
    n = Math.max(1, Math.min(n, parseInt(m.getAttribute('data-cols'), 10) || 4));
    if (n === masonryN) { return; }
    masonryN = n;
    if (!masonryCards) {
      masonryCards = [];
      var all = m.querySelectorAll('.cw[data-sz]');
      for (i = 0; i < all.length; i++) { masonryCards.push(all[i]); }
    }
    var old = m.querySelector('.mcols');
    var wrap = document.createElement('div'), cols = [], sizes = [];
    wrap.className = 'mcols';
    for (i = 0; i < n; i++) {
      cols.push(document.createElement('div'));
      cols[i].className = 'mcol';
      cols[i].style.width = (100 / n) + '%';
      wrap.appendChild(cols[i]);
      sizes.push(0);
    }
    for (i = 0; i < masonryCards.length; i++) {
      var el = masonryCards[i], sz = hasClass(el, 'hidden') ? 0 : (parseInt(el.getAttribute('data-sz'), 10) || 1);
      var k = 0;
      for (var j = 0; j < n; j++) {
        if (sizes[j] < 5) { k = j; break; }
        if (sizes[j] < sizes[k]) { k = j; }
      }
      sizes[k] += sz;
      cols[k].appendChild(el);
    }
    if (old) { m.removeChild(old); }
    m.appendChild(wrap);
  }

  /* ---- camera stills: reload images that ask for it (data-refresh seconds) ---- */
  function refreshImages() {
    var imgs = document.querySelectorAll('img[data-refresh]'), now = new Date().getTime();
    for (var i = 0; i < imgs.length; i++) {
      var im = imgs[i], every = parseInt(im.getAttribute('data-refresh'), 10) * 1000;
      var last = parseInt(im.getAttribute('data-t') || '0', 10);
      if (!last) { im.setAttribute('data-t', now); continue; }
      if (every > 0 && now - last >= every) {
        var src = im.getAttribute('data-src');
        im.setAttribute('data-t', now);
        im.src = src + (src.indexOf('?') >= 0 ? '&' : '?') + '_=' + now;
      }
    }
  }

  /* ---- slideshow (custom:diashow-card) ----
   * The state is kept on the card's element, so it goes when the card goes. */
  function slidesLoad(el, st, cb) {
    xhr('GET', '/slides/' + st.id + '?_=' + new Date().getTime(), null, function (status, text) {
      var r = status === 200 ? parse(text) : null, i, j, t;
      if (r && (r.list.length || !st.list.length)) {
        st.list = r.list;
        if (el.getAttribute('data-shuffle')) {
          for (i = st.list.length - 1; i > 0; i--) {
            j = Math.floor(Math.random() * (i + 1));
            t = st.list[i]; st.list[i] = st.list[j]; st.list[j] = t;
          }
        }
      }
      st.error = r ? r.error : T('slidesLoad', 'The pictures could not be loaded');
      cb();
    });
  }

  function slidesStep(el, dir) {
    var st = el._slides, run, tries = 0, loaded = false;
    if (st.busy) { return; }
    st.busy = new Date().getTime();
    run = ++st.run;

    function done(shown) {
      var msg = shown ? '' : (st.error || (st.list.length ? T('slidesNoImage', 'No image could be loaded') : T('slidesNoImages', 'No images found')));
      el.querySelector('.diamsg').textContent = msg;
      if (!shown) {
        rmClass(st.imgs[0], 'on'); rmClass(st.imgs[1], 'on');
        st.url = null; st.list = []; st.i = -1;
      }
      st.busy = 0;
      st.next = new Date().getTime() + (shown ? st.every : 30000);
    }

    function show(item) {
      var url = /^(https?:|data:)/.test(item) ? item : '/slides/' + st.id + '/' + item;
      if (url === st.url) { done(true); return; }
      var on = hasClass(st.imgs[0], 'on') ? 0 : 1, pic = st.imgs[1 - on];
      pic.onload = function () {
        if (run !== st.run) { return; }
        pic.onload = pic.onerror = null;
        addClass(pic, 'on');
        rmClass(st.imgs[on], 'on');
        st.url = url;
        try { window.sessionStorage.setItem('slide-' + st.id, item); } catch (e3) {}
        done(true);
      };
      pic.onerror = function () { if (run === st.run) { tries++; go(); } };
      pic.src = url;
    }

    function go() {
      if (run !== st.run) { return; }
      var n = st.list.length;
      /* At the start and after each round: get the list, which may have new pictures. */
      if (!loaded && (!n || (dir > 0 && st.i + 1 >= n))) {
        loaded = true;
        var first = !n;
        slidesLoad(el, st, function () {
          if (run !== st.run) { return; }
          st.i = -1;
          if (first && !el.getAttribute('data-shuffle')) {
            /* Every tab is a new page: go on after the picture that was shown last. */
            try { st.i = st.list.indexOf(window.sessionStorage.getItem('slide-' + st.id)); } catch (e4) {}
          }
          go();
        });
        return;
      }
      if (!n || tries >= Math.min(n, 20)) { done(false); return; }
      st.i = (st.i < 0 && dir < 0) ? n - 1 : (st.i + dir + n) % n;
      show(st.list[st.i]);
    }
    go();
  }

  function slidesTick() {
    var els = document.querySelectorAll('[data-slides]'), now = new Date().getTime();
    for (var i = 0; i < els.length; i++) {
      var el = els[i], st = el._slides;
      if (hasClass(el.parentNode.parentNode, 'panel')) {
        /* The only card of a panel view fills the screen. */
        var box = el.querySelector('.diabox'), top = el.getBoundingClientRect().top + (window.pageYOffset || 0);
        var h = Math.max(200, window.innerHeight - Math.round(top) - 12) + 'px';
        if (box.style.height !== h) { box.style.paddingTop = '0'; box.style.height = h; }
      }
      if (!st) {
        st = el._slides = { id: el.getAttribute('data-slides'), imgs: el.querySelectorAll('img'), list: [], i: -1, run: 0, busy: 0, next: 0,
          every: parseFloat(el.getAttribute('data-interval')) * 1000 };
      }
      if (document.hidden) { continue; }
      if (st.busy && now - st.busy > 120000) { st.busy = 0; st.run++; st.next = 0; }
      if (!st.busy && now >= st.next) { slidesStep(el, 1); }
    }
  }

  document.addEventListener('click', function (ev) {
    var el = ev.target;
    while (el && !(el.getAttribute && el.getAttribute('data-slides'))) { el = el.parentNode; }
    if (!el || !el._slides) { return; }
    var r = el.getBoundingClientRect();
    slidesStep(el, ev.clientX - r.left < (r.right - r.left) / 3 ? -1 : 1);
  }, false);

  /* ---- refresh: swap only the cards that changed ---- */
  function refresh() {
    if (loading) { again = true; return; }
    loading = true;
    xhr('GET', '/frag?d=' + encodeURIComponent(dash) + '&v=' + encodeURIComponent(view) + '&e=' + encodeURIComponent(more) + '&_=' + new Date().getTime(), null, function (status, text) {
      loading = false;
      var r = status === 200 ? parse(text) : null;
      if (r) {
        lastSeen = new Date().getTime();
        if (r.ver !== ver) { location.reload(); return; }
        rev = r.rev;
        setOffline(!r.ok);
        /* A section whose condition ended: its cards are no longer sent. */
        var shown = document.querySelectorAll('.cw[id]');
        for (var i = 0; i < shown.length; i++) {
          if (!r.cards.hasOwnProperty(shown[i].id)) { location.reload(); return; }
        }
        var active = document.activeElement;
        for (var id in r.cards) {
          if (!r.cards.hasOwnProperty(id)) { continue; }
          var el = document.getElementById(id);
          if (!el) { location.reload(); return; }
          var c = r.cards[id];
          if (el.getAttribute('data-h') === c.h) { continue; }
          if (active && active.tagName === 'INPUT' && el.contains(active)) { continue; }
          el.innerHTML = c.html;
          el.setAttribute('data-h', c.h);
          if (c.html) { rmClass(el, 'hidden'); } else { addClass(el, 'hidden'); }
        }
        tick();
        applyMq();
      } else {
        setOffline(true);
      }
      if (again) { again = false; refresh(); }
    });
  }

  function onMessage(m) {
    if (!m) { return; }
    lastSeen = new Date().getTime();
    if (m.ver && m.ver !== ver) { location.reload(); return; }
    if (typeof m.ok === 'boolean') { setOffline(!m.ok); }
    if (m.rev !== rev) { refresh(); }
  }

  var es = null;
  function startEvents() {
    if (!window.EventSource) { return; }
    es = new EventSource('/events');
    es.onmessage = function (e) { onMessage(parse(e.data)); };
  }

  /* Poll as a fallback; also catches a stream that died silently. */
  function poll() {
    xhr('GET', '/rev?_=' + new Date().getTime(), null, function (status, text) {
      var m = status === 200 ? parse(text) : null;
      if (m) { onMessage(m); } else { setOffline(true); }
    });
  }

  /* ---- forms: post with XHR and refresh instead of a full page load ---- */
  function encodeForm(f) {
    var parts = [], els = f.elements;
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (e.name && (e.type === 'hidden' || e.type === 'text')) {
        parts.push(encodeURIComponent(e.name) + '=' + encodeURIComponent(e.value));
      }
    }
    return parts.join('&');
  }

  document.addEventListener('submit', function (ev) {
    var f = ev.target;
    if (!f || f.tagName !== 'FORM' || !hasClass(f, 'f')) { return; }
    ev.preventDefault();
    if (demo) { demoNote(); return; }
    var msg = f.getAttribute('data-confirm');
    if (msg && !window.confirm(msg)) { return; }
    if (hasClass(f, 'busy') && !hasClass(f, 'many')) { return; }
    addClass(f, 'busy');
    var input = f.querySelector('input[type=text]');
    xhr('POST', '/do', encodeForm(f), function (status) {
      rmClass(f, 'busy');
      if (status !== 200) { addClass(f, 'err'); setTimeout(function () { rmClass(f, 'err'); }, 1500); }
      if (input && status === 200) { input.value = ''; input.blur(); }
      refresh();
    });
  }, true);

  var demoTimer = null;
  function demoNote() {
    var el = document.getElementById('demotoast');
    if (!el) { return; }
    el.textContent = T('demoNote', 'This is a demo: on your tablet this button would control Home Assistant.');
    addClass(el, 'show');
    clearTimeout(demoTimer);
    demoTimer = setTimeout(function () { rmClass(el, 'show'); }, 2500);
  }

  /* ---- links: stay in the page ----
   * In a home-screen web app (iOS "Add to Home Screen"), iOS opens plain links
   * in Safari instead of the app. Follow our own links by setting location. */
  document.addEventListener('click', function (ev) {
    if (ev.defaultPrevented || ev.button || ev.metaKey || ev.ctrlKey || ev.shiftKey) { return; }
    var a = ev.target;
    while (a && a.tagName !== 'A') { a = a.parentNode; }
    if (!a || a.getAttribute('target')) { return; }
    var href = a.getAttribute('href');
    if (!href || href.charAt(0) !== '/' || href.charAt(1) === '/') { return; }
    ev.preventDefault();
    location.href = href;
  }, false);

  /* ---- auto_switch: go to the next tab after data-switch seconds ----
   * ---- return_to_first_tab: go to the first tab after data-return seconds without a touch ----
   * A touch pauses it. The last touch is kept in sessionStorage, because every
   * tab is a new page and opening one by hand should pause it too. */
  var opened = new Date().getTime(), touched = 0, asking = false;
  try { touched = parseInt(window.sessionStorage.getItem('touched'), 10) || 0; } catch (e1) {}

  function onTouch() {
    touched = new Date().getTime();
    try { window.sessionStorage.setItem('touched', touched); } catch (e2) {}
  }

  function nextTab() {
    var tabs = document.querySelectorAll('.tabs a.tab'), i;
    for (i = 0; i < tabs.length; i++) {
      if (hasClass(tabs[i], 'sel')) { return tabs.length > 1 ? tabs[(i + 1) % tabs.length] : null; }
    }
    return tabs[0] || null; /* a subview has only its Back link */
  }

  function autoSwitch(every) {
    var now = new Date().getTime(), a = nextTab();
    var pause = Math.max(every, more ? 120000 : 60000);
    if (!a || asking || document.hidden || now - opened < every || (touched <= now && now - touched < pause)) { return; }
    leaveFor(a.getAttribute('href'));
  }

  function returnHome(after) {
    var now = new Date().getTime(), nav = document.querySelector('.tabs'), home = nav && nav.getAttribute('data-home');
    var here = '/?d=' + body.getAttribute('data-d') + '&v=' + body.getAttribute('data-v');
    if (!home || (home === here && !more) || asking || document.hidden) { return; }
    if (now - opened < after || (touched <= now && now - touched < after)) { return; }
    leaveFor(home);
  }

  function leaveFor(href) {
    var now = new Date().getTime();
    /* Leave only when the next page will load: a browser error page would stay forever. */
    asking = true;
    xhr('GET', '/rev?_=' + now, null, function (status, text) {
      var m = status === 200 ? parse(text) : null;
      asking = false;
      if (!m || !m.ok) { opened = new Date().getTime(); return; }
      if (touched > now) { return; }
      location.href = href;
    });
  }

  tick();
  applyMq();
  layoutMasonry();
  window.addEventListener('resize', function () { applyMq(); layoutMasonry(); }, false);
  setInterval(tick, 1000);
  if (demo) { return; }
  setInterval(refreshImages, 2000);
  slidesTick();
  setInterval(slidesTick, 250);
  var switchMs = (parseInt(body.getAttribute('data-switch'), 10) || 0) * 1000;
  var returnMs = (parseInt(body.getAttribute('data-return'), 10) || 0) * 1000;
  if (switchMs || returnMs) {
    document.addEventListener('touchstart', onTouch, true);
    document.addEventListener('mousedown', onTouch, true);
    document.addEventListener('keydown', onTouch, true);
    window.addEventListener('scroll', function () { if (new Date().getTime() - opened > 1000) { onTouch(); } }, false);
    /* Automatic switching reaches the first tab by itself, so it goes first. */
    setInterval(function () { if (switchMs) { autoSwitch(switchMs); } else { returnHome(returnMs); } }, 1000);
  }
  startEvents();
  setInterval(function () {
    var idle = new Date().getTime() - lastSeen;
    if (!es || idle > 60000) { poll(); }
    if (es && idle > 90000) { es.close(); startEvents(); }
  }, es ? 30000 : 5000);
  /* A full reload every 6 hours keeps old WebViews from leaking memory. While the
   * app doesn't answer it waits: a browser error page would stay forever. */
  function freshPage() {
    xhr('GET', '/rev?_=' + new Date().getTime(), null, function (status) {
      if (status === 200) { location.reload(); } else { setTimeout(freshPage, 60000); }
    });
  }
  setTimeout(freshPage, 6 * 3600 * 1000);
})();
