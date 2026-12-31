"""PlotOfTime video maker: your HTML design + Edge TTS voice + music -> video.mp4

Run from the project folder:  python scr/make_video.py
Needs in assets/:  PlotOfTime_fixed.html, script.txt (7 lines, one per scene)
Optional:          assets/music.mp3 (otherwise a lo-fi beat is generated)
"""
import hashlib
import importlib.util
import json
import math
import random
import re
import shutil
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path
from urllib.parse import urlparse

import visuals

VOICE = "en-US-AndrewMultilingualNeural"   # female: en-US-AvaMultilingualNeural
RATE = "+6%"             # higher = faster
GAP = 0.45             # pause between scenes in seconds
MUSIC_VOLUME = 0.14    # 0 = no music, higher = louder
COVER_TITLE = "The 2-Minute Rule"   # thumbnail title when there is no content.json
COVER_SECONDS = 0.1    # how long the thumbnail shows at the start of the video
FPS = 30
HOOK_GAP = 0.2       # shorter pause after the hook
BACKGROUND = "moving"   # "moving", "still" or "off"
LEAD = 0.15            # part of the pause that comes before the voice

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
BUILD = ROOT / "build"

CENTER_CSS = """
body { display:block !important; overflow:hidden; }
#video { position:absolute; left:0; top:0; transform:none !important; }
.brand { left:0 !important; right:0; text-align:center; }
.series-badge { top:165px !important; right:auto !important; left:50%; transform:translateX(-50%); white-space:nowrap; }
.scene { padding:250px 100px !important; }
.example { text-align:center !important; }
.scene-inner { animation:none !important; }
.scene.active .scene-inner { animation:sceneRise .8s ease both !important; }
.scene.active .example:nth-child(3) { animation-delay:.3s !important; }
.scene.active .example:nth-child(4) { animation-delay:1.1s !important; }
.scene.active .example:nth-child(5) { animation-delay:1.9s !important; }
/* no small label above the headings */
.eyebrow { display:none !important; }
/* bigger, easier to read on a phone; gold for emphasis, teal only for labels */
.description { font-size:44px !important; color:#c9cbd0 !important; }
#caption { font-size:44px !important; }
.serif { font-size:74px !important; }
.headline .teal { color:var(--gold) !important; }
"""

# Moves every CSS animation to the exact time of the frame being captured
FRAME_JS = """([t, total, captions]) => {
  updateVideo(t);
  if (window.__bg) window.__bg(t);
  const src = document.getElementById('sourceline');
  if (src) src.style.opacity = Math.min(Math.max((t - Number(src.dataset.from)) / 300, 0), 1);
  const c = captions.filter(x => x[0] <= t).pop();
  const box = document.getElementById('caption');
  if (c) {
    box.textContent = c[1];
    const k = c === captions[0] ? 1 : Math.min(Math.max((t - c[0]) / 160, 0), 1);   // each piece eases in
    box.style.transition = 'none';
    box.style.opacity = 0.35 + 0.65 * k;
    box.style.transform = 'translateY(' + 14 * (1 - k) * (1 - k) + 'px)';
  }
  document.getElementById('progress').style.width = (100 * t / total) + '%';
  window.__seen = window.__seen || new Map();
  document.body.offsetHeight;
  for (const a of document.getAnimations()) {
    if (!__seen.has(a)) __seen.set(a, t);
  }
  for (const [a, start] of __seen) {
    if (a.playState !== 'idle') { a.pause(); a.currentTime = t - start; }
  }
}"""


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"Failed: {cmd[0]}\n{result.stderr[-2000:]}")
    return result.stdout


def speak(cmd, tries=7):
    """The voice service sometimes drops the connection, so try a few times."""
    for attempt in range(1, tries + 1):
        result = subprocess.run(cmd, capture_output=True, text=True)
        if not result.returncode:
            return
        if attempt < tries:
            print(f"  Voice service did not answer, retrying in {attempt * 4} s...")
            time.sleep(attempt * 4)
    sys.exit("Voice service failed. Run the same command again in a few minutes;\n"
             "finished lines are saved.\n" + result.stderr[-600:])


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]))


