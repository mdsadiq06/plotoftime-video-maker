PLOTOFTIME - AUTOMATED SHORT VIDEO MAKER
=========================================
Type a topic and get a vertical video (1080x1920), a thumbnail and a caption
about psychology or history. A person approves every script, and uploading
is done by hand. Built with AI assistance.


WHAT TO INSTALL (read this first)
---------------------------------
Built and used on Windows with VS Code.

  Program              How to get it                        Why it is needed
  Python (3.15 used)   python.org                           runs the code
  FFmpeg (9.1 used)    winget install Gyan.FFmpeg           voice, music, video
  Edge or Chrome       already on most Windows PCs          draws the frames
  Git (optional)       git-scm.com                          to download the code

Python packages, all listed in requirements.txt:
  python -m pip install -r requirements.txt
    edge-tts     the narrator voice (7.4.3 used)
    playwright   controls the browser
    streamlit    the web app
  No Edge or Chrome? Also run: python -m playwright install chromium

The pip package called "ffmpeg" is not FFmpeg. Use the winget command, then
reopen the terminal. Whisper and LanguageTool are not used.

Keys: create a file named .env in the main folder. Each person uses their own.
  GROQ_API_KEY=...      required   https://console.groq.com/keys
  GEMINI_API_KEY=...    optional   https://aistudio.google.com/apikey
  TAVILY_API_KEY=...    optional   https://app.tavily.com
Never share or upload .env. Wikipedia needs no key.

The first run needs internet (voice, AI, fonts and sources).

1. THE PROCESS
--------------
1. Started with one video, "Why the 2-Minute Rule Fixes Procrastination",
   which was silent and unfinished in an online editor.
2. First script: Edge TTS voice and FFmpeg with plain animated text.
   It worked, but did not look like the intended style.
3. Switched to an HTML design. A browser draws the animation, the script
   captures it frame by frame, and FFmpeg adds voice and music.
4. Added an original beat, a faster voice and shorter pauses.
5. Added topic-to-video: AI writes the script, a person reviews it.
6. Added a thumbnail that is also the first frame of the video.
7. Added a second AI fact check and a log of topics already made.
8. Polished it: plainer language, shorter scripts, captions in small pieces,
   examples that appear as they are spoken, clean transitions, louder audio,
   longer descriptions and hashtags, and resumable voice generation.
9. Added an optional second fact checker from another company (Google Gemini),
   and made checking automatic.

Problems met and how they were fixed
- Script file not found: put the files in the right project folders.
- "ffmpeg not found": pip's ffmpeg package is not the FFmpeg program;
  installed FFmpeg with winget.
- "timeline is not defined": replaced the HTML with the correct copy.
- Voice service dropped the connection: added automatic retries.
- Draft blocked by long text: looser limits, a clear message and an AI fix.
- Headings printed twice: clearer AI instructions and an automatic split.
- Repeated voice failures: more retries and saved clips, so re-runs resume.
- AI stated wrong numbers that the AI check missed: a person must check them.


