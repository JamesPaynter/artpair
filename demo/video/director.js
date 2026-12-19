/* The video's script: for any time t (seconds), the app's whole state, so every frame can be
   rendered on its own and the capture is the same on every run. Loaded into
   demo/app/index.html?capture=1 by capture.cjs. Shot timings and fixed captions live here;
   captions with numbers or findings come from data.js (built by demo/app/build_data.py).
   Shot 5 is included only when data.js holds a claim from outside the test set. */
(() => {
  "use strict";
  const D = window.ARTPAIR, C = D.captions, App = window.App;
  const OWN = Boolean(D.own);
  const SHOTS = [["1-start", 10], ["2-running", 25], ["3-result", 30], ["4-split", 30],
    ...(OWN ? [["5-own", 25]] : []), ["6-numbers", 12]];
  let acc = 0;
  const shots = SHOTS.map(([id, len]) => { const s = { id, start: acc, end: acc + len }; acc += len; return s; });
  const at = (id) => shots.find((s) => s.id === id);
  const S3 = at("3-result"), S4 = at("4-split"), S5 = at("5-own"), S6 = at("6-numbers");

  const clamp = (x) => Math.max(0, Math.min(1, x));
  const ease = (x) => { x = clamp(x); return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; };
  const span = (t, a, b) => ease((t - a) / (b - a));

  const CAPTIONS = [
    [0.4, 10, "Every patent in the pile, in one request."],
    [10, 21, "An examiner rejects a claim as obvious by combining two earlier patents."],
    [21, 27, "The second one is the hard one to find."],
    [27, 35, C.replay],
    [S3.start, S3.start + 10, "What it found, what it missed, and which quotes were checked against the patent text."],
    [S3.start + 10, S3.start + 21.9, C.checked],
    [S3.start + 21.9, S3.end, C.result],
    [S4.start, S4.start + 9.5, "Split the pile and the two patents are almost never in the same piece."],
    [S4.start + 9.5, S4.start + 16.9, C.split],
    [S4.start + 16.9, S4.end, C.retrieval],
    ...(S5 ? [[S5.start, S5.start + 8, "Someone using it."], [S5.start + 8, S5.end, C.own]] : []),
    [S6.start, S6.end, "The numbers, and the limits."],
  ];

  /* Anchor positions are fixed per layout; measure each once on the screen that shows it. */
  const A = {};
  function measure() {
    const take = (names) => { for (const n of names) A[n] = App.anchor(n); };
    App.tab("search"); App.load("main"); App.screen("start"); take(["claim", "go", "search", "split", "results"]);
    App.screen("result"); App.scroll(0); App.examiner(false); take(["exam"]); A.pairEnd = App.pairEnd();
    App.tab("split"); App.stage(1); take(["retrieval"]);
    if (OWN) { App.tab("search"); App.load("own"); App.screen("result"); A.ownEnd = App.pairEnd(); App.load("main"); }
    A.rest = { x: 760, y: 380 };
  }

  /* Pointer track: [time, place] keyframes. Between two keyframes up to 3 s apart it glides or
     holds; across a longer gap, and outside the track, it is hidden. */
  function track() {
    const k = [[0.3, "rest"], [1.0, "rest"], [1.9, "claim"], [4.0, "claim"], [5.3, "claim"], [6.4, "go"], [7.4, "go"],
      [S3.start + 19.8, "rest"], [S3.start + 21.5, "exam"], [S3.start + 22.6, "exam"],
      [S4.start, "exam"], [S4.start + 0.9, "split"], [S4.start + 2.0, "split"],
      [S4.start + 15.4, "split"], [S4.start + 16.6, "retrieval"], [S4.start + 19, "retrieval"]];
    if (S5) k.push([S5.start + 0.2, "retrieval"], [S5.start + 1.0, "search"], [S5.start + 1.4, "search"],
      [S5.start + 2.0, "claim"], [S5.start + 2.6, "claim"], [S5.start + 3.9, "go"], [S5.start + 4.6, "go"]);
    k.push([S6.start + 0.1, "rest"], [S6.start + 0.9, "results"], [S6.start + 2.0, "results"]);
    return k;
  }
  let TRACK = null;
  const CLICKS = () => [2.0, 6.5, S3.start + 21.7, S4.start + 0.95, S4.start + 16.8,
    ...(S5 ? [S5.start + 1.1, S5.start + 2.1, S5.start + 4.0] : []), S6.start + 0.95];

  function pointerAt(t) {
    const k = TRACK;
    for (let i = 0; i + 1 < k.length; i++) {
      const [ta, pa] = k[i], [tb, pb] = k[i + 1];
      if (t >= ta && t <= tb) {
        if (tb - ta > 3) return null;
        const x = span(t, ta, tb), a = A[pa], b = A[pb];
        const click = CLICKS().map((c) => (t - c) / 0.45).find((v) => v >= 0 && v < 1);
        return { x: a.x + (b.x - a.x) * x, y: a.y + (b.y - a.y) * x, click: click === undefined ? 0 : click };
      }
    }
    return null;
  }

  function state(t) {
    const st = { tab: "search", which: "main", screen: "start", filled: t >= 2.15, pressed: t >= 6.5 && t < 6.85,
                 run: 0, scroll: 0, examiner: false, stage: 0, caption: null };
    const m = D.main, t0 = 6.9, t1 = 33.0;
    if (t >= t0) { st.screen = "running"; st.run = m.seconds * clamp((t - t0) / (t1 - t0)); }
    if (t >= S3.start) {
      st.screen = "result"; st.run = m.seconds;
      const s = S3.start;
      st.scroll = A.pairEnd * (t < s + 18 ? span(t, s + 3, s + 16) : 1 - span(t, s + 18, s + 20));
      st.examiner = t >= s + 21.8;
    }
    if (t >= S4.start + 1.0) { st.tab = "split"; st.stage = t >= S4.start + 16.9 ? 2 : t >= S4.start + 2.5 ? 1 : 0; }
    if (S5 && t >= S5.start + 1.15) {
      const s = S5.start, o = D.own;
      Object.assign(st, { tab: "search", which: "own", screen: "start", filled: t >= s + 2.2,
        pressed: t >= s + 4.0 && t < s + 4.35, run: 0, scroll: 0, examiner: false, stage: 2 });
      if (t >= s + 4.4) { st.screen = "running"; st.run = o.seconds * clamp((t - s - 4.4) / 7.6); }
      if (t >= s + 12.5) { st.screen = "result"; st.run = o.seconds; st.scroll = A.ownEnd * span(t, s + 14, s + 23); }
    }
    if (t >= S6.start + 1.0) st.tab = "results";
    const cap = CAPTIONS.find(([a, b]) => t >= a && t < b);
    st.caption = cap ? cap[2] : null;
    st.pointer = pointerAt(t);
    return st;
  }

  function frame(t) {
    const st = state(t);
    App.tab(st.tab); App.load(st.which); App.screen(st.screen); App.fill(st.filled); App.press(st.pressed);
    App.run(st.run); App.scroll(st.scroll); App.examiner(st.examiner); App.stage(st.stage); App.caption(st.caption);
    const p = st.pointer;
    App.pointer(p ? p.x : null, p ? p.y : null, p ? p.click : 0);
    return JSON.stringify([st.tab, st.which, st.screen, st.filled, st.pressed, Math.floor(st.run * 4),
      Math.round(st.scroll), st.examiner, st.stage, st.caption, p && [Math.round(p.x), Math.round(p.y), p.click.toFixed(2)]]);
  }

  measure();
  TRACK = track();
  window.DIRECTOR = {
    shots, total: acc, frame,
    poster: S3.end - 3,
    cut15: [[0, at("1-start").end], [S3.end - 5, S3.end]],
    captions: CAPTIONS.map(([a, b, text]) => ({ start: a, end: b, text })),
  };
})();
