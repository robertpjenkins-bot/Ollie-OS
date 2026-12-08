/* Ollie Game Kit: what a game needs, for the games Ollie AI's Game Maker makes.
   Ollie AI puts it inside each game that uses it (the game works offline).

   const G = OllieGame({ width: 800, height: 600, page: "#111" });
   G.loop(update(dt), draw(ctx))   60 times a second (dt: seconds); P or Escape pauses
   Input:  G.left() G.right() G.up() G.down() (arrows or WASD), G.fire() (space or
           mouse/touch held), G.key("x") held, G.tapped("x") pressed this frame,
           G.mouse {x, y, down, clicked}
   Draw:   G.emoji("🐱", x, y, size, angle), G.text(s, x, y, size, color, align),
           G.rect(x, y, w, h, color), G.circle(x, y, r, color),
           G.button("Play", x, y, w, h) (centre x, y; true when clicked)
   Juice:  G.burst(x, y, color, n) particles, G.shake(amount, seconds)
   Sound:  G.sound.coin() jump() shoot() hit() boom() powerup() lose() win() beep(freq, secs)
   Maths:  G.rand(a, b) G.randInt(a, b) G.pick(list) G.clamp(v, a, b) G.dist(a, b)
           G.hit(a, b): circles {x, y, r} or boxes {x, y, w, h} touching
   Saving: G.save("best", 120), G.load("best", 0) (kept on this computer)
   G.width, G.height, G.time (seconds played), G.paused */
