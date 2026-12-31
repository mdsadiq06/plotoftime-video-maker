"""PlotOfTime in the browser.

Run from the project folder:  python -m streamlit run scr/app.py
Pick a number -> script is written and checked -> you approve -> video -> download.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import streamlit as st

import auto
import make_video

ROOT = auto.ROOT
DRAFTS = ROOT / "drafts"
SOURCE_CHOICES = {"Choose by topic": "auto", "Wikipedia": "wikipedia", "Tavily": "tavily"}
GRAPHICS = ["none", "swatches", "steps", "route"]
STYLE = """<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600;700&display=swap');
h1, h2, h3, .brand { font-family:'Space Grotesk', sans-serif; }
.brand { text-align:center; font-size:3rem; font-weight:700; letter-spacing:3px; }
.brand span { color:#e8bd65; }
.tag { text-align:center; color:#65c9bd; letter-spacing:5px; font-size:.8rem; margin-bottom:1.5rem;
       padding-bottom:1.2rem; border-bottom:2px solid #e8bd65; }
h3 { color:#e8bd65; }
button[kind="primary"], button[data-testid="stBaseButton-primary"] { color:#101113 !important; font-weight:700; }
button[kind="primary"] p, button[data-testid="stBaseButton-primary"] p { color:#101113 !important; font-weight:700; }
</style>"""

st.set_page_config(page_title="PlotOfTime", page_icon="⏳", layout="centered")
state = st.session_state
state.setdefault("job", None)
state.setdefault("version", 0)      # changes when the files change, to refresh the boxes
state.setdefault("ideas", [])


def guard(work, message):
    """Runs a slow step. auto.py stops with sys.exit, which is shown here instead."""
    try:
        with st.spinner(message):
            return work()
    except SystemExit as error:
        st.error(str(error))
    except Exception as error:      # keep the page open and show what went wrong
        st.exception(error)
    st.stop()


def read(path):
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


def open_job(job):
    state.job = str(job) if job else None
    state.version += 1


def sidebar():
    with st.sidebar:
        st.subheader("My videos")
        drafts = sorted((p for p in DRAFTS.glob("*") if (p / "content.json").exists()), reverse=True)
        picked = st.selectbox("Saved drafts", ["-"] + [p.name for p in drafts[:30]])
        if st.button("Open", disabled=picked == "-"):
            open_job(DRAFTS / picked)
            st.rerun()
        missing = [n for n in ("GROQ_API_KEY", "GEMINI_API_KEY", "TAVILY_API_KEY") if not auto.setting(n)]
        st.caption("Missing in .env: " + ", ".join(missing) if missing else "All API keys found.")


def new_video():
    st.subheader("Pick a topic")
    if not state.ideas:
        state.ideas = guard(auto.suggest_topics, "Thinking of five topics...")[:5]
    for n, idea in enumerate(state.ideas, 1):
        st.markdown(f"**{n}.** {idea}")
    numbers = list(range(1, len(state.ideas) + 1))
    pick = st.radio("Your number", numbers, index=None, horizontal=True)
    typed = st.text_input("Or type your own topic")
    topic = typed.strip() or (state.ideas[pick - 1] if pick else "")
    with st.expander("More options"):
        choice = st.radio("Sources", list(SOURCE_CHOICES), horizontal=True)
        if st.button("Five new topics"):
            state.ideas = []
            st.rerun()
    if topic.lower() in [row[1].lower() for row in auto.covered()]:
        st.warning("You already made a video on this topic.")
    if st.button("Create", type="primary", disabled=not topic, width="stretch"):
        job = guard(lambda: auto.write_draft(topic, SOURCE_CHOICES[choice]),
                    "Finding sources, writing and checking the script...")
        open_job(job)
        st.rerun()


def editor(data):
    """Boxes for every line. Returns the data with what is in the boxes."""
    edited = json.loads(json.dumps(data))
    key = f"{state.job}-{state.version}"
    for field in ("title", "caption"):
        edited[field] = st.text_area(field.title(), str(data.get(field, "")), key=f"{key}-{field}")
    scenes = edited.get("scenes")
    if not isinstance(scenes, list):
        return edited
    for n, (scene, shape) in enumerate(zip(scenes, auto.SCENES), 1):
        st.markdown(f"**Scene {n}**")
        scene["narration"] = st.text_area("Spoken", str(scene.get("narration", "")), key=f"{key}-{n}-narration")
        for field, limit in shape.items():
            scene[field] = st.text_input(f"{field} (aim for {limit} characters)",
                                         str(scene.get(field, "")), key=f"{key}-{n}-{field}")
        if n == 4:
            visual = scene.get("visual") if isinstance(scene.get("visual"), dict) else {}
            kind = visual.get("type") if visual.get("type") in GRAPHICS else "none"
            kind = st.selectbox("Graphic", GRAPHICS, GRAPHICS.index(kind), key=f"{key}-graphic")
            labels = st.text_input("Graphic labels, separated by commas",
                                   ", ".join(str(x) for x in visual.get("labels") or []), key=f"{key}-labels")
            new = {"type": kind, "labels": [x.strip() for x in labels.split(",") if x.strip()]}
            if "visual" in scene or kind != "none":
                scene["visual"] = new
        if n == 5:
            items = [str(i) for i in scene.get("items", [])] + ["", "", ""]
            scene["items"] = [st.text_input(f"Example {i + 1}", items[i], key=f"{key}-item-{i}")
                              for i in range(3)]
    return edited


def render(job, data):
    """The renderer runs as its own program, so the browser it uses cannot upset Streamlit."""
    with st.status("Making the video. This takes a few minutes...", expanded=True) as status:
        box = st.empty()
        lines = []
        process = subprocess.Popen(
            [sys.executable, "-u", str(Path(make_video.__file__)), str(job)], cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            lines.append(line.rstrip())
            box.code("\n".join(lines[-8:]))
        if process.wait():
            log = ROOT / "build" / "last_error.txt"
            log.parent.mkdir(exist_ok=True)
            log.write_text("\n".join(lines), encoding="utf-8")
            status.update(label=f"The video was not made. The full error is saved in {log}", state="error")
            return False
        auto.log_topic(job, data["title"])
        auto.write_caption(job, data)
        status.update(label="Video ready", state="complete")
    return True


def results(job):
    video = job / "video.mp4"
    if not video.exists():
        return
    st.subheader("Your video")
    meta = auto.read_meta(job)
    if meta.get("rendered") and meta["rendered"] != meta.get("checked"):
        st.warning("The script changed after this video was made.")
    st.video(str(video))
    st.download_button("Download video", video.read_bytes(), f"{job.name}.mp4", "video/mp4",
                       type="primary", width="stretch")
    thumbnail = job / "thumbnail.jpg"
    with st.expander("Thumbnail and caption"):
        if thumbnail.exists():
            st.image(str(thumbnail), width=270)
            st.download_button("Download thumbnail", thumbnail.read_bytes(), f"{job.name}.jpg", "image/jpeg")
        st.code(read(job / "caption.txt"), language=None, wrap_lines=True)


def review(job):
    if st.button("← New video"):
        open_job(None)
        st.rerun()
    try:
        data, meta = auto.read_job(job)
    except (OSError, ValueError, AttributeError, TypeError):
        st.error("content.json cannot be read. Fix it in VS Code, then open the draft again.")
        return
    st.subheader(str(data.get("title", "")))
    for n, scene in enumerate(data.get("scenes", []), 1):
        st.markdown(f"{n}. {scene.get('narration', '')}")

    scenes = data.get("scenes")
    take = None
    if isinstance(scenes, list) and len(scenes) == 7:
        take = st.text_input("My take (optional). Your own opinion, said near the end.",
                             str(scenes[5].get("opinion", "")), key=f"{state.job}-{state.version}-take").strip()
        if not take and st.button("Suggest one"):
            idea = guard(lambda: auto.suggest_opinion(data), "Thinking...")
            if idea:
                auto.keep_opinion(data, idea)
                auto.write_data(job, data)
                open_job(job)
                st.rerun()
            st.info("No suggestion for this topic. Write your own, or leave it empty.")

    with st.expander("Edit the script"):
        edited = editor(data)
    if take is not None and take != str(scenes[5].get("opinion", "")).strip():
        auto.keep_opinion(edited, take)
    changed = edited != data
    errors, warnings = auto.check(edited)
    for problem in errors:
        st.error(problem)
    if changed and st.button("Save and check again", type="primary", disabled=bool(errors)):
        auto.write_data(job, edited)
        guard(lambda: auto.fact_check(edited, job, rewrite=False), "Checking facts...")
        open_job(job)
        st.rerun()
    if (errors or warnings) and st.button("AI fix"):
        def repair():
            sources = auto.load_sources(job)
            fixed = auto.fix(edited, edited.get("title") or job.name, sources)
            auto.keep_opinion(fixed, edited["scenes"][5].get("opinion", ""))
            auto.write_data(job, fixed)
            if not auto.check(fixed)[0]:
                auto.fact_check(fixed, job, rewrite=False)
        guard(repair, "Fixing and checking...")
        open_job(job)
        st.rerun()
    for warning in warnings:
        st.caption(f"Note: {warning}")

    checked = not changed and meta.get("checked") == auto.stamp(data)
    if not checked:
        st.warning("This wording has not been checked yet.")
        if not changed and st.button("Check facts", disabled=bool(errors)):
            guard(lambda: auto.fact_check(data, job, rewrite=False), "Checking facts...")
            st.rerun()
    report = meta.get("report", "")
    if report:
        with st.expander("Fact check", expanded="ISSUE" in report):
            st.text(report)
    numbers = auto.numbers(edited)
    if numbers:
        st.warning("Check these numbers yourself:\n\n" + "\n".join(numbers))
    sources = meta.get("sources", [])
    if sources:
        with st.expander(f"Sources ({len(sources)})"):
            for n, source in enumerate(sources, 1):
                if n - 1 not in meta.get("used", []):
                    st.caption("Not quoted by the checker:")
                st.markdown(f"[{source['title']}]({source['url']})")

    approved = st.checkbox("I read the script and the fact check", key=f"ok-{job.name}-{auto.stamp(edited)}")
    if st.button("Make video", type="primary", width="stretch",
                 disabled=not (approved and checked and not errors)):
        if render(job, data):
            auto.set_meta(job, rendered=auto.stamp(data))
    results(job)


st.markdown(STYLE, unsafe_allow_html=True)
sidebar()
st.markdown('<div class="brand">PLOT<span>OF</span>TIME</div><div class="tag">PSYCHOLOGY · HISTORY</div>',
            unsafe_allow_html=True)
if state.job and Path(state.job).exists():
    review(Path(state.job))
else:
    new_video()
