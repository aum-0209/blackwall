# Entor Studio

A working, local-first prototype of a programming mentor with Python and Java execution, an editable browser workspace, stdin, expected-output comparison, and three independently prompted review roles (Debugger, Optimizer, Mentor). Without an OpenAI API key, a transparent rule-based reviewer is available; it is not AI. With a key, three concurrent API calls plus a synthesis call provide independent reviews and a consensus summary. This is not a full multi-round agent debate yet.

## 1. Windows setup (no Node.js, npm, or frontend build required)

Install these from their official sites if not already installed:

- Python 3.11 or newer: https://www.python.org/downloads/ — select **Add Python to PATH** on Windows if offered.
- JDK 17 or 21 (not just a JRE): https://adoptium.net/ — enable PATH if offered.
- VS Code (optional, recommended for changing code): https://code.visualstudio.com/
- Git (only needed for GitHub/deployment): https://git-scm.com/downloads

Extract the ZIP fully. Open the `entor-studio` folder in VS Code, then Terminal > New Terminal (PowerShell). Verify:

```powershell
python --version
java -version
javac -version
```

Run:

```powershell
python app.py
```

If `python` is not recognized but the Windows Python launcher is installed, try `py -3 app.py`. Alternatively double-click `start-windows.bat`. Open http://127.0.0.1:8000 in a browser. Leave the terminal running; Ctrl+C stops it. If port 8000 is occupied, run `$env:PORT='8001'; python app.py` and open http://127.0.0.1:8001.

The sample calculates 15 from `1 4 2 8`. Run it in Python, switch to Java, and run it again. Edit the expected output to see a failing test. Click Review with agents for a static review by default. Java submissions must use `public class Main` with `public static void main(String[] args)` and no package declaration. Python uses the local interpreter and standard library; arbitrary third-party packages are not installed automatically. The console accepts all stdin before launch, not interactive prompts during execution.

**Security:** local mode directly executes trusted code with your user permissions. It is NOT a sandbox. Never run code you do not trust, expose the local server using tunnels/port forwarding, or deploy local mode publicly. The localhost launcher is deliberately bound to 127.0.0.1. The hosted WSGI entrypoint disables local mode even if it is mistakenly selected.

### Explain my error

When a run fails to compile, crashes, times out, or prints something other than the expected output, an **Explain error** button appears under the console. Clicking it shows:

- the error type and what happened, in plain words
- the line to look at, marked in the editor gutter and shown as a tag like `L8`
- why it happened in this code
- a hint toward the fix; it nudges you rather than writing the corrected code
- the programming concept involved, such as `Reading input` or `Indexing`
- whether the explanation came from `Rules` or `AI`

The button is hidden again when you edit the code or the expected output, because the explanation no longer matches what you are looking at. Run the program again to get a fresh one.

Without an API key, the explanation comes from built-in rules, not AI. They read Python tracebacks, `javac` errors and Java exceptions, and cover common cases such as `EOFError` (the program read more input than the Standard input box holds), `ValueError` from `int()`, `IndexError`, `NullPointerException`, `NoSuchElementException` from `Scanner`, a missing `;` and `cannot find symbol`. They also explain timeouts, and output that differs only in spacing, capitalization or number format (`15.0` instead of `15`). With an API key, one AI request rewrites the explanation for your specific code, and the rules are used if that request fails. Nothing is sent until you click the button.

To try it, use these inputs:

| Language | Code (short version) | Standard input / expected | Expected explanation |
|---|---|---|---|
| Python | `a = input()` then `b = input()` on the next line | Input `5` | Input ran out, on line 2 |
| Python | `n = int(input())` | Input `1 4 2 8` | `int()` got text that is not a whole number, line 1 |
| Python | `print(nums[3])` with `nums = [1, 2, 3]` | None | Index past the end, line 2 |
| Python | `print(15.0)` | Expected `15` | Numbers right, formatted differently |
| Java | `int x = 5` with no semicolon | None | Missing semicolon, line 3 |
| Java | Two `sc.nextInt()` calls, only one number of input | Input `5` | `Scanner` ran out of input |
| Java | `System.out.println(s.length())` with `s` set to `null` | None | Null object, on that line |

A correct program with matching expected output does not show the button.

## 2. Optional: enable actual AI agents

Create an API key in an OpenAI API account: https://platform.openai.com/api-keys . API billing is separate from a ChatGPT subscription. Copy the example settings:

```powershell
Copy-Item .env.example .env
```

