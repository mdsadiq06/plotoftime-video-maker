"""Motion, contour-line background and the one optional graphic per video."""

# smooth, overlapping transitions and gentle entrances
CSS = """
.scene { transition:opacity .08s ease, visibility .08s !important; }
.scene.active { transition:opacity .12s ease, visibility .12s !important; animation:drift 14s linear both; }
@keyframes drift { to { transform:scale(1.06) } }
section.scene:first-of-type { transition:none !important; }
/* no whole-scene fade from black; the parts inside animate instead */
.scene.active .scene-inner { animation:none !important; }
section.scene.active:nth-of-type(1) .scene-inner { animation:punch .7s cubic-bezier(.2,.8,.2,1) both !important; }
section.scene.active:nth-of-type(1) .serif { animation:rise .6s .5s cubic-bezier(.2,.8,.2,1) both; }
section.scene.active .w { animation:rise .55s cubic-bezier(.2,.8,.2,1) both; animation-delay:var(--d); }
section.scene.active:nth-of-type(2) .description { animation:rise .6s .45s cubic-bezier(.2,.8,.2,1) both; }
section.scene.active:nth-of-type(3) .rule-number { animation:pop .7s cubic-bezier(.2,.8,.2,1) both; }
section.scene.active:nth-of-type(4) .principle-card { animation:rise .6s .3s cubic-bezier(.2,.8,.2,1) both; }
section.scene.active:nth-of-type(6) #friction-card { animation:pop .6s cubic-bezier(.2,.8,.2,1) both; }
.w { display:inline-block; }
@keyframes punch { from { transform:scale(1.14) } to { transform:scale(1) } }
@keyframes rise { from { opacity:.3; transform:translateY(34px) } }
@keyframes pop { from { opacity:0; transform:scale(.82) } }
#contours { position:absolute; left:0; top:0; width:1080px; height:1920px; }
.graphic { margin-top:50px; }
.swatches { display:flex; justify-content:center; gap:60px; }
.swatch div { width:180px; height:180px; border-radius:50%; margin:0 auto 18px; border:4px solid rgba(255,255,255,.35); }
.swatch { font-size:38px; font-weight:600; }
.scene.active .swatch { animation:pop .6s cubic-bezier(.2,.8,.2,1) both; animation-delay:var(--d); }
.graphic .line { fill:none; stroke:#e8bd65; stroke-width:7; stroke-linecap:round; stroke-dasharray:1; }
.scene.active .graphic .line { animation:draw 1.6s .6s ease-in-out both; }
.scene.active .graphic .mark { animation:appear .4s ease both; animation-delay:var(--d); }
@keyframes draw { from { stroke-dashoffset:1 } to { stroke-dashoffset:0 } }
@keyframes appear { from { opacity:0 } }
.graphic-note { color:#96989d; font-size:24px; margin-top:6px; }
#sourceline { position:absolute; left:100px; right:100px; bottom:400px; text-align:center;
  color:#96989d; font-size:30px; opacity:0; z-index:20; }
.take { margin-top:34px; padding:34px 40px; border-left:8px solid #65c9bd; border-radius:20px;
  background:#1b1d20; font-size:44px; line-height:1.35; text-align:left; }
.take b { display:block; color:#65c9bd; font-size:28px; letter-spacing:5px; margin-bottom:12px; }
.scene.active .take { animation:rise .6s cubic-bezier(.2,.8,.2,1) both; animation-delay:var(--d); }
"""

# headings arrive word by word (not the hook, which must be readable at once)
WORDS_JS = """() => {
  const S = document.querySelectorAll('.scene');
  S.forEach((scene, i) => {
    if (i === 0) return;
    let n = 0;
    scene.querySelectorAll('.headline, .closing-title, .rule-label, #friction-title').forEach(el => {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), texts = [];
      while (walker.nextNode()) texts.push(walker.currentNode);
      texts.forEach(node => {
        const parts = node.textContent.split(/(\\s+)/).map(word => {
          if (!word.trim()) return document.createTextNode(word);
          const span = document.createElement('span');
          span.className = 'w';
          span.textContent = word;
          span.style.setProperty('--d', (0.06 * n++) + 's');
          return span;
        });
        node.replaceWith(...parts);
      });
    });
  });
}"""