def make_beat(path, bpm=84, sr=22050):
    """An original 4-bar lo-fi loop: soft keys, bass, kick, snare and swung hats."""
    random.seed(7)
    beat = 60 / bpm
    buf = [0.0] * int(sr * beat * 16)

    def add(at, length, fn):
        first = int(at * sr)
        for i in range(int(length * sr)):
            buf[(first + i) % len(buf)] += fn(i / sr)

    def tone(freq, vol, decay, bright=0.25):
        def fn(t):
            w = 2 * math.pi * freq * t
            return vol * min(t / 0.008, 1) * math.exp(-t * decay) * (math.sin(w) + bright * math.sin(2 * w))
        return fn

    def hz(midi):
        return 440 * 2 ** ((midi - 69) / 12)

    chords = [(41, [57, 60, 64, 67]), (40, [55, 59, 62, 64]),
              (38, [53, 57, 60, 64]), (36, [52, 55, 59, 62])]
    for bar, (root, notes) in enumerate(chords):
        start = bar * 4 * beat
        for at, vol in ((0, 0.085), (1.5, 0.05), (2.5, 0.06)):
            for k, note in enumerate(notes):
                add(start + at * beat + k * 0.018, 1.4, tone(hz(note), vol, 2.6))
        for at in (0, 1.75, 2.5):
            add(start + at * beat, 0.55, tone(hz(root), 0.22, 4.5, 0.15))
        for at in (0, 2.5):                     # kick
            add(start + at * beat, 0.28,
                lambda t: 0.55 * math.exp(-t * 14) * math.sin(2 * math.pi * (48 * t + 3 * (1 - math.exp(-t * 30)))))
        for at in (1, 3):                       # snare
            add(start + at * beat, 0.18,
                lambda t: math.exp(-t * 28) * (0.20 * random.uniform(-1, 1) + 0.12 * math.sin(2 * math.pi * 190 * t)))
        for n in range(8):                      # hats, off-beats played late for swing
            at = n * 0.5 + (0.09 if n % 2 else 0)
            last = [0.0]
            def hat(t, vol=0.09 if n % 2 else 0.06):
                x = random.uniform(-1, 1)
                y, last[0] = x - last[0], x
                return vol * math.exp(-t * 70) * y
            add(start + at * beat, 0.07, hat)

    peak = max(abs(x) for x in buf)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sr)
        out.writeframes(b"".join(struct.pack("<h", int(x / peak * 26000)) for x in buf))


def open_browser(p):
    for options in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(**options)
        except Exception as error:
            last = error
    sys.exit(f"No browser could be opened.\n{last}")


# Puts the words from content.json into your design
FILL_JS = """(c) => {
  const esc = t => String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const S = document.querySelectorAll('.scene'), s = c.scenes;
  const set = (i, sel, html) => S[i].querySelector(sel).innerHTML = html;
  const two = (a, b, colour) => esc(a) + '<br><span class="' + colour + '">' + esc(b) + '</span>';
  document.querySelector('.series-badge').textContent = c.badge;
  s.forEach((x, i) => set(i, '.eyebrow', esc(x.eyebrow)));
  set(0, '.headline', two(s[0].title, s[0].highlight, 'gold'));  set(0, '.serif', esc(s[0].sub));
  set(1, '.headline', two(s[1].title, s[1].highlight, 'coral')); set(1, '.description', esc(s[1].sub));
  set(2, '.rule-number', esc(s[2].big)); set(2, '.rule-label', esc(s[2].label)); set(2, '.serif', esc(s[2].sub));
  set(3, '.headline', two(s[3].title, s[3].highlight, 'gold'));
  set(3, '.principle-card p', '<strong>' + esc(s[3].card_strong) + '</strong><br>' + esc(s[3].card_text));
  set(4, '.headline', two(s[4].title, s[4].highlight, 'teal'));
  S[4].querySelectorAll('.example').forEach((e, n) =>
    e.innerHTML = '<span class="example-icon">0' + (n + 1) + '</span> ' + esc(s[4].items[n]));
  set(5, '#friction-title', esc(s[5].title)); set(5, '#friction-sub', esc(s[5].sub));
  set(6, '.closing-title', two(s[6].title, s[6].highlight, 'gold')); set(6, '.description', esc(s[6].sub));
  // shrink big text that would run off the screen
  document.querySelectorAll('.rule-number, .headline, .closing-title').forEach(e => {
    let size = parseFloat(getComputedStyle(e).fontSize);
    while (e.scrollWidth > e.clientWidth && size > 40) e.style.fontSize = (size -= 4) + 'px';
  });
}"""


