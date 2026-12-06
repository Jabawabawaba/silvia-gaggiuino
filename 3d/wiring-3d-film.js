/* ---------- Show the change, in 3D (the Silvia) ----------
   The Silvia's wiring page only, loaded the first time Show the change plays with the drawing in 3D. Instead of
   mirroring the 2D animation, it films the install on the model, in the runbook's order: the machine as it comes
   (closed, plugged in); the cord out, the tank and drip tray, the cup tray and the top cover off; every stock wire
   labeled and pulled out (the inlet leads that can stay are set aside); the brew thermostat off the boiler top and the
   steam thermostat left or taken off; then Phase 3's parts going in (the thermocouple screwed into the clamp hole, the
   pressure sensor, SSR, PCB, the Shelly's enclosure, the screen); every new run in, one at a time, with its connectors
   pushed on, the low-voltage ends going into the PCB at the plug-in step; and the covers, tank, tray and cord back on.
   The camera moves in on what each step works on. Captions are the runbook's own words (runbook-how.js, runbook-phases.js)
   and its part guides' (part-guides-data.js).

   Built on the Gaggia site's film engine (the same actions, frame and camera): one ChangePlayer track draws any moment
   from scratch, so it plays and scrubs either way; reduced motion gets fades and cuts. While it plays it owns the
   model (wiring-3d.js's _film); dispose() hands it back. The model is the site's simplified one: how a connector comes
   off, a thermostat off the boiler or the cover off is drawn plainly, not measured. */
