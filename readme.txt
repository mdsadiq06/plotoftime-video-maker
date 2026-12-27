PLOTOFTIME - AUTOMATED SHORT VIDEO MAKER
=========================================
Type a topic and get a vertical video (1080x1920), a thumbnail and a caption
about psychology or history. A person approves every script, and uploading
is done by hand. Built with AI assistance.
 
 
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
|-- .env                  private API key (never share or upload)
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
|       |-- topic.txt, content.json, factcheck.txt
|       `-- video.mp4, thumbnail.jpg, caption.txt
`-- build/                temporary files
 
 
RENDERING PROCESS, STEP BY STEP
-------------------------------
  python scr/auto.py
     |
     v
  auto.py        checks FFmpeg, packages, design file and API key
     |           asks for a topic (or suggests five)
     v
  Groq AI        writes seven scenes            -> content.json, topic.txt
     |
     v
  Groq AI        second request checks facts    -> factcheck.txt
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
 
Make a video (from the main folder):
  python scr/auto.py
 
  a. Type a topic, or press Enter to get five ideas.
  b. Read the script and the FACT CHECK notes.
  c. Choose:  Enter = make the video    f = AI fixes layout problems
              c = fact check again      r = reload after editing
              q = quit
  d. Watch the video, then upload it with the thumbnail and caption.
 
Open a saved draft again:
  python scr/auto.py drafts/FOLDER-NAME
 
Remake the original video:
  python scr/make_video.py
 
 
5. LIMITS AND JUDGMENT CALLS
----------------------------
- The fact check is a surface check. It is the same AI model in a new
  request, with no web search, so it can miss errors. Doubtful claims
  should be looked up or removed.
- After editing content.json by hand, type c to check it again.
- Check every number and year yourself before posting.
- Caption timing is estimated from text length, so it can drift slightly.
- Free services can be rate-limited or fail for a while.
- Edge TTS is an unofficial interface; check its terms before earning money.
- One video per run, so each one gets reviewed.
- No automatic upload: a wrong claim should not go public unseen.
 