# swatches, steps or route under the card in scene 4
GRAPHIC_JS = """(v) => {
  if (!v || !Array.isArray(v.labels)) return;
  const esc = t => String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const labels = v.labels.map(x => String(x).trim().slice(0, 16)).filter(Boolean).slice(0, 3);
  if (labels.length < 2) return;
  const box = document.createElement('div');
  box.className = 'graphic';
  if (v.type === 'swatches') {
    const colours = {red:'#e5484d', blue:'#3e7bfa', green:'#3fb56b', yellow:'#f5d33f', orange:'#f5883f',
      purple:'#8e5cd9', pink:'#ee6fb0', black:'#000000', white:'#f5f2eb', brown:'#8d5f3c', grey:'#96989d',
      gray:'#96989d', gold:'#e8bd65', teal:'#65c9bd'};
    if (!labels.every(l => colours[l.toLowerCase()])) return;
    box.innerHTML = '<div class="swatches">' + labels.map((l, i) =>
      '<div class="swatch" style="--d:' + (0.5 + 0.35 * i) + 's"><div style="background:' +
      colours[l.toLowerCase()] + '"></div>' + esc(l) + '</div>').join('') + '</div>';
  } else if (v.type === 'steps' || v.type === 'route') {
    const xs = labels.length === 3 ? [150, 440, 730] : [220, 660];
    const ys = v.type === 'steps' ? (labels.length === 3 ? [210, 140, 55] : [200, 60])
                                  : (labels.length === 3 ? [150, 70, 150] : [120, 120]);
    let path = 'M' + xs[0] + ' ' + ys[0];
    for (let i = 1; i < xs.length; i++) {
      const mid = (xs[i - 1] + xs[i]) / 2;
      path += ' C' + mid + ' ' + ys[i - 1] + ' ' + mid + ' ' + ys[i] + ' ' + xs[i] + ' ' + ys[i];
    }
    const marks = labels.map((l, i) => '<g class="mark" style="--d:' + (0.6 + 1.6 * i / (labels.length - 1)) + 's">' +
      '<circle cx="' + xs[i] + '" cy="' + ys[i] + '" r="17" fill="#65c9bd"/>' +
      '<text x="' + xs[i] + '" y="' + (ys[i] + 68) + '" text-anchor="middle" fill="#f5f2eb" ' +
      'font-size="32" font-weight="600">' + esc(l) + '</text></g>').join('');
    box.innerHTML = '<svg width="880" height="300" viewBox="0 0 880 300">' +
      '<path class="line" pathLength="1" d="' + path + '"/>' + marks + '</svg>' +
      '<div class="graphic-note">' + (v.type === 'route' ? 'simplified, not to scale' : 'illustration, not data') + '</div>';
  } else return;
  document.querySelectorAll('.scene')[3].querySelector('.scene-inner').appendChild(box);
}"""

# slow contour lines, redrawn for the exact time of each frame
BACKGROUND_JS = """(mode) => {
  if (mode === 'off') return;
  const canvas = document.createElement('canvas');
  canvas.id = 'contours';
  canvas.width = 1080; canvas.height = 1920;
  document.getElementById('video').prepend(canvas);
  const g = canvas.getContext('2d'), step = 24, cols = 46, rows = 81;
  const field = new Float32Array(cols * rows);
  window.__bg = ms => {
    const t = (mode === 'still' ? 0 : ms) * 0.00016;
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const x = i * step, y = j * step;
      field[j * cols + i] = Math.sin(x * 0.0051 + Math.sin(y * 0.0021 + t) * 1.6)
        + Math.sin(y * 0.0038 - t * 0.8 + Math.sin(x * 0.0029 - t * 0.6))
        + Math.sin((x + y) * 0.0023 + 1.7 + t * 0.5);
    }
    g.clearRect(0, 0, 1080, 1920);
    g.lineWidth = 2.5;
    for (let n = 0, level = -2.4; level <= 2.4; level += 0.4, n++) {
      g.strokeStyle = n % 4 === 0 ? 'rgba(232,189,101,.26)' : n % 4 === 2 ? 'rgba(101,201,189,.20)'
                                                            : 'rgba(150,152,157,.13)';
      g.beginPath();
      for (let j = 0; j < rows - 1; j++) for (let i = 0; i < cols - 1; i++) {
        const k = j * cols + i, a = field[k], b = field[k + 1], c = field[k + cols + 1], d = field[k + cols];
        const x = i * step, y = j * step, p = [];
        if ((a < level) !== (b < level)) p.push([x + step * (level - a) / (b - a), y]);
        if ((b < level) !== (c < level)) p.push([x + step, y + step * (level - b) / (c - b)]);
        if ((d < level) !== (c < level)) p.push([x + step * (level - d) / (c - d), y + step]);
        if ((a < level) !== (d < level)) p.push([x, y + step * (level - a) / (d - a)]);
        for (let q = 0; q + 1 < p.length; q += 2) { g.moveTo(...p[q]); g.lineTo(...p[q + 1]); }
      }
      g.stroke();
    }
  };
  window.__bg(0);
}"""

# small "Sources: ..." line above the captions
SOURCE_JS = """([names, from]) => {
  const line = document.createElement('div');
  line.id = 'sourceline';
  line.dataset.from = from;
  line.textContent = 'Sources: ' + names;
  document.getElementById('video').appendChild(line);
}"""

# the creator's own view, shown when the voice reaches it
OPINION_JS = """([text, delay]) => {
  const card = document.createElement('div');
  card.className = 'take';
  card.style.setProperty('--d', delay + 's');
  const label = document.createElement('b');
  label.textContent = 'MY TAKE';
  card.append(label, text);
  document.querySelectorAll('.scene')[5].querySelector('.scene-inner').appendChild(card);
}"""