2. HOW THIS REFINES MY EARLIER PROJECT
--------------------------------------
Earlier project (kids' lessons)     This project
--------------------------------    --------------------------------
Scenes drawn in Python              Scenes designed in HTML/CSS
(Pillow, MoviePy, NumPy)            (the browser draws them)
Many source files                   Two Python files, one HTML file
Stages run one by one               One command
Quiz pictures made by code          Mostly text and layout

The earlier project handles custom pictures and quizzes. This one is shorter
and easier to change, but its seven-scene layout is fixed.


3. FILES AND HOW THEY CONNECT
-----------------------------
claude/
|-- .env                  private API keys (never share or upload)
|-- README.txt            this file
|-- topics.csv            log of videos made (created automatically)
|-- assets/
|   |-- PlotOfTime_fixed.html   visual design and animation
|   |-- script.txt              narration for the original video
|   `-- music.mp3               optional; replaces the built-in beat
|-- scr/
|   |-- auto.py                 run this: topic, fact check, review
|   `-- make_video.py           voice, music, frames, thumbnail, export
|-- drafts/
|   `-- date-time-topic/
|       |-- content.json    script, sources and fact-check results
|       `-- video.mp4, thumbnail.jpg, caption.txt (with source links)
`-- build/                temporary files


RENDERING PROCESS, STEP BY STEP
-------------------------------
  python scr/auto.py
     |
     v
  auto.py        checks FFmpeg, packages, design file and API key
     |           asks for a topic (or suggests five)
     v
  Groq AI        writes seven scenes            -> content.json
     |
     v
  Groq AI        checks facts and wording       -> may rewrite weak lines
     |
     v
  Gemini AI      second opinion (optional)      -> content.json
     |
     v
  You            read, edit if needed, press Enter
     |
     v
  make_video.py  reads content.json
     |
     +-> Edge TTS    one voice clip per scene   -> build/voice_cache/
     +-> FFmpeg      trims silence, sets the timing and captions
     +-> Python      writes an original beat    -> build/beat.wav
     +-> FFmpeg      mixes voice and beat       -> build/audio.wav
     +-> Browser     opens the HTML design and fills in the words
     |               saves the title card       -> thumbnail.jpg
     |               captures 30 frames a second
     +-> FFmpeg      joins frames and audio     -> video.mp4
     |
     v
  auto.py        writes caption.txt and adds a row to topics.csv
     |
     v
  You            watch the video, then upload it by hand


4. HOW TO RUN IT
----------------
Needs: Python, FFmpeg, Microsoft Edge or Chrome, internet, a Groq API key.

Set up once:
  winget install Gyan.FFmpeg
  python -m pip install edge-tts playwright
  Create a file named .env in the main folder containing:
  GROQ_API_KEY=your-key-here
  GEMINI_API_KEY=your-key-here        (optional second checker)

Make a video (from the main folder):
  python scr/auto.py

  a. Type a topic, or press Enter to get five ideas.
  b. Checking runs by itself. Read the script, the issues and the numbers.
  c. Choose:  Enter = make the video    f = AI fixes layout problems
              c = check again           r = reload after editing
              q = quit
  d. Watch the video, then upload it with the thumbnail and caption.

Open a saved draft again:
  python scr/auto.py drafts/FOLDER-NAME

Remake the original video:
  python scr/make_video.py


5. LIMITS AND JUDGMENT CALLS
----------------------------
- Sources are short extracts (Wikipedia introductions or Tavily snippets).
  The AI checkers compare claims with them but can still be wrong or miss
  errors. Open the sources for anything doubtful.
- Without a Gemini key, or if Gemini is busy, the video still works.
- On Gemini's free tier, Google may use what is sent to improve its products.
- Editing content.json triggers a new check; your wording is not rewritten.
- Check every number and year yourself before posting.
- Caption timing is estimated from text length, so it can drift slightly.
- Free services can be rate-limited or fail for a while.
- Edge TTS is an unofficial interface; check its terms before earning money.
- One video per run, so each one gets reviewed.
- No automatic upload: a wrong claim should not go public unseen.


6. WEB APP AND SOURCES
----------------------
Set up once:    python -m pip install -r requirements.txt
Start the app:  python -m streamlit run scr/app.py    (from the main folder)
Stop it:        Ctrl+C in the terminal. The old command (python scr/auto.py)
                still works.

scr/app.py       the web page: topic, script editing, fact check, video
scr/research.py  finds source text before the script is written
.streamlit/      app settings; the page opens only on this computer

History topics use Wikipedia (no key). Psychology, health and recent topics use
Tavily. If the first finds nothing, the other is tried. Without a Tavily key,
everything uses Wikipedia. Optional line in .env:
  TAVILY_API_KEY=your-key-here
Sources are kept in content.json, and the links are written into caption.txt.


7. VISUALS AND HOOKS
--------------------
scr/visuals.py holds the contour-line background, entrances and graphics.
Background: in scr/make_video.py set BACKGROUND to "moving", "still" or "off".
Graphic (under the card in scene 4): swatches (colour names), steps or route.
It is an illustration, never a data chart. Change or remove it in the app under
"Edit the script", then check the facts again.
Hooks: scene 1 is at most 9 words; scene 2 adds something new.
If a video fails in the app, the full error is in build/last_error.txt.


8. SOURCES AND "MY TAKE"
------------------------
- With sources, the writer is told to stay close to their words.
- A claim passes only if the checker quotes words that the code then finds in
  a source. A matching quote can still be read wrongly, so read flagged lines.
- The video shows the site names; caption.txt has the full links.
- "My take" is optional, written or approved by the creator, shown as an
  opinion, and best left out on sensitive topics.