# The thumbnail card. Text stays in the middle so Instagram's grid crop keeps it
COVER_JS = """([title, badge]) => {
  const card = document.createElement('div');
  card.id = 'cover';
  card.style.cssText = 'position:absolute;inset:0;z-index:100;background:#101113';
  card.innerHTML = '<div style="position:absolute;left:50px;right:50px;top:270px;bottom:270px;' +
    'border:10px solid #e8bd65;border-radius:50px;background:#1b1d20;display:flex;flex-direction:column;' +
    'align-items:center;justify-content:center;text-align:center;padding:60px">' +
    '<div class="b" style="color:#65c9bd;font-size:48px;font-weight:700;letter-spacing:8px"></div>' +
    '<div class="t" style="width:100%;font-size:150px;font-weight:700;line-height:1.08;margin:70px 0"></div>' +
    '<div style="font-size:56px;font-weight:700;letter-spacing:4px">PLOT<span style="color:#e8bd65">OF</span>TIME</div></div>';
  document.getElementById('video').appendChild(card);
  card.querySelector('.b').textContent = badge;
  const t = card.querySelector('.t'), words = title.split(' '), half = Math.ceil(words.length / 2);
  words.forEach((w, i) => {
    const span = document.createElement('span');
    span.textContent = w;
    span.style.whiteSpace = 'nowrap';
    if (i >= half) span.style.color = '#e8bd65';
    t.append(span, ' ');
  });
  let size = 150;
  while ((t.scrollWidth > t.clientWidth || t.offsetHeight > 850) && size > 50) t.style.fontSize = (size -= 6) + 'px';
}"""


