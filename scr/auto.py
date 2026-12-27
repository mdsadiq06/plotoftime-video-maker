"""PlotOfTime: enter a topic -> AI fact check -> you approve -> video, thumbnail, caption.

Run from the project folder:  python scr/auto.py
Re-render an old draft:       python scr/auto.py drafts/FOLDER
Needs GROQ_API_KEY=... in a file called .env in the project folder.
Optional: GEMINI_API_KEY=... adds a second fact checker.
"""
import csv
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import make_video

ROOT = make_video.ROOT
MODEL = "openai/gpt-oss-120b"
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]   # tried in this order

# fields each of the seven scenes needs, with the longest text that fits the design
SCENES = [
    {"title": 22, "highlight": 18, "sub": 40},                       # hook
    {"title": 22, "highlight": 18, "sub": 90},                       # problem
    {"big": 6, "label": 22, "sub": 40},                              # key idea
    {"title": 22, "highlight": 18, "card_strong": 26, "card_text": 40},  # explanation
    {"title": 18, "highlight": 18},                                  # three examples
    {"title": 45, "sub": 55},                                        # new way to see it
    {"title": 18, "highlight": 18, "sub": 45},                       # closing
]

PROMPT = """You write vertical short videos (about 45 seconds) for PlotOfTime,
a channel about psychology and history for a general audience.

Rules:
- Only well-established facts. No invented statistics, quotes, studies or stories.
- If something is disputed or a popular myth, say so or leave it out.
- Plain spoken English a 12-year-old follows on first hearing. Short sentences. No "subscribe".
- Scene 1 must name the topic (for example "the Silk Road").
- No classroom, kitchen or similar comparisons unless they truly explain something.
- No jargon or abbreviations. If one hard word is truly needed, explain it at once in
  everyday words. Never put a hard word in the title or on screen without that.
- Use one everyday example the viewer can picture.
- First write the narration as ONE connected story, as a person would tell a friend, then
  split it into the seven scenes. Each sentence must follow from the one before and make
  sense on first hearing. Explain cause and effect ("so", "because"). No riddle-like
  phrases or odd metaphors.
- No exact numbers, hours or percentages unless they are textbook facts.
- Scene 1 narration: at most 12 words. Open with a concrete question or surprising true
  situation the viewer recognises. No greeting, no "have you ever wondered".
- Scene 2 narration: at most 18 words. Raise the stakes and promise what they will learn;
  keep the answer for scene 3 onward.
- The hook must be honest: never exaggerate a fact to grab attention.
- 75 to 95 narration words in total across seven scenes. One or two short sentences each.
- Scene 5 narration must say all three items out loud, so they can be read on screen.
- Screen text matches what the voice is saying in that scene, using its key words.
- Every heading (title + highlight together, big + label, card_strong + card_text) must be a
  complete, natural phrase that makes sense to someone with the sound off. Never a chopped
  piece of a sentence or a lone word like "Think". Do not repeat words between title and
  highlight; they are the two halves of one heading.
- Headlines are concrete ("It can cost you a job"), never vague ("Impact", "Why it matters").
- Scene 5 items use the exact words spoken in its narration, in the same order.
- Scene 3 narration: at most 16 words.

Scenes in order: 1 hook, 2 problem or background, 3 key idea (big = a number,
year or very short word), 4 explanation, 5 three examples or key moments,
6 a new way to see it, 7 closing takeaway.

Return only JSON in this shape, respecting the maximum characters:
{"title": "video title", "badge": "PSYCHOLOGY or HISTORY", "caption": "description: 3 or 4 plain sentences (250-450 characters) that hook, say what the viewer learns and end with a question",
 "hashtags": ["exactly 10 relevant hashtags, the 5 most specific first"],
 "scenes": [SCENE_SHAPES]}
Every scene has "eyebrow" (max 30) and "narration" (one or two sentences).
Scene 5 also has "items": exactly three strings (max 30 each)."""
PROMPT = PROMPT.replace("SCENE_SHAPES", ", ".join(
    json.dumps({"eyebrow": 30, **shape, "narration": "text"}) for shape in SCENES))


def setting(name):
    """Reads a value from the environment or the .env file."""
    value = os.environ.get(name)
    env = ROOT / ".env"
    if not value and env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, _, found = line.partition("=")
            if key.strip() == name:
                value = found.strip().strip("\"'")
    return value


def api_key():
    return setting("GROQ_API_KEY") or sys.exit(f"Add a line GROQ_API_KEY=your-key to {ROOT / '.env'}")