function OllieGame(opts) {
    opts = opts || {};
    const W = opts.width || 800, H = opts.height || 600;
    document.body.style.cssText = "margin:0;background:" + (opts.page || "#111") + ";overflow:hidden;touch-action:none";
    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    c.style.cssText = "display:block;margin:0 auto";
    document.body.appendChild(c);
    function fit() {
        const s = Math.min(innerWidth / W, innerHeight / H);
        c.style.width = W * s + "px";
        c.style.height = H * s + "px";
        c.style.marginTop = (innerHeight - H * s) / 2 + "px";
    }
    addEventListener("resize", fit);
    fit();
    const ctx = c.getContext("2d");
    const keys = {}, pressed = {};
    const mouse = { x: W / 2, y: H / 2, down: false, clicked: false };
    addEventListener("keydown", e => {
        if (!keys[e.key]) pressed[e.key] = true;
        keys[e.key] = true;
        if ([" ", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) e.preventDefault();
        audio();
    });
    addEventListener("keyup", e => { keys[e.key] = false; });
    function pos(e) {
        const r = c.getBoundingClientRect(), p = e.touches ? e.touches[0] : e;
        if (!p) return;
        mouse.x = (p.clientX - r.left) * W / r.width;
        mouse.y = (p.clientY - r.top) * H / r.height;
    }
    c.addEventListener("pointerdown", e => { pos(e); mouse.down = true; mouse.clicked = true; audio(); });
    addEventListener("pointermove", pos);
    addEventListener("pointerup", () => { mouse.down = false; });

    // Sounds, made as they play (no files).
    let ac = null;
    function audio() {
        if (!ac) { try { ac = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return; } }
        if (ac.state === "suspended") ac.resume();
    }
    function tone(f, d, type, vol, slide) {
        audio();
        if (!ac) return;
        const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime;
        o.type = type || "square";
        o.frequency.setValueAtTime(f, t);
        if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(20, slide), t + d);
        g.gain.setValueAtTime(vol || 0.12, t);
        g.gain.exponentialRampToValueAtTime(0.001, t + d);
        o.connect(g); g.connect(ac.destination);
        o.start(t); o.stop(t + d);
    }
    function noise(d, vol) {
        audio();
        if (!ac) return;
        const b = ac.createBuffer(1, Math.floor(ac.sampleRate * d), ac.sampleRate), a = b.getChannelData(0);
        for (let i = 0; i < a.length; i++) a[i] = (Math.random() * 2 - 1) * (1 - i / a.length);
        const s = ac.createBufferSource(), g = ac.createGain();
        g.gain.value = vol || 0.25;
        s.buffer = b; s.connect(g); g.connect(ac.destination); s.start();
    }
    const notes = (list, gap, type) => list.forEach((f, i) => setTimeout(() => tone(f, 0.12, type || "triangle"), i * gap));
    const sound = {
        beep: (f, d, type) => tone(f || 440, d || 0.1, type),
        coin: () => notes([988, 1319], 80, "square"),
        jump: () => tone(300, 0.2, "square", 0.12, 700),
        shoot: () => tone(900, 0.12, "sawtooth", 0.08, 200),
        hit: () => noise(0.15, 0.25),
        boom: () => noise(0.5, 0.4),
        powerup: () => notes([523, 659, 784, 1047], 70),
        lose: () => tone(400, 0.6, "sawtooth", 0.12, 80),
        win: () => notes([523, 659, 784, 1047, 1319], 100),
    };

    const parts = [];
    let shakeT = 0, shakeA = 0;
    function roundRect(x, y, w, h, r) {
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.arcTo(x + w, y, x + w, y + h, r);
        ctx.arcTo(x + w, y + h, x, y + h, r);
        ctx.arcTo(x, y + h, x, y, r);
        ctx.arcTo(x, y, x + w, y, r);
        ctx.closePath();
        ctx.fill();
    }
    const G = {
        canvas: c, ctx, width: W, height: H, keys, mouse, sound, time: 0, paused: false,
        key: k => !!keys[k],
        tapped: k => !!pressed[k],
        left: () => !!(keys.ArrowLeft || keys.a || keys.A),
        right: () => !!(keys.ArrowRight || keys.d || keys.D),
        up: () => !!(keys.ArrowUp || keys.w || keys.W),
        down: () => !!(keys.ArrowDown || keys.s || keys.S),
        fire: () => !!(keys[" "] || mouse.down),
        rand: (a, b) => a + Math.random() * (b - a),
        randInt: (a, b) => Math.floor(a + Math.random() * (b - a + 1)),
        pick: list => list[Math.floor(Math.random() * list.length)],
        clamp: (v, a, b) => Math.max(a, Math.min(b, v)),
        dist: (a, b) => Math.hypot(a.x - b.x, a.y - b.y),
        hit: (a, b) => (a.r != null && b.r != null)
            ? Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r
            : a.x < b.x + (b.w || 0) && a.x + (a.w || 0) > b.x && a.y < b.y + (b.h || 0) && a.y + (a.h || 0) > b.y,
        text: (s, x, y, size, color, align) => {
            ctx.font = "bold " + (size || 24) + "px system-ui, sans-serif";
            ctx.fillStyle = color || "#fff";
            ctx.textAlign = align || "center";
            ctx.textBaseline = "middle";
            ctx.fillText(String(s), x, y);
        },
        emoji: (e, x, y, size, angle) => {
            ctx.save();
            ctx.translate(x, y);
            if (angle) ctx.rotate(angle);
            ctx.font = (size || 40) + "px serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(e, 0, 0);
            ctx.restore();
        },
        rect: (x, y, w, h, color) => { ctx.fillStyle = color || "#fff"; ctx.fillRect(x, y, w, h); },
        circle: (x, y, r, color) => { ctx.fillStyle = color || "#fff"; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill(); },
        button: (label, x, y, w, h, color) => {
            w = w || 220; h = h || 64;
            const over = mouse.x > x - w / 2 && mouse.x < x + w / 2 && mouse.y > y - h / 2 && mouse.y < y + h / 2;
            ctx.fillStyle = over ? "#ffffff" : (color || "#14b8a6");
            roundRect(x - w / 2, y - h / 2, w, h, 14);
            G.text(label, x, y, Math.min(32, h * 0.45), over ? "#111" : "#fff");
            return over && mouse.clicked;
        },
        burst: (x, y, color, n) => {
            for (let i = 0; i < (n || 16); i++) {
                const a = Math.random() * Math.PI * 2, s = 50 + Math.random() * 250;
                parts.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: 0.6 + Math.random() * 0.5, color: color || "#ffd34d" });
            }
        },
        shake: (amount, secs) => { shakeA = amount || 8; shakeT = secs || 0.3; },
        save: (k, v) => { try { localStorage.setItem("ollie-game:" + location.pathname + ":" + k, JSON.stringify(v)); } catch (e) { } },
        load: (k, d) => {
            try { const v = localStorage.getItem("ollie-game:" + location.pathname + ":" + k); return v == null ? d : JSON.parse(v); }
            catch (e) { return d; }
        },
        loop: (update, draw) => {
            let last = performance.now();
            function frame(now) {
                const dt = Math.min(0.05, (now - last) / 1000);
                last = now;
                if (G.tapped("p") || G.tapped("P") || G.tapped("Escape")) G.paused = !G.paused;
                if (!G.paused) {
                    G.time += dt;
                    try { update(dt); } catch (e) { console.error(e); }
                    for (const p of parts) { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 300 * dt; p.life -= dt; }
                    for (let i = parts.length - 1; i >= 0; i--) if (parts[i].life <= 0) parts.splice(i, 1);
                    if (shakeT > 0) shakeT -= dt;
                }
                ctx.save();
                if (shakeT > 0) ctx.translate((Math.random() - 0.5) * shakeA * 2, (Math.random() - 0.5) * shakeA * 2);
                try { draw(ctx); } catch (e) { console.error(e); }
                for (const p of parts) { ctx.globalAlpha = Math.max(0, Math.min(1, p.life * 2)); G.circle(p.x, p.y, 3, p.color); }
                ctx.globalAlpha = 1;
                ctx.restore();
                if (G.paused) {
                    ctx.fillStyle = "rgba(0,0,0,0.55)";
                    ctx.fillRect(0, 0, W, H);
                    G.text("Paused", W / 2, H / 2 - 20, 56);
                    G.text("Press P to play", W / 2, H / 2 + 30, 24, "#ccc");
                }
                for (const k in pressed) delete pressed[k];
                mouse.clicked = false;
                requestAnimationFrame(frame);
            }
            requestAnimationFrame(frame);
        },
    };
    return G;
}
