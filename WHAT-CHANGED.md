# What changed (in plain words)

This explains the "convergence" update to Entor Studio's code review.
It's all on the git branch `feature/convergence`.

---

## 1. The reviewers now talk to each other

**Before:** three AI reviewers (Debugger, Optimizer, Mentor) each wrote a few
paragraphs on their own, and a short summary appeared at the bottom.

**Now:** a review happens in three steps.

1. **Find problems.** Each reviewer lists the problems it sees. Every problem
   has:
   - what's wrong
   - which line it's on
   - how serious it is: **low**, **medium** or **high**
   - how sure the reviewer is (for example "90% sure")
   - how to fix it
2. **Debate.** Each reviewer reads the other two's lists and, for each
   problem, says one of:
   - **Agree**: "yes, that's right"
   - **Challenge**: "I don't think so, because…"
   - **New point**: "you both missed this"
3. **Verdict.** A fourth AI called **Nexus** reads everything and decides:
   - what to fix first, as a numbered list
   - where the reviewers disagree, with both sides shown
   - what everyone agreed on

## 2. The review on screen is easier to read

- **The verdict is at the top.** The first thing you see is "Fix these, in
  order", with step 1 highlighted.
- **Each problem is a card**, coloured by how serious it is:
  - 🟢 green = low
  - 🟡 yellow = medium
  - 🔴 red = high
- **Disagreements get their own box**, with **For** and **Against** side by
  side.
- **The debate stays short.** Challenges and new points are shown in full.
  The many "I agree" replies fold into one line you can click to open.
- **No confusing codes.** You see "Raised by Debugger, Mentor" instead of
  internal codes like `D2, M1`.

## 3. The page looks less plain

- A soft coloured glow and a faint grid in the background.
- A colourful gradient on the main headings.
- Brighter, gradient buttons that lift slightly when you hover over them.
- Each reviewer has its own colour, shown as a stripe across the top of its
  card:
  - Debugger: coral/pink
  - Optimizer: blue
  - Mentor: green
- The Nexus verdict has a glowing gradient border, so it stands out.
- Results slide in gently. "Analyzing…" pulses while the review runs.
- If your computer is set to reduce motion, the animations turn off.

## 4. If something goes wrong, it doesn't break

- If one reviewer's AI answer is broken or missing, that reviewer falls back
  to Entor's built-in checks. The others carry on.
- If the debate or Nexus fails, Entor builds the verdict itself, by counting
  agrees and challenges.
- With no API key at all, Entor still works using only the built-in checks.

## 5. Safety

- **AI text can't run code on the page.** Everything the AI writes is shown
  as plain text, so the page never treats it as code. This was tested by
  putting fake code in AI answers: it showed up as harmless text.
- **These were not touched:**
  - running your code
  - the security settings
  - how your `.env` file (your secret keys) is handled
- Your `.env` file is still **not** uploaded to GitHub.

## 6. Things to know

- **Cost and speed.** Each review now uses about **7 AI requests** instead
  of 4. On Gemini's free tier, you reach the daily limit sooner. A review
  took about 8 seconds in testing.
- **Time limit.** Each AI request gives up after 35 seconds, so a whole
  review never takes longer than the hosting time limit (120 seconds).
- **Disagreements aren't guaranteed.** If the code has obvious bugs, the
  reviewers usually all agree. Code with a judgement call (for example
  "fast vs. easy to read") is more likely to show a disagreement.
- **Hosting on Render with Gemini?** The hosting settings file
  (`render.yaml`) only lists the OpenAI key. Add `GEMINI_API_KEY` there
  yourself.

## 7. Files that changed

| File | What changed |
|---|---|
| `app.py` | The three-step review: find problems, debate, verdict |
| `static/app.js` | Shows the cards, debate and verdict on the page |
| `static/index.html` | Added spaces on the page for the verdict and debate |
| `static/style.css` | The new colours, cards and animations |
| `tests/test_entor.py` | New automatic checks for the review; also stopped the tests from accidentally calling the real AI |
| `WHAT-CHANGED.md` | This file |

## How to try it

1. Open a terminal in the project folder and run `python app.py`.
2. Open http://127.0.0.1:8000 in your browser.
3. Paste some code, click **▶ Run code**, then click **✧ Review with agents**.