def ask_gemini(system, user):
    """Second opinion. Returns (answer, problem); it never stops the program."""
    body = json.dumps({"system_instruction": {"parts": [{"text": system}]},
                       "contents": [{"role": "user", "parts": [{"text": user}]}],
                       "generationConfig": {"responseMimeType": "application/json"}}).encode()
    chosen = setting("GEMINI_MODEL")
    problem = "no answer"
    for model in ([chosen] if chosen else GEMINI_MODELS):
        request = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
            {"x-goog-api-key": setting("GEMINI_API_KEY"), "Content-Type": "application/json"})
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(request, timeout=90) as reply:
                    parts = json.load(reply)["candidates"][0]["content"]["parts"]
                return json.loads("".join(x.get("text", "") for x in parts)), None
            except urllib.error.HTTPError as error:
                problem = f"error {error.code} from {model}"
                if error.code in (429, 500, 503) and attempt == 1:
                    time.sleep(20)
                    continue
                break
            except (OSError, ValueError, KeyError, IndexError) as error:
                problem = f"{type(error).__name__} from {model}"
                break
    return None, problem


def second_opinion(data, rewrite):
    """Returns (data, report lines) from Gemini."""
    if not setting("GEMINI_API_KEY"):
        return data, ["Second checker: off (no GEMINI_API_KEY in .env)."]
    print("Asking Gemini for a second opinion...")
    result, problem = ask_gemini(REVIEW, json.dumps(data))
    claims = result.get("claims") if isinstance(result, dict) else None
    if not isinstance(claims, list) or not claims or not all(isinstance(c, dict) for c in claims):
        return data, [f"Second checker did NOT run ({problem or 'unreadable answer'}). Type c to retry."]
    flagged = [c for c in claims if c.get("verdict") != "fine"]
    if not flagged:
        return data, ["Gemini: no fact issues found."]
    draft = result.get("draft")
    fixed = (rewrite and isinstance(draft, dict) and draft != data
             and len(check(draft)[0]) <= len(check(data)[0]))
    head = (f"Gemini found {len(flagged)} issue(s) and rewrote the script. Read those scenes:"
            if fixed else f"Gemini: {len(flagged)} FACT ISSUE(S):")
    lines = [head] + [f"- scene {c.get('scene', '?')}: {c.get('claim')}\n    why: {c.get('reason', '')}"
                      for c in flagged]
    return (draft if fixed else data), lines