window.W3DFilm = (function () {
  'use strict';
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function ease(p) { return p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; }
  var SL = 10;   // how far a connector slides to come off its spade, mm
  /* parts whose wires end in something other than a spade: splices, cables that come made up, screw terminals */
  var NOCONN = /^(nsp|ssp|tc|psens|screen|tof|shelly|encl|pled)$/;
  var PNAME = { pled: 'power LED', ssr: 'SSR', screen: 'screen', encl: 'enclosure', shelly: 'Shelly', psens: 'pressure sensor', tof: 'ToFnLED' };

  function make(cx) {
    var FS = { wires: {}, parts: {}, glows: [], anim: false, jset: [] };
    var H = cx.view._film(FS);
    if (!H || !H.lib || !H.lib.film) { cx.view._film(null); return null; }
    var T = H.T, P = H.P, WR = H.WR, lib = H.lib, TM = lib.terms, FL = lib.film, RM = H.RM, b = cx.b;
    var f = cx.f, rel = cx.rel || {}, tparts = cx.S.tparts, fparts = cx.S.fparts, esc = cx.esc, SH = !!cx.SH;
    function v3(a) { return new T.Vector3(a[0], a[1], a[2]); }

    /* ----- words: the runbook's how lines, its steps and its part guides' steps, for Your Silvia ----- */
    var RBK = {}; try { RBK = JSON.parse(localStorage.getItem('silvia-install-runbook-v1') || '{}') || {}; } catch (e) {}
    var SCR = /^(p4|s3|hl)$/.test(RBK.screen) ? RBK.screen : 'p4';
    function ok(w) {
      if (!w) return true;
      var m = true, rest = String(w).split(';').filter(function (c) {
        var x = /^(!?)scr:(.*)$/.exec(c); if (!x) return true;
        var hit = x[2].split(',').indexOf(SCR) >= 0; m = m && (x[1] ? !hit : hit); return false;
      });
      return m && (!rest.length || cx.REFS.ok(rest.join(';')));
    }
    function fill(s) { return cx.REFS.fillT ? cx.REFS.fillT(s) : s; }
    function md(s) { return esc(fill(s)).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1'); }
    function item(x) {
      if (x == null) return null;
      if (typeof x === 'string') return x;
      var t = Array.isArray(x) ? x[0] : x.t, w = Array.isArray(x) ? x[1] : x.w;
      if (!ok(w)) return null;
      return typeof t === 'string' ? t : (cx.GM && cx.GM.txt ? cx.GM.txt(t) : '');
    }
    function lines(id) { var h = cx.HOW && cx.HOW[id]; return h && h.how ? h.how.map(item).filter(function (s) { return !!s; }) : []; }
    function dtext(d) { return typeof d === 'string' ? d : Array.isArray(d) ? d.map(item).filter(function (s) { return !!s; }).join(' ') : ''; }
    function sent1(s) { s = String(s || ''); var m = /^([\s\S]{20,240}?[.!?])(\s|$)/.exec(s); return m ? m[1] : s.slice(0, 240); }
    var STEP = {};
    (cx.REFS.RB || []).forEach(function (ph, pi) { (ph.steps || []).forEach(function (s) { STEP[s.id] = { s: s, phase: pi }; }); });
    function has(id) { var x = STEP[id]; return !!x && ok(x.s.w); }
    function title(id) { var x = STEP[id]; if (!x) return ''; var t = x.s.t; return fill(Array.isArray(t) ? t.map(function (y) { return typeof y === 'string' ? y : y[0]; }).join(' ') : t); }
    function sname(id) { var x = STEP[id]; return x ? 'Phase ' + x.phase + ': ' + title(id) : ''; }
    function summ(id) { var x = STEP[id]; if (!x || !x.s.d) return ''; return dtext(x.s.d); }
    function guide(id) {
      var out = [];
      ((cx.FIG || {})[id] || []).forEach(function (fg) {
        if (fg[0] !== 'g' || !ok(fg[4])) return;
        var G = cx.REFS.PGD && cx.REFS.PGD[fg[1]]; if (!G) return;
        var all = Array.isArray(G.steps) ? G.steps : (G.steps[fg[2] || (G.def ? G.def() : 'all')] || G.steps.all || []), want = fg[3];
        all.forEach(function (s, i) {
          if (!ok(s.when)) return;
          if (want !== 'all' && !(want || []).some(function (w) { return typeof w === 'string' ? w === s.t : (w[0] === s.t && ok(w[1])); })) return;
          out.push({ g: fg[1], t: s.t, d: dtext(s.d), n: i + 1, h: fg[5] || null });
        });
      });
      return out;
    }
    function gs(id, t0) { return guide(id).filter(function (s) { return s.t === t0; })[0] || null; }
    function gtitles(id) { return guide(id).map(function (x) { return '<b>' + esc(x.t) + '.</b>'; }).join(' '); }
    function gmain(g, alt) { return g ? '<b>' + esc(g.t) + '.</b> ' + md(sent1(g.d)) : md(alt || ''); }
    function rt(html) { var n = String(html || '').replace(/<[^>]+>/g, '').replace(/&[#\w]+;/g, 'x').length; return Math.min(6, 1.2 + n / 42); }
    function line(id, re, alt) { return lines(id).filter(function (q) { return re.test(q); })[0] || alt || ''; }

    /* ----- the frame: every part's and wire's look, reset and rebuilt for each moment ----- */
    var PIDS = Object.keys(P), WKEYS = Object.keys(WR);
    var S = { p: {}, w: {}, sk: {} }, I = { p: {}, w: {} }, flowOn = false, open = false;
    PIDS.forEach(function (id) {
      var d = P[id].d, op = 0;
      if (fparts[id] || /^x:/.test(id)) op = 1;
      else if (d.ctx) op = d.cop || .22;
      I.p[id] = op;
      S.p[id] = { op: 0, off: [0, 0, 0], ang: 0, out: 0, hl: 0, lab: 0 };
    });
    WKEYS.forEach(function (k) { I.w[k] = /^F:/.test(k) ? 1 : 0; S.w[k] = { op: 0, r1: 1, kA: 0, kB: 0, ly: 0, hl: 0, lab: 0, grey: 0 }; });
    function endPart(tn) { var t = TM[tn]; return t ? t.part : null; }
    var DZ = 0, K0 = {};
    function k0(k, end) { return K0[k] ? K0[k][end] : 0; }

    /* ----- actions: each sets part of the frame from its own progress p (0 to 1); they're replayed in start order ----- */
    var acts = [];
    function act(t0, d, fn) { acts.push({ t0: t0, d: Math.max(d, .001), fn: fn, n: acts.length }); return t0 + d; }
    function E(p) { return RM ? (p >= 1 ? 1 : 0) : ease(p); }
    function F(p) { return RM ? p : ease(p); }
    function pOp(id, t0, d, a, z) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { S.p[id].op = a + (z - a) * F(p); }); }
    function pOff(id, t0, d, a, z) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { var e = E(p), o = S.p[id].off; for (var i = 0; i < 3; i++) o[i] = a[i] + (z[i] - a[i]) * e; }); }
    function pScrew(id, t0, d, a0, a1, o0, o1) { if (!P[id]) return t0 + d; return act(t0, d, function (p) { var e = E(p), s = S.p[id]; s.ang = a0 + (a1 - a0) * e; s.out = o0 + (o1 - o0) * e; }); }
    function pHl(id, t0, d) { if (P[id]) act(t0, d, function (p) { if (p < 1) { S.p[id].hl = 1; S.p[id].lab = 1; } }); }
    function pLab(id, t0, d) { if (P[id]) act(t0, d, function (p) { if (p < 1) S.p[id].lab = 1; }); }
    function wOp(k, t0, d, a, z) { if (!WR[k]) return t0 + d; return act(t0, d, function (p) { S.w[k].op = a + (z - a) * F(p); }); }
    function wBend(k, end, t0, d, a, z) { if (!WR[k]) return t0 + d; return act(t0, d, function (p) { S.w[k][end ? 'kB' : 'kA'] = a + (z - a) * E(p); }); }
    function wGrow(k, t0, d) {
      if (!WR[k]) return t0 + d;
      return act(t0, d, function (p) {
        var s = S.w[k]; if (RM) { s.op = p; return; }
        var e = ease(p); s.op = 1; s.r1 = p >= 1 ? 1 : Math.max(.003, e);
        if (p > 0 && p < 1) FS.glows.push({ key: k, f: e, col: COL[k] || null, s: 1.3 });
      });
    }
    function wLift(k, t0, d) {
      if (!WR[k]) return t0 + d;
      return act(t0, d, function (p) { var s = S.w[k]; if (RM) { s.op = 1 - p; return; } s.ly = 150 * ease(p); s.op = 1 - ease(clamp((p - .3) / .7, 0, 1)); });
    }
    function wHl(k, t0, d) { if (WR[k]) act(t0, d, function (p) { if (p < 1) { S.w[k].hl = 1; S.w[k].lab = 1; } }); }
    function wGrey(k, t0, d, op) { if (WR[k]) act(t0, d, function (p) { var s = S.w[k], g = F(p); s.grey = g; s.op = 1 + (op - 1) * g; }); }
    function sTurn(tn, t0, d, o0, o1, a0, a1) { act(t0, d, function (p) { var e = E(p), s = S.sk[tn] || (S.sk[tn] = { out: 0, ang: 0 }); s.out = o0 + (o1 - o0) * e; s.ang = a0 + (a1 - a0) * e; }); }
    var FLAB = [];
    function fLab(text, pos, t0, d) { var o = H.label('end', text, pos.clone(), 0); o.fon = 0; FLAB.push(o); act(t0, d, function (p) { if (p < 1) o.fon = 1; }); }

    /* ----- shots: where the camera looks from each moment on; it eases from one to the next ----- */
    var shots = [];
    function shotAt(t0, c, r, dir, orb, d) {
      dir = dir.clone().normalize();
      var L = shots[shots.length - 1];
      if (L && L.t0 >= t0 - 1e-6) { shots.pop(); L = shots[shots.length - 1]; }
      if (L && !orb && !L.orb && L.c.distanceTo(c) < 7 && Math.abs(L.r - r) < r * .12 && L.dir.angleTo(dir) < .16) return;
      shots.push({ t0: t0, c: c.clone(), r: r, dir: dir, orb: orb || 0, d: d || 1 });
    }
    function area(t0, name, orb, d) { var a = (FL.shots && FL.shots[name]) || (lib.areas && lib.areas[name]); if (a) shotAt(t0, v3(a.c), a.r, v3(a.dir), orb, d); }
    function dirFor(parts, keys) {
      var s = new T.Vector3();
      (keys || []).forEach(function (k) { var o = WR[k]; if (o) [o.w.a, o.w.b].forEach(function (tn) { var t = TM[tn]; if (t && t.e) s.add(v3(t.e)); }); });
      (parts || []).forEach(function (id) {
        var ax = FL.ax && FL.ax[id];
        if (ax) s.add(v3(ax.e).multiplyScalar(2));
        else Object.keys(TM).forEach(function (tn) { var t = TM[tn]; if (t.part === id && t.e) s.add(v3(t.e).multiplyScalar(.4)); });
      });
      if (s.lengthSq() > 1e-6) s.normalize();
      s.add(new T.Vector3(-.15, .95, .45));
      if (s.y < .4) s.y = .4;
      return s.normalize();
    }
    function look(t0, o) {
      var bx = new T.Box3(), any = false;
      (o.parts || []).forEach(function (id) { var q = P[id]; if (q) { bx.union(q.box); any = true; } });
      (o.keys || []).forEach(function (k) { var q = WR[k]; if (q) { for (var i = 0; i < q.sm.length; i += 2) bx.expandByPoint(q.sm[i]); bx.expandByPoint(q.sm[q.sm.length - 1]); any = true; } });
      (o.pts || []).forEach(function (q) { bx.expandByPoint(q); any = true; });
      if (!any) return;
      var sp = new T.Sphere(); bx.getBoundingSphere(sp);
      shotAt(t0, sp.center, Math.max(o.min || 50, sp.radius * (o.k || 1.3)), o.dir ? v3(o.dir) : dirFor(o.parts, o.keys), o.orb, o.d);
    }

    /* ----- the timeline, beat by beat: a caption, a shot, what moves ----- */
    var t = 0;
    function say(t0, k, main) { b.say(t0, '<span class="ma-k">' + esc(k) + '</span>' + main); }
    function beat(o) {
      var t0 = t;
      if (o.shot) o.shot(t0);
      say(t0, o.k, o.m);
      var e = o.fn ? o.fn(t0) : t0, end = Math.max(e, t0 + (o.d != null ? o.d : rt(o.m)));
      b.step(t0, end, o.label || o.k);
      t = end + (o.gap == null ? .2 : o.gap);
      return t0;
    }
    var present = {}, waiting = {}, inst = {}, COL = {}, CSS = {}, skipConn = {};
    PIDS.forEach(function (id) { if (I.p[id] >= 1 && !/^x:/.test(id)) present[id] = true; });
    var DEF = new T.Color(0x8a8f96);
    Object.keys((cx.cols && cx.cols.wires) || {}).forEach(function (k) { var c = cx.cols.wires[k]; if (c && c.col) { COL[k] = c.col; CSS[k] = c.css || ''; } });
    function ckind(tn) {
      var tt = TM[tn]; if (!tt) return null; var pt = tt.part;
      if (pt === 'pcb') return /^J4/.test(tn) ? null : /^J1[0-3]:/.test(tn) ? 'spade' : 'plug';
      if (pt === 'ssr') return 'fork';
      if (NOCONN.test(pt)) return null;
      return 'spade';
    }
    function bring(pid, at) { if (!P[pid] || present[pid]) return; present[pid] = true; pOp(pid, at, .45, 0, 1); }
    /* a stock wire: its connectors come off, then it's pulled up and out */
    function pull(id, s) {
      var k = 'F:' + id, o = WR[k]; if (!o) return s;
      wHl(k, s, .75);
      if (ckind(o.w.a)) wBend(k, 0, s + .2, .4, 0, 1);
      if (ckind(o.w.b)) wBend(k, 1, s + .2, .4, 0, 1);
      wLift(k, s + .6, .95);
      return s + 1.55;
    }
    /* a thermostat under its strap clamp: the clamp's screws come out, and it lifts off the boiler top */
    function liftOff(id, s, keep) {
      if (!P[id] || !present[id]) return s;
      present[id] = false;
      pHl(id, s, 2.0);
      pOff(id, s + .5, .9, [0, 0, 0], [0, 40, 0]);
      pOp(id, s + .9, .6, 1, keep || 0);
      return s + 1.6;
    }
    function screwIn(id, s) {
      var ax = FL.ax && FL.ax[id]; if (!P[id] || !ax) return s;
      present[id] = true;
      pScrew(id, s, .001, 6 * Math.PI, 6 * Math.PI, 16, 16); pOp(id, s, .45, 0, 1); s += .5;
      pHl(id, s, 2.0);
      pScrew(id, s, 1.5, 6 * Math.PI, 0, 16, 0);
      return s + 1.6;
    }
    /* a mounted part: it comes up to its place and settles there */
    var FROM = { ssr: [-40, 0, 0], pcb: [40, 0, 0], screen: [0, 60, 0], psens: [0, -30, 0], tof: [0, 30, 0], encl: [0, 0, -40], shelly: [0, 0, -40], pled: [0, 0, 30] };
    function mount(id, s) {
      if (!P[id] || present[id] || !tparts[id]) return s;
      present[id] = true;
      var fr = FROM[id] || [0, 30, 0];
      pOff(id, s, .001, fr, fr); pOp(id, s, .4, 0, 1); pHl(id, s, 2.0);
      pOff(id, s + .35, 1.0, fr, [0, 0, 0]);
      return s + 1.45;
    }
    function plugOn(k, end, at) {
      var o = WR[k]; if (!o) return at;
      wHl(k, at - .1, .8);
      wBend(k, end, at, .35, 1, 0);
      return at + .45;
    }
    function flush(pid, s, gapT) {
      var w = waiting[pid] || [], n = 0; waiting[pid] = [];
      w.forEach(function (x) { plugOn(x.k, x.end, s + n++ * (gapT || .3)); });
      return s + n * (gapT || .3) + .3;
    }

    /* a new run goes in: its first connector on, the wire laid along its route, its second connector on. A plugged
       cable's PCB end waits, loose, for the plug-in step (p4e); an end whose part isn't in yet waits for it */
    var plan = cx.ip.plan || [], totalIn = 0, nIn = 0;
    plan.forEach(function (pl) { totalIn += pl.runs.length; });
    var plugStep = has('p4e') ? 'p4e' : null, pcbIn = false;
    function install(id, stepId) {
      var k = 'T:' + id, o = WR[k];
      if (!o || inst[id] || !cx.S.tw[id]) return;
      inst[id] = true; nIn++;
      var ends = [o.w.a, o.w.b].map(endPart), loose = [false, false], notes = [], br = [];
      ends.forEach(function (pid, i) {
        if (!pid) return;
        /* the cables that plug into the PCB (thermocouple J4, sensor J6, screen J1, SSR control J9, ToF J2) go in at
           the plug-in step; the mains spades and the switch wires go on as they're fitted */
        var waitPcb = pid === 'pcb' && plugStep && !pcbIn && /^J(1|2|4|6|9)(:|$)/.test(i ? o.w.b : o.w.a);
        if (waitPcb || (tparts[pid] && !present[pid] && P[pid] && /^(ssr|screen|encl|shelly|psens|tof|pled)$/.test(pid))) {
          loose[i] = true; (waiting[pid] || (waiting[pid] = [])).push({ k: k, end: i });
          var nt = pid === 'pcb' ? 'its PCB end goes in at the plug-in step' : 'its ' + (PNAME[pid] || pid) + ' end goes on once that part is in';
          if (notes.indexOf(nt) < 0) notes.push(nt);
        } else if (P[pid] && (tparts[pid] || fparts[pid])) br.push(pid);
      });
      var m = '<b>' + esc(id) + '</b> · ' + esc(cx.runText(id) || '') + (notes.length ? '. ' + esc(notes.join('; ').replace(/^./, function (c) { return c.toUpperCase(); })) : '');
      beat({
        k: 'In ' + nIn + ' of ' + totalIn + ' · ' + (stepId ? sname(stepId) : 'Also on the drawing'), m: m, label: id, d: notes.length ? rt(m) : 0, gap: .12,
        shot: function (t0) { look(t0, { keys: [k], parts: br, min: 46, k: 1.22 }); },
        fn: function (t0) {
          var s = t0 + .2, D = clamp(.6 + o.len / 280, .75, 1.45);
          br.forEach(function (p, i) { bring(p, s - .1 + i * .08); });
          wHl(k, s, D + 1.0);
          [0, 1].forEach(function (i) { wBend(k, i, s, .001, 1, 1); });
          var tA = o.w.a;
          if (!loose[0] && ckind(tA)) { if (ckind(tA) === 'fork') { sTurn(tA, s - .05, .3, 0, 2.5, 0, 3 * Math.PI); sTurn(tA, s + .6, .45, 2.5, 0, 3 * Math.PI, 0); } wBend(k, 0, s + .2, .35, 1, 0); }
          else if (!loose[0]) wBend(k, 0, s + .02, .001, 1, 0);
          wGrow(k, s, D);
          var tB = o.w.b, e = s + D;
          if (!loose[1] && ckind(tB)) { if (ckind(tB) === 'fork') { sTurn(tB, e - .3, .3, 0, 2.5, 0, 3 * Math.PI); sTurn(tB, e + .35, .45, 2.5, 0, 3 * Math.PI, 0); } wBend(k, 1, e, .35, 1, 0); e += .45; }
          else if (!loose[1]) wBend(k, 1, e, .001, 1, 0);
          return e + .3;
        }
      });
    }
    var whole = function (t0) { area(t0, 'whole'); }, said = {};
    var SUMM = { p4c: 1, p4d: 1 };   // steps whose own summary says more than the guide step they show
    var STOP = { the: 1, and: 1, with: 1, into: 1, onto: 1, from: 1, your: 1, its: 1, for: 1, then: 1 };
    function words(s) { return String(s || '').toLowerCase().split(/[^a-z0-9]+/).filter(function (w) { return w.length > 2 && !STOP[w]; }); }
    /* a step's caption: its part guide's steps when they're about the same thing as the step's title, else the step's
       own summary on the runbook */
    function caption(id, shotFn, fnx, d) {
      var g = guide(id), sm = summ(id), L = lines(id), tw = words(title(id));
      var same = !SUMM[id] && g.length && g.some(function (x) { return words(x.t).some(function (w) { return tw.indexOf(w) >= 0; }); });
      var m = same ? gmain(g[0]) + (g.length > 1 ? ' ' + g.slice(1).map(function (x) { return '<b>' + esc(x.t) + '.</b>'; }).join(' ') : '') : sm ? md(sm) : L.length ? md(L[0]) : md(title(id));
      said[id] = 1;
      beat({ k: sname(id), m: m, label: title(id), shot: shotFn || whole, fn: fnx, d: d });
    }

    /* ================= Phase 2: open it up, take the stock wiring out ================= */
    var P2 = sname('p2a') || 'Phase 2';
    beat({ k: 'Out of the box', m: esc('The Silvia as it comes, closed and plugged in. Its stock circuit, as this site draws it from community diagrams, has ' + cx.rem.length + ' wires.'), label: 'Out of the box', d: 2.8, shot: function (t0) { area(t0, 'low'); } });
    beat({
      k: P2, m: md(line('p2a', /pull the plug/, 'Switch off and unplug.')) + (cx.HOW && cx.HOW.p2a && cx.HOW.p2a.warn ? ' ' + md(cx.HOW.p2a.warn) : ''), label: 'Unplug', shot: function (t0) { area(t0, 'cord'); },
      fn: function (t0) {
        var a = t0 + .5, c = a + 1.05;
        pLab('x:cord', t0, 3.2);
        pOff('x:plug', a, .7, [0, 0, 0], [0, 0, 14]);
        pOff('x:cord', c, .75, [0, 0, 0], [0, 0, -26]); pOff('x:plug', c, .75, [0, 0, 14], [0, 0, -12]);
        pOp('x:cord', c + .7, .5, 1, 0); pOp('x:plug', c + .7, .5, 1, 0);
        return c + 1.3;
      }
    });
    beat({
      k: P2, m: md(line('p2a', /tank/, 'Take out the water tank and the drip tray.')), label: 'Tank and tray out', shot: function (t0) { area(t0, 'low'); },
      fn: function (t0) { pLab('x:tank', t0, 1.4); pLab('x:tray', t0, 1.7); pOff('x:tank', t0 + .45, .8, [0, 0, 0], [0, 60, 0]); pOp('x:tank', t0 + .7, .6, 1, 0); pOff('x:tray', t0 + .75, .8, [0, 0, 0], [0, 0, 60]); pOp('x:tray', t0 + 1, .6, 1, 0); return t0 + 1.7; }
    });
    beat({
      k: P2, m: md(line('p2a', /cup tray/, 'Lift off the cup tray on top.')), label: 'Cup tray off', shot: function (t0) { area(t0, 'top'); },
      fn: function (t0) { pLab('x:cupt', t0, 1.8); pOff('x:cupt', t0 + .4, .9, [0, 0, 0], [0, 80, 0]); pOp('x:cupt', t0 + .8, .6, 1, 0); return t0 + 1.5; }
    });
    beat({
      k: P2, m: md(line('p2a', /top cover/, 'Undo the screws that hold the top cover and lift it off.')), label: 'Top cover off', shot: function (t0) { area(t0, 'top'); },
      fn: function (t0) {
        var a = t0 + .5;
        act(a, .001, function (p) { if (p >= 1) open = true; });
        pLab('x:cover', t0, 2.2);
        pOff('x:cover', a, 1.0, [0, 0, 0], [0, 120, 0]); pOp('x:cover', a + .4, .7, 1, 0);
        return a + 1.3;
      }
    });
    beat({ k: 'Inside', m: esc(cx.rem.length + ' stock wires, as this site draws them'), label: 'Inside', d: 2.2, shot: whole });
    if (has('p3a0')) caption('p3a0', function (t0) { area(t0, 'boiler'); }, function (t0) { pHl('boiler', t0, 2.4); return t0 + 1; });
    /* every stock wire comes out: the brew thermostat's at its step, the steam thermostat's when you decide on it, the
       rest as you label and pull them; the inlet leads that can stay as AC1, AC2 and G1 are set aside */
    var byStep = {};
    cx.rem.forEach(function (x) { var sid = x.step ? x.step.id : 'p2b'; (byStep[sid] || (byStep[sid] = [])).push(x.id); });
    function keepAs(id) { return (rel[id] || {}).nb || ''; }
    function pullBeats(sid, ids, lead) {
      var keep = ids.filter(keepAs), go = ids.filter(function (id) { return !keepAs(id); }).concat(keep), A = lib.areas || {}, ORD = ['sw', 'boiler', 'lower', 'pump'], grp = {}, n = 0, first = true;
      go.forEach(function (id) {
        var o = WR['F:' + id]; if (!o) return; var c = new T.Vector3(); o.sm.forEach(function (q) { c.add(q); }); c.divideScalar(o.sm.length);
        var best = 'lower', bd = 1e9; ORD.forEach(function (a) { if (A[a]) { var d = c.distanceTo(v3(A[a].c)); if (d < bd) { bd = d; best = a; } } });
        (grp[best] || (grp[best] = [])).push(id);
      });
      var total = go.length;
      ORD.forEach(function (a) {
        var g = grp[a] || [];
        for (var i = 0; i < g.length; i += 6) (function (ch) {
          var n0 = n + 1; n += ch.length;
          beat({
            k: 'Out ' + n0 + (ch.length > 1 ? ' to ' + n : '') + ' of ' + total + ' · ' + sname(sid), m: first && lead ? lead : '<b>' + esc(ch.join(', ')) + '</b> ' + esc(ch.length > 1 ? 'come out' : 'comes out'), label: 'Stock wires ' + n0, d: first && lead ? rt(lead) : 0,
            shot: function (t0) { look(t0, { keys: ch.map(function (id) { return 'F:' + id; }), k: 1.15, min: 60 }); },
            fn: function (t0) { var e = t0; ch.forEach(function (id, j) { e = pull(id, t0 + .3 + j * .38); }); return e + .1; }
          });
          first = false;
        })(g.slice(i, i + 6));
      });
      if (keep.length) beat({
        k: sname(sid), m: '<b>' + esc(keep.join(', ')) + '</b> ' + esc('are the inlet leads: set them aside. If they\'re sound they can go back in as ' + keep.map(keepAs).join(', ') + (SH ? ', with new two-wire spades at the inlet for the Shelly' : '') + '.'), label: 'Leads set aside', d: 3.2, shot: whole
      });
    }
    if (has('p2b')) pullBeats('p2b', byStep.p2b || [], md(line('p2b', /one wire at a time/, title('p2b'))));
    ['p2b1', 'p2s1', 'p2b2'].forEach(function (id) { if (has(id)) caption(id, function (t0) { area(t0, 'sw'); }); });
    if (has('p2c')) {
      if ((byStep.p2c || []).length) pullBeats('p2c', byStep.p2c, '<b>' + esc('Unplug the brew thermostat.') + '</b> ' + esc('The labeled wires come off its spades.'));
      beat({ k: sname('p2c'), m: md(line('p2c', /clamp screws/, title('p2c'))), label: 'Brew thermostat off', shot: function (t0) { look(t0, { parts: ['bt'], min: 58 }); }, fn: function (t0) { return liftOff('bt', t0 + .3); } });
    }
    if (has('p2d')) {
      if ((byStep.p2d || []).length) pullBeats('p2d', byStep.p2d, null);
      beat({ k: sname('p2d'), m: md(lines('p2d').slice(0, 2).join(' ') || title('p2d')) + ' ' + esc('The film leaves it in place, faint.'), label: 'Steam thermostat', shot: function (t0) { look(t0, { parts: ['st'], min: 58 }); },
        fn: function (t0) { pHl('st', t0, 2.2); pOp('st', t0 + 1, .6, 1, .22); present.st = false; return t0 + 1.8; } });
    }
    var bench = ['p2e', 'p2f', 'p2g', 'p2s', 'p2h', 'p2i'].filter(has);
    if (bench.length) beat({ k: 'Phase 2 · On the bench', m: esc('Then the new harness is made on the bench: ') + bench.map(function (id) { return '<b>' + esc(title(id)) + '.</b>'; }).join(' '), label: 'The harness', shot: whole });

    /* ================= Phases 3 to 5, in the runbook's order ================= */
    var seq = (cx.ip.all || []).filter(function (s) { return s.phase >= 3 && s.phase <= 5; });
    var runsAt = {};
    plan.forEach(function (pl) { if (pl.s) runsAt[pl.s.id] = (runsAt[pl.s.id] || []).concat(pl.runs); });
    var stopAt = seq.map(function (s) { return s.id; }).filter(function (id) { return /^p5(b|s)$/.test(id); })[0];
    var MOUNTS = { p3b: ['psens', 'Pressure sensor in'], p3c: ['ssr', 'SSR in', [.85, .5, .3]], p3d: ['pcb', 'PCB in', [-.85, .5, .3]], p3s: ['encl', 'Shelly enclosure in', [.25, .45, -1]], p3e: ['screen', 'Screen in', [-.3, .55, 1]], p4s3: ['pled', 'Power LED in', [-.3, .55, 1]] };
    var done = {};
    seq.forEach(function (st) {
      if (/^p3[a-z]$/.test(st.id) && (st.id === 'p3a' || MOUNTS[st.id])) said[st.id] = 1;
      var id = st.id;
      if (done.stop || done[id]) return;
      done[id] = 1;
      if (id === 'p3a') {
        var ga = gs('p3a', 'Paste on the thread'), gb = gs('p3a', 'Screw it in, finger tight only');
        beat({ k: sname('p3a'), m: gmain(ga, 'Thermal paste on the thermocouple\'s thread.'), label: 'Paste', shot: function (t0) { look(t0, { parts: ['tc', 'bt'], min: 52 }); }, fn: function (t0) { pScrew('tc', t0, .001, 6 * Math.PI, 6 * Math.PI, 16, 16); pOp('tc', t0, .45, 0, 1); pHl('tc', t0, 2.5); return t0 + 1; } });
        beat({ k: sname('p3a'), m: gmain(gb, 'Screw it in, finger tight only.'), label: 'Thermocouple in', shot: function (t0) { look(t0, { parts: ['tc'], min: 52 }); }, fn: function (t0) { return screwIn('tc', t0 + .2); } });
      } else if (MOUNTS[id]) {
        var mp = MOUNTS[id], g = guide(id);
        if (tparts[mp[0]] || (id === 'p3s' && tparts.shelly)) beat({ k: sname(id), m: g.length ? gtitles(id) : md(summ(id) || title(id)), label: mp[1], shot: function (t0) { look(t0, { parts: [mp[0]].concat(id === 'p3s' ? ['shelly'] : []), min: id === 'p3e' ? 110 : 70, dir: mp[2] }); },
          fn: function (t0) { var e = mount(mp[0], t0 + .2); if (id === 'p3s') e = mount('shelly', e); return flush(mp[0], e); } });
        else caption(id, whole);
      } else if (id === 'p4e') {
        pcbIn = true; said.p4e = 1;
        beat({ k: sname('p4e'), m: md(summ('p4e') || title('p4e')), label: 'Plug into the PCB', d: 0, shot: function (t0) { look(t0, { parts: ['pcb'], min: 72 }); }, fn: function (t0) { return flush('pcb', t0 + .3, .28); } });
      } else if (id === 'p5a0') {
        beat({ k: sname('p5a0'), m: md(line('p5a0', /cover/, summ('p5a0') || title('p5a0'))), label: 'Covers on', shot: function (t0) { area(t0, 'top'); },
          fn: function (t0) {
            var a = t0 + .5;
            pOff('x:cover', a, .001, [0, 120, 0], [0, 120, 0]); pOp('x:cover', a, .45, 0, 1); pOff('x:cover', a + .1, 1.0, [0, 120, 0], [0, 0, 0]);
            act(a + 1.1, .001, function (p) { if (p >= 1) open = false; });
            pOff('x:cupt', a + 1.2, .001, [0, 80, 0], [0, 80, 0]); pOp('x:cupt', a + 1.2, .4, 0, 1); pOff('x:cupt', a + 1.3, .8, [0, 80, 0], [0, 0, 0]);
            return a + 2.2;
          } });
        var ph5 = (cx.REFS.RB || [])[5] || {};
        beat({ k: sname('p5a0'), m: md(lines('p5a0').filter(function (q) { return /Covers on|cord/i.test(q) && !/^Top cover/.test(q); }).slice(0, 2).join(' ') || 'Cord still out: run Covers on, the last section of the power-on checks.') + (ph5.stop ? ' <b>' + md(ph5.stop) + '</b>' : ''), label: 'Covers on checks', shot: function (t0) { area(t0, 'low'); }, d: 6 });
      } else if (id === 'p5a') {
        beat({ k: sname('p5a'), m: md(summ('p5a') || title('p5a')), label: 'Tank and tray', shot: function (t0) { area(t0, 'low'); },
          fn: function (t0) { pOff('x:tank', t0 + .3, .001, [0, 60, 0], [0, 60, 0]); pOp('x:tank', t0 + .3, .5, 0, 1); pOff('x:tank', t0 + .4, .8, [0, 60, 0], [0, 0, 0]); pOff('x:tray', t0 + .6, .001, [0, 0, 60], [0, 0, 60]); pOp('x:tray', t0 + .6, .5, 0, 1); pOff('x:tray', t0 + .7, .8, [0, 0, 60], [0, 0, 0]); return t0 + 1.6; } });
      } else if (id === stopAt) {
        beat({ k: sname(id), m: md(summ(id) || title(id)), label: 'Plug in', shot: function (t0) { area(t0, 'cord'); },
          fn: function (t0) {
            var a = t0 + .3;
            pOff('x:cord', a, .001, [0, 0, -26], [0, 0, -26]); pOff('x:plug', a, .001, [0, 0, -12], [0, 0, -12]); pOp('x:cord', a, .45, 0, 1); pOp('x:plug', a, .45, 0, 1);
            pOff('x:cord', a + .5, .75, [0, 0, -26], [0, 0, 0]); pOff('x:plug', a + .5, .75, [0, 0, -12], [0, 0, 14]);
            pOff('x:plug', a + 1.45, .7, [0, 0, 14], [0, 0, 0]); pLab('x:cord', t0, 2.6);
            return a + 2.2;
          } });
        done.stop = 1;
        return;
      }
      var rr = (runsAt[id] || []).filter(function (r) { return !inst[r]; });
      if (rr.length) {
        var g4 = guide(id).filter(function (x) { return !/^check/i.test(x.t); });
        if (!said[id]) caption(id, whole);
        rr.forEach(function (r) { install(r, id); });
      } else if (!MOUNTS[id] && !/^(p3a|p4e|p5a0|p5a)$/.test(id) && st.phase < 5) caption(id, whole);
    });
    plan.forEach(function (pl) { pl.runs.forEach(function (r) { if (!inst[r]) install(r, pl.s ? pl.s.id : null); }); });
    ['pcb', 'ssr', 'screen', 'encl', 'shelly', 'psens', 'tof', 'pled'].forEach(function (pid) { if ((waiting[pid] || []).length) { mount(pid, t); t = flush(pid, t + .3) + .2; } });

    /* ================= the end: what's under the cover now ================= */
    var nRun = Object.keys(inst).filter(function (id) { return cx.S.tw[id]; }).length;
    beat({
      k: 'Your harness', m: esc(nRun + ' runs' + (SH ? ', with the Shelly' : '') + '. The cover is drawn see-through, to show them'), label: 'Your harness', d: 3.2, shot: whole,
      fn: function (t0) {
        act(t0 + .2, .001, function (p) { if (p >= 1) open = true; });
        ['x:cover', 'x:cupt'].forEach(function (id) { pOp(id, t0 + .2, .8, 1, id === 'x:cover' ? .1 : 0); });
        return t0 + 1.2;
      }
    });
    var END = t;
    acts.sort(function (x, y) { return x.t0 - y.t0 || x.n - y.n; });
    b.track(0, END, function (p) { render(p * END); });

    /* ----- drawing a moment ----- */
    var PB = {}, SKM = {}, CN = {}, CGEO = {}, QA = new T.Quaternion(), VA = new T.Vector3(), VB = new T.Vector3(), CT = new T.Color(), WHITE = new T.Color(0xffffff);
    PIDS.forEach(function (id) { var o = P[id]; PB[id] = { lp: o.lab ? o.lab.pos.clone() : null }; });
    if (P.ssr) P.ssr.meshes.forEach(function (m) { var k = m.userData.k; if (k) (SKM[k] || (SKM[k] = [])).push({ m: m, p: m.position.clone(), q: m.quaternion.clone() }); });
    function geo(o, kA, kB) {
      if (!o._g0) o._g0 = o.mesh.geometry;
      var q = Math.round(kA * 40) / 40, r = Math.round(kB * 40) / 40;
      if (!q && !r) return o._g0;
      var id = q + ',' + r, keep = (q === 0 || q === 1) && (r === 0 || r === 1), c = o._gc || (o._gc = {});
      if (keep && c[id]) return c[id];
      if (!keep && o._gt && o._gtid === id) return o._gt;
      var pts = o.w.p.map(v3), n = pts.length, ta = TM[o.w.a], tb = TM[o.w.b];
      if (ta && q) { var ea = v3(ta.e).multiplyScalar(SL * q); pts[0].add(ea); pts[1].add(ea); if (n > 4) pts[2].addScaledVector(ea, .4); }
      if (tb && r) { var eb = v3(tb.e).multiplyScalar(SL * r); pts[n - 1].add(eb); pts[n - 2].add(eb); if (n > 4) pts[n - 3].addScaledVector(eb, .4); }
      var g = new T.TubeGeometry(new T.CatmullRomCurve3(pts, false, 'centripetal'), o.segs, o.rad, o.RS, false);
      if (keep) c[id] = g; else { if (o._gt) o._gt.dispose(); o._gt = g; o._gtid = id; }
      return g;
    }
    function cgeo(kind, e) {
      var ax = Math.abs(e[0]) > .5 ? 'x' : Math.abs(e[1]) > .5 ? 'y' : 'z', id = kind + ax;
      if (CGEO[id]) return CGEO[id];
      var d = kind === 'plug' ? [6.5, 6.5, 8] : kind === 'fork' ? [7.4, 7.4, .9] : [7.8, 3.6, 11];
      var s = ax === 'x' ? [d[2], d[1], d[0]] : ax === 'y' ? [d[0], d[2], d[1]] : [d[0], d[1], d[2]];
      return (CGEO[id] = new T.BoxGeometry(s[0], s[1], s[2]));
    }
    var COFF = { spade: -3.4, plug: 3.6, fork: -2.6 };
    function conn(o, k, s) {
      var c = CN[k];
      if (c === undefined) c = CN[k] = [o.w.a, o.w.b].map(function (tn, ei) {
        var kind = ckind(tn); if (!kind || /^S:/.test(k) || skipConn[k + '|' + ei]) return null;
        var tt = TM[tn], m = new T.Mesh(cgeo(kind, tt.e), new T.MeshStandardMaterial({ color: kind === 'fork' ? 0xb7bcc2 : kind === 'plug' ? 0x2c2e33 : 0xffffff, roughness: kind === 'fork' ? .35 : .55, metalness: kind === 'fork' ? .5 : 0, transparent: true }));
        m.userData.tt = tt; m.userData.kind = kind; m.visible = false; m.renderOrder = 1; H.G.fx.add(m); return m;
      });
      for (var i = 0; i < 2; i++) {
        var m = c[i]; if (!m) continue;
        var vis = s.op > .03 && (i === 0 || s.r1 >= .97);
        m.visible = vis; if (!vis) continue;
        var tt = m.userData.tt, kk = i ? s.kB : s.kA;
        m.position.set(tt.p[0], tt.p[1] + s.ly, tt.p[2]).addScaledVector(VA.set(tt.e[0], tt.e[1], tt.e[2]), COFF[m.userData.kind] + SL * kk);
        if (m.userData.kind === 'spade') m.material.color.copy(COL[k] || DEF).lerp(WHITE, .3);
        m.material.opacity = Math.min(1, s.op); m.material.depthWrite = s.op > .98;
      }
    }
    function pushParts() {
      PIDS.forEach(function (id) {
        var o = P[id], s = S.p[id], ax = FL.ax && FL.ax[id];
        o.op = o.opT = s.op; o.kf = 1; o.live = s.hl > 0 && s.op > .3; o.sel = o.live; o.markT = null;
        if (o.badge) o.badge.on = false;
        var moved = s.off[0] || s.off[1] || s.off[2] || s.ang || s.out;
        if (!moved) { if (o._mv) { o.g.position.set(0, 0, 0); o.g.quaternion.identity(); o._mv = false; } }
        else {
          VA.set(s.off[0], s.off[1], s.off[2]);
          if (ax) {
            var e = VB.set(ax.e[0], ax.e[1], ax.e[2]);
            QA.setFromAxisAngle(e, s.ang); VA.addScaledVector(e, s.out);
            VA.add(v3(ax.p)).sub(v3(ax.p).applyQuaternion(QA));
          } else QA.identity();
          o.g.quaternion.copy(QA); o.g.position.copy(VA); o._mv = true;
        }
        if (o.lab) { o.lab.on = !!s.lab && s.op > .25; if (PB[id].lp) o.lab.pos.copy(PB[id].lp).applyQuaternion(o.g.quaternion).add(o.g.position); }
        if (o.edge) { o.box.getCenter(VA); VA.applyQuaternion(o.g.quaternion).add(o.g.position); o.edge.position.copy(VA); o.fill.position.copy(VA); }
      });
      Object.keys(SKM).forEach(function (tn) {
        var s = S.sk[tn] || { out: 0, ang: 0 }, tt = TM[tn], e = tt ? VB.set(tt.e[0], tt.e[1], tt.e[2]) : VB.set(0, 0, 1);
        QA.setFromAxisAngle(e, s.ang);
        SKM[tn].forEach(function (x) { x.m.position.copy(x.p).addScaledVector(e, s.out); x.m.quaternion.copy(QA).multiply(x.q); });
      });
    }
    function pushWires() {
      var dark = H.theme.dark;
      WKEYS.forEach(function (k) {
        var o = WR[k], s = S.w[k], vis = s.op > .012;
        o.op = o.opT = s.op; o.st = null;
        var col = COL[k] || DEF;
        if (s.grey > 0) col = CT.copy(col).lerp(H.theme.muted, s.grey);
        o.mat.color.copy(col); o.mat.emissive.copy(col); o.mat.emissiveIntensity = s.hl ? .75 : dark ? .34 : .2;
        var g = geo(o, vis ? s.kA : 0, vis ? s.kB : 0);
        if (o.mesh.geometry !== g) o.mesh.geometry = g;
        if (s.r1 < .999) H.setRange(o.mesh, o, 0, s.r1); else g.setDrawRange(0, Infinity);
        o.mesh.position.set(0, s.ly, 0);
        if (s.hl && vis && !s.ly && s.r1 >= .999 && s.kA < .01 && s.kB < .01) H.halo(o, H.theme.accent, dark ? .55 : .32);
        else if (o.halo) o.halo.visible = false;
        if (o.bold) o.bold.visible = false;
        var lab = !!s.lab && vis && s.ly < 1 && s.r1 >= .999;
        if (o.tag) { o.tag.on = lab; o.tag.pri = 1; o.tag.el.classList.toggle('sel', lab); o.tag.el.style.borderColor = lab ? (CSS[k] || '') : ''; }
        if (o.e0) { o.e0.on = lab && /^T:/.test(k); o.e1.on = o.e0.on; }
        conn(o, k, s);
      });
    }

    /* ----- the camera: the shot for this moment, eased in from the one before; a drag keeps it until the next ----- */
    var user = -1, cur = -1;
    function onStart() { user = cur; }
    H.ctl.addEventListener('start', onStart);
    function poseOf(s, tt) {
      var dir = s.dir;
      if (s.orb && !RM) dir = s.dir.clone().applyAxisAngle(new T.Vector3(0, 1, 0), s.orb * ease(clamp((tt - s.t0) / s.d, 0, 1)));
      return { c: s.c, dir: dir, dist: H.pose(s.c, s.r, dir).distanceTo(s.c) };
    }
    function camera(tt) {
      if (!shots.length) return;
      var i = 0; while (i + 1 < shots.length && shots[i + 1].t0 <= tt + 1e-6) i++;
      if (i !== cur) { cur = i; if (user !== i) user = -1; }
      if (user === i) return;
      var s = shots[i], q = poseOf(s, tt), k = RM || i === 0 ? 1 : clamp((tt - s.t0) / .9, 0, 1);
      var c = q.c.clone(), dir = q.dir.clone(), dist = q.dist;
      if (k < 1) { var q0 = poseOf(shots[i - 1], s.t0), e = ease(k); c.copy(q0.c).lerp(q.c, e); dir.copy(q0.dir).lerp(q.dir, e).normalize(); dist = Math.exp(Math.log(q0.dist) + (Math.log(q.dist) - Math.log(q0.dist)) * e); }
      H.setCam(c.clone().add(dir.multiplyScalar(dist)), c);
    }
    function render(tt) {
      PIDS.forEach(function (id) { var s = S.p[id]; s.op = I.p[id]; s.off[0] = s.off[1] = s.off[2] = 0; s.ang = 0; s.out = 0; s.hl = 0; s.lab = 0; });
      WKEYS.forEach(function (k) { var s = S.w[k]; s.op = I.w[k]; s.r1 = 1; s.kA = k0(k, 0); s.kB = k0(k, 1); s.ly = 0; s.hl = 0; s.lab = 0; s.grey = 0; });
      for (var sk in S.sk) { S.sk[sk].out = 0; S.sk[sk].ang = 0; }
      FLAB.forEach(function (o) { o.fon = 0; });
      FS.glows.length = 0; flowOn = false; open = false;
      for (var i = 0; i < acts.length; i++) { var a = acts[i]; if (a.t0 > tt + 1e-6) break; a.fn(clamp((tt - a.t0) / a.d, 0, 1)); }
      H.L.forEach(function (o) { if (o.kind === 'pin' || o.kind === 'j') o.on = false; });
      H.walls(!open);
      pushParts(); pushWires();
      FLAB.forEach(function (o) { o.on = !!o.fon; });
      var fw = {};
      if (flowOn && !RM) WKEYS.forEach(function (k) { if (/^T:/.test(k) && inst[k.slice(2)]) fw[k] = { flow: 3 }; });
      FS.wires = fw; FS.anim = flowOn && !RM;
      camera(tt); H.draw();
    }
    function dispose() {
      H.ctl.removeEventListener('start', onStart);
      PIDS.forEach(function (id) {
        var o = P[id]; o.g.position.set(0, 0, 0); o.g.quaternion.identity(); o._mv = false; o.live = false; o.sel = false;
        if (o.lab && PB[id].lp) o.lab.pos.copy(PB[id].lp);
        if (o.edge) { o.box.getCenter(VA); o.edge.position.copy(VA); o.fill.position.copy(VA); }
      });
      Object.keys(SKM).forEach(function (k) { SKM[k].forEach(function (x) { x.m.position.copy(x.p); x.m.quaternion.copy(x.q); }); });
      WKEYS.forEach(function (k) {
        var o = WR[k];
        if (o._g0) o.mesh.geometry = o._g0;
        Object.keys(o._gc || {}).forEach(function (id) { o._gc[id].dispose(); });
        if (o._gt) o._gt.dispose();
        o._gc = o._gt = o._g0 = null; o._gtid = null;
        o.mesh.position.set(0, 0, 0); o.mesh.geometry.setDrawRange(0, Infinity); o.range = null;
        if (o.halo) o.halo.visible = false;
      });
      Object.keys(CN).forEach(function (k) { (CN[k] || []).forEach(function (m) { if (m) { H.G.fx.remove(m); m.material.dispose(); } }); });
      Object.keys(CGEO).forEach(function (k) { CGEO[k].dispose(); });
      FLAB.forEach(function (o) { H.unlabel(o); });
      FS.glows.length = 0; FS.wires = {}; FS.anim = false;
      H.walls(false);
      cx.view._film(null);
    }
    var out = { end: END, render: render, dispose: dispose, _dbg: { acts: acts, shots: shots, S: S, b: b, CN: CN } };
    api.last = out;
    return out;
  }
  var api = { make: make, last: null };
  return api;
})();
