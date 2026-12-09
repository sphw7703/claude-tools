/* Scene engine. FILM.mount(stage) builds the scene graph once and returns render(t):
   every frame is a pure function of t (seconds). No Date.now(), no Math.random() (use rng(seed)).
   One layer per shot of the reference; replace each placeholder with the shot's real design,
   keeping its start, end and motion profile from analysis.md. */
(function () {
  const CUTS = {{CUTS}};
  const SHOTS = {{SHOTS}};   // [{start, end, easing}] in seconds, from analysis.json
  const E = {
    lin: p => p, outQ: p => 1 - (1 - p) * (1 - p), inQ: p => p * p,
    outQuint: p => 1 - Math.pow(1 - p, 5), inQuint: p => p ** 5,
    inOutC: p => p < .5 ? 4 * p ** 3 : 1 - Math.pow(-2 * p + 2, 3) / 2,
  };
  const EASING = { "ease-out": E.outQuint, "ease-in": E.inQuint, "ease-in-out": E.inOutC, linear: E.lin, hold: E.lin };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const P = (t, a, b, e) => (e || E.lin)(clamp((t - a) / (b - a), 0, 1));
  function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function T(el, o) {
    let s = `translate(-50%,-50%) translate3d(${(o.x || 0).toFixed(2)}px,${(o.y || 0).toFixed(2)}px,${(o.z || 0).toFixed(2)}px)`;
    if (o.r) s += ` rotateZ(${o.r.toFixed(3)}deg)`;
    if ((o.s ?? 1) !== 1) s += ` scale(${o.s.toFixed(4)})`;
    el.style.transform = s;
    if (o.o !== undefined) el.style.opacity = clamp(o.o, 0, 1).toFixed(3);
  }

  function mount(stage) {
    const vis = (el, on) => { el.style.visibility = on ? "visible" : "hidden"; };
    function layer(persp) { const d = document.createElement("div"); d.className = "layer" + (persp ? " persp" : ""); d.innerHTML = '<div class="c"></div>'; stage.appendChild(d); return d; }
    function el(parent, html, cls = "o") { const w = document.createElement("div"); w.className = cls; w.innerHTML = html; parent.appendChild(w); return w; }

    const scenes = SHOTS.map((shot, i) => {
      const L = layer(true), c = L.querySelector(".c");
      const label = el(c, `Shot ${i + 1}`, "o word");
      label.style.fontSize = "120px";
      const ease = EASING[shot.easing] || E.lin;
      return {
        L, s: shot.start, e: shot.end,
        r(t) {   // placeholder: the label enters with the shot's measured easing
          const p = P(t, shot.start, shot.start + Math.min(0.5, shot.end - shot.start), ease);
          T(label, { y: 80 * (1 - p), o: p, s: 0.9 + 0.1 * p });
        },
      };
    });

    function render(t) {
      for (const s of scenes) { const on = t >= s.s && t < s.e; vis(s.L, on); if (on) s.r(t); }
    }
    render(0);
    return render;
  }
  window.FILM = { mount, CUTS, rng };
})();