def ask(system, user):
    body = {"model": MODEL, "reasoning_effort": "low", "max_completion_tokens": 3000,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions", json.dumps(body).encode(),
        {"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json",
         "User-Agent": "PlotOfTime/1.0"})
    for attempt in range(1, 5):
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:
                return json.loads(json.load(reply)["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < 4:
                print(f"  Groq is busy (rate limit), waiting {attempt * 20} s...")
                time.sleep(attempt * 20)
                continue
            sys.exit(f"Groq error {error.code}: {error.read().decode(errors='replace')[:300]}")
        except (urllib.error.URLError, TimeoutError) as error:
            sys.exit(f"Could not reach Groq: {error}")
        except json.JSONDecodeError:
            return {}


def check(data):
    """Returns (errors that stop the video, warnings that do not)."""
    errors, warnings = [], []
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 7 or not all(isinstance(x, dict) for x in scenes):
        return ["there must be exactly seven scenes"], []
    for key in ("title", "badge", "caption"):
        if not data.get(key):
            errors.append(f"missing {key}")

    def length(where, value, limit):
        if not value:
            errors.append(f"{where} is missing")
        elif len(value) > limit * 1.6:
            errors.append(f"{where} is far too long ({len(value)} characters, aim for {limit})")
        elif len(value) > limit:
            warnings.append(f"{where} is a bit long ({len(value)}/{limit})")

    for n, (scene, shape) in enumerate(zip(scenes, SCENES), 1):
        for key, limit in {"eyebrow": 30, "narration": 240, **shape}.items():
            length(f"scene {n}: {key}", str(scene.get(key, "")).strip(), limit)
    items = scenes[4].get("items")
    if not isinstance(items, list) or len(items) != 3:
        errors.append("scene 5: needs exactly three items")
    else:
        for i, item in enumerate(items, 1):
            length(f"scene 5: item {i}", str(item).strip(), 30)
    return errors, warnings


def fix(data, topic):
    """Asks the AI to repair the draft. Keeps the old one if the answer is worse."""
    errors, warnings = check(data)
    new = ask(PROMPT, f"{topic}\n\nRewrite this draft. Fix every problem and count the characters: "
                      f"{errors + warnings}\n{json.dumps(data)}")
    new_errors, new_warnings = check(new)
    better = (len(new_errors), len(new_warnings)) < (len(errors), len(warnings))
    return new if better else data


REVIEW = """You are a strict fact checker for a short video about psychology or history.
You did not write it. Check every factual claim in the narration, screen text, title and caption.
Verdicts: "fine" = well established; "shaky" = overstated, disputed or uncertain;
"wrong" = false or probably invented. When unsure, say shaky.
Also treat jargon, abbreviations and textbook wording as problems: mark them "shaky"
and rewrite in everyday words. Check every number with extra care.
Then read all seven narrations aloud in order as one story. Rewrite any sentence that is
awkward, vague, does not follow from the one before, or makes no sense on its own, and any
on-screen heading that is not a natural phrase. These rewrites are not claims.
For each claim give the scene number it is in.
Then correct the draft: soften shaky claims, remove or replace wrong ones. Change nothing else,
keep the same JSON shape, seven scenes and similar lengths.
Return only JSON: {"claims": [{"scene": 1, "claim": "...", "verdict": "fine", "reason": "short"}], "draft": {...}}"""


def review_once(data):
    result = ask(REVIEW, json.dumps(data))
    claims = result.get("claims")
    if not isinstance(claims, list) or not claims or not all(isinstance(c, dict) for c in claims):
        return None, None
    return claims, result.get("draft")


def stamp(data):
    """Changes whenever the words change, so an edited script is checked again."""
    words = [data.get("title"), data.get("caption"), data.get("scenes")]
    return hashlib.sha1(json.dumps(words, sort_keys=True).encode()).hexdigest()


def fact_check(data, job, rewrite=True):
    """Second AI pass. rewrite=False only reports, so your own edits are kept."""
    print("Checking facts and wording...")
    changed = False
    try:
        claims, draft = review_once(data)
        if (rewrite and claims and isinstance(draft, dict) and draft != data
                and len(check(draft)[0]) <= len(check(data)[0])):
            data, changed = draft, True
            claims, _ = review_once(data)
    except SystemExit as error:
        print(f"  {error}")
        claims = None
    if claims is None:
        report = ["The check did NOT run. Type c to try again."]
    else:
        flagged = [c for c in claims if c.get("verdict") != "fine"]
        report = ["(Some wording was rewritten by the checker.)"] if changed else []
        if flagged:
            report.append(f"{len(flagged)} FACT ISSUE(S):")
            report += [f"- scene {c.get('scene', '?')}: {c.get('claim')}\n    why: {c.get('reason', '')}"
                       for c in flagged]
        else:
            report.append("Groq: no fact issues found.")
    data, extra = second_opinion(data, rewrite)
    report += [""] + extra + ["(Both checkers are AI and can be wrong.)"]
    (job / "factcheck.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    if claims is not None:
        (job / "checked.txt").write_text(stamp(data), encoding="utf-8")
    (job / "content.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def numbers(data):
    """Every number in the video, found by code, because the AI can miss wrong ones."""
    found = []
    for n, scene in enumerate(data.get("scenes", []), 1):
        texts = [str(v) for k, v in scene.items() if k not in ("eyebrow", "items")]
        texts += [str(i) for i in scene.get("items", [])]
        hits = dict.fromkeys(re.findall(r"\d[\d,.]*%?", " ".join(texts)))
        if hits:
            found.append(f"- scene {n}: {', '.join(h.rstrip('.,') for h in hits)}")
    return found


def covered():
    """Rows of topics.csv: date, topic, title, folder."""
    path = ROOT / "topics.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [row for row in csv.reader(file) if len(row) == 4][1:]


def log_topic(job, title):
    rows = covered()
    if any(row[3] == job.name for row in rows):
        return
    topic_file = job / "topic.txt"
    topic = topic_file.read_text(encoding="utf-8").strip() if topic_file.exists() else title
    path = ROOT / "topics.csv"
    new = not path.exists()
    try:
        with path.open("a", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            if new:
                writer.writerow(["date", "topic", "title", "folder"])
            writer.writerow([time.strftime("%Y-%m-%d"), topic, title, job.name])
    except PermissionError:
        print("Could not update topics.csv (close it in Excel).")


def choose_topic():
    done = [row[1] for row in covered()]
    topic = input("Topic (or press Enter for ideas): ").strip()
    if topic:
        if topic.lower() in (t.lower() for t in done):
            if input("You already made this one. Make it again? y/n: ").strip().lower() != "y":
                sys.exit("Stopped.")
        return topic
    ideas = ask('Suggest five specific, accurate short-video topics about psychology or history. '
                'Return only JSON: {"ideas": ["..."]}', f"Surprise me. Avoid these, already made: {done[-40:]}").get("ideas", [])
    for n, idea in enumerate(ideas, 1):
        print(f"  {n}. {idea}")
    pick = input("Number or your own topic: ").strip()
    if pick.isdigit() and 0 < int(pick) <= len(ideas):
        return ideas[int(pick) - 1]
    return pick or sys.exit("No topic chosen.")


def write_draft(topic):
    print("Writing the script...")
    data = ask(PROMPT, topic)
    for _ in range(2):
        if not any(check(data)):
            break
        print("Fixing the draft...")
        data = fix(data, topic)
    name = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "video"
    job = ROOT / "drafts" / f"{time.strftime('%Y%m%d-%H%M')}-{name}"
    job.mkdir(parents=True, exist_ok=True)
    (job / "topic.txt").write_text(topic, encoding="utf-8")
    (job / "content.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    if not check(data)[0]:
        data = fact_check(data, job)
    return job


def review(job):
    """Show the draft until it is approved. Returns the approved content."""
    path = job / "content.json"
    checked = job / "checked.txt"
    tried = None
    while True:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            errors, _ = check(data)
        except json.JSONDecodeError as error:
            data, errors = {}, [f"the file has a typing error: {error}"]
        # check automatically when the words are new or were changed
        if not errors and stamp(data) != tried:
            if not checked.exists() or checked.read_text(encoding="utf-8") != stamp(data):
                data = fact_check(data, job, rewrite=not checked.exists())
                errors, _ = check(data)
            tried = stamp(data)
        make_video.no_repeats([x for x in data.get("scenes", []) if isinstance(x, dict)])
        print(f"\n--- {data.get('title', '')} ---")
        for n, scene in enumerate(data.get("scenes", []), 1):
            print(f"{n}. {scene.get('narration', '')}")
        report = job / "factcheck.txt"
        if report.exists() and not errors:
            print("\n" + report.read_text(encoding="utf-8").rstrip())
        if numbers(data):
            print("\nCHECK THESE NUMBERS YOURSELF:")
            print("\n".join(numbers(data)))
        for error in errors:
            print(f"   PROBLEM: {error}")
        print(f"\nEdit if needed, then save: {path}")
        answer = input("Enter = make video, f = AI fix, c = check again, r = reload after editing, q = quit: ").strip().lower()
        if answer == "q":
            sys.exit("Stopped. The draft is saved.")
        if answer == "f" and data:
            print("Fixing the draft...")
            data = fix(data, data.get("title", job.name))
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            (job / "factcheck.txt").unlink(missing_ok=True)
            checked.unlink(missing_ok=True)
        elif answer == "c" and data:
            fact_check(data, job, rewrite=False)
        elif answer == "":
            if not errors:
                # read again in case the file was edited just now
                try:
                    data = json.loads(path.read_text(encoding="utf-8-sig"))
                    if not check(data)[0]:
                        if stamp(data) == tried:
                            return data
                        print("\nThe file changed. Checking it first...")
                except json.JSONDecodeError:
                    pass
            else:
                print("\n>>> No video yet: fix the PROBLEM lines first (type f).")


def write_caption(job, data):
    tags = list(dict.fromkeys("#" + str(t).strip().lstrip("#").replace(" ", "")
                              for t in data.get("hashtags", []) if str(t).strip("# ")))
    text = f"{data['title']}\n\n{data['caption']}"
    (job / "caption.txt").write_text(
        f"===== YOUTUBE =====\n{text}\n\n{' '.join(tags)}\n\n"
        f"===== INSTAGRAM (5 hashtags max) =====\n{data['caption']}\n\n{' '.join(tags[:5])}\n",
        encoding="utf-8")


def main():
    make_video.preflight()
    api_key()
    if len(sys.argv) > 1:
        job = Path(sys.argv[1]).resolve()
    else:
        job = write_draft(choose_topic())
    data = review(job)
    make_video.main(job)
    log_topic(job, data["title"])
    write_caption(job, data)
    print(f"\nWatch it, then upload:\n  {job / 'video.mp4'}\n  {job / 'thumbnail.jpg'}\n  {job / 'caption.txt'}")


if __name__ == "__main__":
    main()