Open `.env` in VS Code and fill `OPENAI_API_KEY` with your key, keeping `RUNNER_MODE=local`. Restart Entor. The interface should show AI reviews configured. Each review can make up to four paid requests (three specialist reviews, one synthesis). Each **Explain error** click makes one. The default model is configurable in `OPENAI_MODEL`; use a model available to your API account. Failed AI requests fall back to marked rule-based feedback. Source code and last-run data are sent to OpenAI when AI is configured; do not submit confidential code unless authorized. Never commit `.env` or expose API keys in frontend files.

## 3. Deploy via GitHub + Render

Use a managed remote execution service for public code execution. This prototype uses the Judge0 CE-compatible API, not subprocesses on Render. Obtain a hosted Judge0 endpoint with sandboxing and the terms/quota suitable for your usage. See https://judge0.com/ and its API documentation at https://ce.judge0.com/ (documentation, not a guaranteed free runner). If using a marketplace provider, use the exact base URL, key and host shown in its dashboard. Some providers require a paid plan or authentication. Confirm supported language IDs using the provider's `/languages` endpoint. Common Judge0 CE IDs are 71 (Python 3) and 62 (Java); change them if the provider differs.

1. Create a new empty GitHub repository called `entor-studio` at https://github.com/new . Do not pre-create a README if using these commands. In the extracted project folder, run:

```powershell
git init
git add .
git commit -m "Initial Entor Studio prototype"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/entor-studio.git
git push -u origin main
```

If Git requests identity, set `git config --global user.name "Your Name"` and `git config --global user.email "your-email@example.com"` first. Replace the GitHub URL with your repository URL. Sign in as requested by Git.

2. Sign in at https://render.com/ and create a Web Service from the GitHub repo. A `render.yaml` blueprint is included; you may instead create a Web Service manually using the following settings (dashboard labels can change):

| Setting | Value |
|---|---|
| Runtime | Python |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120 app:application` |
| Health check | `/health` |

3. In the service's environment variables, configure:

| Variable | Value |
|---|---|
| `RUNNER_MODE` | `judge0` |
| `JUDGE0_URL` | Your provider's base API URL (without `/submissions`) |
| `JUDGE0_API_KEY` | Provider API key, if required |
| `JUDGE0_KEY_HEADER` | Defaults to `X-RapidAPI-Key`; use `X-Auth-Token` or other header if your provider specifies it |
| `JUDGE0_HOST` | Marketplace host header, if required; otherwise omit |
| `JUDGE0_PYTHON_ID` | `71`, or provider-specific ID |
| `JUDGE0_JAVA_ID` | `62`, or provider-specific ID |
| `OPENAI_API_KEY` | Optional for live AI |
| `OPENAI_MODEL` | Optional, default `gpt-4o-mini` |
| `ENTOR_ACCESS_CODE` | Strong random code to restrict the API to invited testers |

4. Deploy, inspect the build/service logs, and open the assigned Render URL. Enter your access code when the site prompts. Test both sample languages, a failing test, and a review. The frontend and static review can work without a Judge0 account, but hosted execution cannot. The OpenAI key is optional. Source code and stdin are sent to the remote execution provider if configured. Never put provider keys in GitHub or the browser.

This is a private demo, not a hardened multi-user production system. Before opening it to the public, add per-user authentication, rate limiting, request quotas, abuse monitoring, isolated execution, and privacy/retention controls. The access code is only a simple shared demo gate. Hosting plans, availability, quotas, provider language IDs and UI may change; check current provider settings.

## 4. Project structure

```
entor-studio/
  app.py              Python WSGI backend and execution/review services
  static/
    index.html        responsive workspace UI
    style.css         design system and mobile layout
    app.js            editor, local storage, API calls and test state
  tests/test_entor.py  backend unit and mocked provider tests
  render.yaml         optional Render blueprint
  requirements.txt   Gunicorn for hosted WSGI
  .env.example       example environment variables (no secrets)
  .gitignore          protects local secrets and caches
  start-windows.bat   local launcher
```

Run automated backend tests (from the project folder):

```powershell
python -m unittest discover -s tests -v
```

## 5. What is and isn't implemented

- Real local Python/Java execution, compile/runtime diagnostics, timeout, one configurable expected-output test, editor drafts saved in browser local storage, and responsive UI.
- Explain error for failed runs: rule-based parsing of Python tracebacks, `javac` errors and Java exceptions, plus wrong-output checks, with an optional single AI explanation.
- Independent AI roles and synthesis if an API key is configured; otherwise limited static checks. The role design is not yet a multi-turn debate protocol.
- No sign-up, database, progress dashboard, multiple saved test cases, syntax highlighting, interactive debugger, or autonomous code changes. These are good next milestones for a college project.
- Remote execution and AI require external accounts and were not live-tested in the offline build environment. Deployment configuration is provided; no public deployment has been created.