def chunks(line, most=6):
    """Splits narration into short caption pieces, breaking at punctuation."""
    out = []
    for phrase in re.split(r"(?<=[.!?,;:])\s+", line):
        words = phrase.split()
        parts = -(-len(words) // most)
        for n in range(parts):
            out.append(" ".join(words[n * len(words) // parts:(n + 1) * len(words) // parts]))
    return out


def no_repeats(scenes):
    """A heading is two halves of one line. If the AI repeated words, split them."""
    for scene in scenes:
        if "highlight" not in scene:
            continue
        title, highlight = str(scene.get("title", "")).strip(), str(scene["highlight"]).strip()
        a, b = title.lower().strip(" .?!"), highlight.lower().strip(" .?!")
        if b.startswith(a) and len(b) > len(a):
            highlight = highlight[len(a):].strip()
        elif a.startswith(b) or a.endswith(b):
            words = title.split()
            half = (len(words) + 1) // 2
            title, highlight = " ".join(words[:half]), " ".join(words[half:])
        scene["title"], scene["highlight"] = title, highlight


SITES = {"wikipedia.org": "Wikipedia", "britannica.com": "Britannica", "apa.org": "APA",
         "nih.gov": "NIH", "psychologytoday.com": "Psychology Today"}


def site_name(url):
    host = urlparse(str(url)).netloc.lower().removeprefix("www.")
    return next((name for domain, name in SITES.items()
                 if host == domain or host.endswith("." + domain)), host)


def preflight():
    """Stops before any work if something is missing."""
    missing = [f"{tool} not found (winget install Gyan.FFmpeg, then reopen VS Code)"
               for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    missing += [f"run: python -m pip install {package}"
                for module, package in (("edge_tts", "edge-tts"), ("playwright", "playwright"))
                if not importlib.util.find_spec(module)]
    if not (ASSETS / "PlotOfTime_fixed.html").exists():
        missing.append(f"design file missing: {ASSETS / 'PlotOfTime_fixed.html'}")
    if missing:
        sys.exit("Fix these first:\n- " + "\n- ".join(missing))


def main(job=None):
    """job: a draft folder with content.json. Without it, renders assets/script.txt."""
    output = (job or ROOT) / "video.mp4"
    content = json.loads((job / "content.json").read_text(encoding="utf-8-sig")) if job else None
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"'{tool}' was not found on PATH.")
    for module, package in (("edge_tts", "edge-tts"), ("playwright", "playwright")):
        if not importlib.util.find_spec(module):
            sys.exit(f"Missing package. Run: python -m pip install {package}")
    from playwright.sync_api import sync_playwright

    html = ASSETS / "PlotOfTime_fixed.html"
    if not html.exists():
        sys.exit(f"Put your HTML file here: {html}")
    if content:
        lines = [scene["narration"].strip() for scene in content["scenes"]]
        opinion = str(content["scenes"][5].get("opinion", "")).strip()
        if opinion:      # said after scene 6, and labelled as the creator's view
            lines[5] += f" My take: {opinion}"
    else:
        lines = [l.strip() for l in (ASSETS / "script.txt").read_text(encoding="utf-8-sig").splitlines()
                 if l.strip()]
    if len(lines) != 7:
        sys.exit(f"script.txt needs exactly 7 lines (one per scene); it has {len(lines)}.")
    if content:
        no_repeats(content["scenes"])
    cache = BUILD / "voice_cache"      # finished lines are kept, so a re-run resumes
    cache.mkdir(parents=True, exist_ok=True)

    # 1. Voice, one clip per scene
    clips = []
    for i, line in enumerate(lines):
        key = hashlib.sha1(f"{VOICE}|{RATE}|{line}".encode()).hexdigest()[:16]
        clip = cache / f"{key}.mp3"
        print(f"Voice {i + 1}/7" + (" (saved earlier)" if clip.exists() else ""))
        if not clip.exists():
            part = cache / f"{key}.part.mp3"
            speak([sys.executable, "-m", "edge_tts", "--voice", VOICE, f"--rate={RATE}",
                   "--text", line, "--write-media", str(part)])
            part.replace(clip)
            time.sleep(1)      # asking too fast makes the service drop connections
        # Edge TTS leaves silence at both ends; trim it
        trimmed = BUILD / f"voice{i}.wav"
        cut = "silenceremove=start_periods=1:start_threshold=-45dB,areverse"
        run(["ffmpeg", "-y", "-i", str(clip), "-af", f"{cut},{cut}", str(trimmed)])
        clips.append((trimmed, duration(trimmed)))

    # 2. Scene timing follows the voice
    lengths = [round((d + GAP) * FPS) / FPS for _, d in clips]
    lengths[4] = max(lengths[4], 3.6)   # time for all three examples to appear
    lengths[0] += COVER_SECONDS - (GAP - HOOK_GAP)
    total = sum(lengths)
    timeline, start = [], 0.0
    for line, length in zip(lines, lengths):
        timeline.append({"start": start * 1000, "end": (start + length) * 1000, "text": line})
        start += length
    timeline[-1]["end"] += 1000
    timeline[0]["start"] = COVER_SECONDS * 1000
    # captions: a few words at a time, timed by their share of the line
    captions = []
    for scene, line, (_, spoken) in zip(timeline, lines, clips):
        done = 0
        for part in chunks(line):
            captions.append([scene["start"] + (LEAD * 1000 if done else 0)
                             + spoken * 1000 * done / len(line), part])
            done += len(part) + 1

    # 3. Audio: voice + music
    cmd = ["ffmpeg", "-y"]
    filters = []
    for i, ((clip, _), length) in enumerate(zip(clips, lengths)):
        cmd += ["-i", str(clip)]
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,"
                       f"adelay={int((LEAD + (COVER_SECONDS if i == 0 else 0)) * 1000)}:all=1,apad,atrim=0:{length:.4f}[a{i}]")
    filters.append("".join(f"[a{i}]" for i in range(7)) + "concat=n=7:v=0:a=1[voice]")
    music = ASSETS / "music.mp3"
    if music.exists():
        cmd += ["-stream_loop", "-1", "-i", str(music)]
    else:   # original lo-fi beat made by this script
        beat = BUILD / "beat.wav"
        make_beat(beat)
        cmd += ["-stream_loop", "-1", "-i", str(beat)]
    filters.append(f"[7:a]aresample=48000,aformat=channel_layouts=stereo,lowpass=f=7000,"
                   f"atrim=0:{total:.4f},afade=t=in:d=0.5,afade=t=out:st={total - 2:.3f}:d=2,"
                   f"volume={MUSIC_VOLUME * (1 if music.exists() else 2):.3f}[music]")
    filters.append("[voice][music]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[mix]")
    audio = BUILD / "audio.wav"
    run(cmd + ["-filter_complex", ";".join(filters), "-map", "[mix]", str(audio)])

    # 4. Capture your HTML frame by frame
    frames = round(total * FPS)
    log = open(BUILD / "ffmpeg.log", "w")
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-", "-i", str(audio),
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         "-t", f"{total:.3f}", "-movflags", "+faststart", str(output)],
        stdin=subprocess.PIPE, stderr=log)
    with sync_playwright() as p:
        browser = open_browser(p)
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.add_init_script("window.requestAnimationFrame = () => 0;")   # stop live preview
        page.goto(html.as_uri(), wait_until="load")
        page.add_style_tag(content=CENTER_CSS)
        page.evaluate("() => document.fonts.ready.then(() => true)")
        if content:
            page.evaluate(FILL_JS, content)
            # each example appears when the voice reaches it
            said = lines[4].lower()
            for i, item in enumerate(content["scenes"][4]["items"]):
                at = said.find(str(item).lower().strip(" ."))
                if at >= 0:
                    wait = LEAD + clips[4][1] * at / len(said)
                    page.evaluate("([i, s]) => document.querySelectorAll('.example')[i]"
                                  ".style.setProperty('animation-delay', s + 's', 'important')",
                                  [i, round(max(wait - 0.2, 0), 2)])
        page.add_style_tag(content=visuals.CSS)
        if content:
            page.evaluate(visuals.GRAPHIC_JS, content["scenes"][3].get("visual"))
            page.evaluate(visuals.WORDS_JS)
            meta = content.get("_meta", {})
            sources = meta.get("sources", [])
            names = list(dict.fromkeys(site_name(sources[i]["url"]) for i in meta.get("used", [])
                                       if i < len(sources)))[:3]
            if names:      # from the first factual scene onwards
                page.evaluate(visuals.SOURCE_JS, [", ".join(names), timeline[2]["start"]])
            if opinion:
                at = lines[5].rfind("My take:") / len(lines[5])
                page.evaluate(visuals.OPINION_JS, [opinion, round(max(LEAD + clips[5][1] * at - 0.2, 0), 2)])
        page.evaluate(visuals.BACKGROUND_JS, BACKGROUND)
        page.evaluate("t => timeline.splice(0, timeline.length, ...t)", timeline)
        page.evaluate("() => document.fonts.ready.then(() => true)")
        title = content["title"] if content else COVER_TITLE
        badge = content["badge"] if content else "PSYCHOLOGY"
        page.evaluate(COVER_JS, [title, badge])
        thumbnail = output.with_name("thumbnail.jpg")
        page.screenshot(path=str(thumbnail), type="jpeg", quality=92)
        print(f"Thumbnail: {thumbnail}")
        for n in range(frames):
            if n == round(COVER_SECONDS * FPS):
                page.evaluate("() => document.getElementById('cover').remove()")
            page.evaluate(FRAME_JS, [n * 1000 / FPS, total * 1000, captions])
            encoder.stdin.write(page.screenshot(type="jpeg", quality=95))
            if n % 90 == 0:
                print(f"Frame {n}/{frames}")
        browser.close()
    encoder.stdin.close()
    if encoder.wait():
        sys.exit(f"ffmpeg failed, see {BUILD / 'ffmpeg.log'}")
    print(f"Done: {output} ({total:.1f} s)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
