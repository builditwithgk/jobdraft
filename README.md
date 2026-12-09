# jobdraft

**Paste a job. Get an honest draft in Gmail. You press Send.**

Job posts keep arriving in WhatsApp groups and on social media, as text or as screenshots. Reading each one, working out if it suits you, then writing the mail: it's not easy, and it eats up time when you apply to many jobs.

With jobdraft you copy the post (or the screenshot) and paste it in. It checks how well you fit. It then writes a short email from the points you have set about yourself, and saves it as a Gmail draft with your resume attached. You read it and press Send.

It is a small app that runs on your own laptop or server. It is meant for jobs where you apply **by email**; it does not fill in company portals or forms.

- **It never sends anything.** There is no sending code, and a test fails the build if any appears.
- **It never invents your experience.** Your facts are copied into the letter word for word.
- **Your data stays with you.** One folder on your machine. The only outside calls are to the AI provider you choose and, if you set it up, Gmail.

![A scored job and its letter, from the sample-data demo](https://raw.githubusercontent.com/builditwithgk/jobdraft/main/docs/job.png)

## Install

One command. It installs [uv](https://docs.astral.sh/uv/) if needed, which fetches Python if needed, then installs jobdraft.

**Windows** (PowerShell or Command Prompt)

```text
powershell -ExecutionPolicy ByPass -c "irm https://github.com/builditwithgk/jobdraft/releases/latest/download/install.ps1 | iex"
```

**macOS and Linux**

```sh
curl -LsSf https://github.com/builditwithgk/jobdraft/releases/latest/download/install.sh | sh
```

Prefer to read a script before running it? See [install.ps1](install.ps1) and [install.sh](install.sh). If you already have `uv`:

```sh
uv tool install jobdraft
jobdraft
```

Run the install command again to update.

### Try it first, with no key

```sh
jobdraft demo
```

A fictional person, three jobs and saved model replies. No key, no network, nothing real. It uses a temporary folder and cannot touch your data.

## Everyday use

**On a computer, jobdraft runs only while its window is open.**

| | Windows | macOS | Linux |
|---|---|---|---|
| **Start** | **Start menu → jobdraft**, or type `jobdraft` in a terminal | Double-click `jobdraft.command` in the *Applications* folder inside your home folder, or type `jobdraft` in Terminal | **jobdraft** in your application menu, or type `jobdraft` |
| **Stop** | Close the window, or press **Ctrl+C** | Close the window, or **Ctrl+C** | Close the window, or **Ctrl+C** |

Your browser opens by itself at <http://localhost:8420>; you can bookmark it. Your work is saved as you go, so stopping is safe. Starting it again while it is already running just opens the browser.

If another program uses port 8420, start with `jobdraft --port 8430`, or set the `JOBDRAFT_PORT` environment variable once (Windows: `setx JOBDRAFT_PORT 8430`, then open a new window).

**On a server, it runs in the background and starts again after a reboot.** Nothing to start each day.

| | Installed with the script | Installed with Docker |
|---|---|---|
| Status | `systemctl --user status jobdraft` | `docker ps` |
| Stop | `systemctl --user stop jobdraft` | `docker stop jobdraft` |
| Start | `systemctl --user start jobdraft` | `docker start jobdraft` |
| Restart | `systemctl --user restart jobdraft` | `docker restart jobdraft` |
| Turn off for good | `systemctl --user disable --now jobdraft` | `docker rm -f jobdraft` (your data stays in its volume) |
| New password | `~/.local/bin/jobdraft password` | `docker exec jobdraft jobdraft password` |

If you installed as `root`, leave out `--user` in the `systemctl` commands.

## On a VPS

The same macOS/Linux command notices a server without a screen, sets up a background service and prints a password **once**. Then, from your own computer:

```sh
ssh -L 8420:127.0.0.1:8420 you@your-server
```

Open <http://localhost:8420> and sign in. Lost the password? Run `jobdraft password` on the server, which also signs everyone out.

jobdraft listens only on the server itself, so you reach it through that SSH command. If you want it on a public address, put your own HTTPS reverse proxy in front of it and add the name with `jobdraft serve --allow-host jobs.example.com`. Do not expose it over plain HTTP.

### With Docker

```sh
docker run -d --name jobdraft --restart unless-stopped -p 127.0.0.1:8420:8420 -v jobdraft:/data ghcr.io/builditwithgk/jobdraft
docker logs jobdraft    # shows the first password, once
```

Then use the same SSH command as above to reach it. On your own computer, Docker needs no SSH: open <http://localhost:8420> and sign in with the password from the logs.

## Set up (in the browser)

You need an AI provider account and, for Gmail drafts, a Gmail app password. **Follow the [setup guide](docs/SETUP-KEYS.md) for step-by-step instructions.**

| Step | What you do |
|---|---|
| 0. Notice | Read the notice at the top of Settings and tick the box |
| 1. AI model | Choose a provider, paste your key, press **Save and test** |
| 2. Resume | Upload one PDF, Word or text file with selectable text |
| 3. Letter | Press **Suggest facts**, tick and edit the true ones (at least 3), add your closing and signature |
| 4. Preferences | Target role and the places you would work |
| 5. Gmail (optional) | Your address and an app password, then **Save and test** |

Then paste a job on **New job**.

## Your responsibility

jobdraft is a tool. **You are responsible for how you use it.**

- **Your accounts, their terms.** You use your own accounts with OpenAI, DeepSeek, Google, Modal or any other service, under their terms. jobdraft is **not affiliated with, endorsed by or sponsored by** any of them.
- **Costs.** You pay your provider directly. jobdraft cannot limit your spending: add only a little credit and set a budget with your provider.
- **Your information.** Your resume text, the job text and your facts are sent to the AI provider you choose. Check its data policy, and make sure you are allowed to share that information under the rules that apply to you (your employer, the job site, privacy law).
- **Keys and passwords.** Keep them private and remove them if in doubt. A Gmail app password gives full access to your mailbox.
- **The AI can be wrong.** It can make mistakes, including wrong or invented details. Read and correct every letter. You are responsible for everything you send and every application you make.
- **No warranty.** jobdraft is provided as it is, under the [MIT licence](LICENSE), without warranty. It is not career, legal or financial advice.

The app shows this notice before you can enter a key.

## AI providers

Pick one. **Start with OpenAI or DeepSeek**: they are the easiest, and the cheapest to try. Step-by-step instructions for each are in the [setup guide](docs/SETUP-KEYS.md).

| Provider | Best for | Rough cost | Setup |
|---|---|---|---|
| **OpenAI** | Easiest start, good quality. Default model `gpt-6-luna` | About a tenth of a cent per job (see below) | About 10 minutes. Needs a card and at least $5 of credit |
| **DeepSeek** | The cheapest hosted option. Default model `deepseek-flash`. DeepSeek is a company based in China; check its privacy policy | About a tenth to a quarter of a cent per job | About 10 minutes. Needs a top-up |
| **Ollama** | Free, and your data stays on your computer. Results depend on the model and your hardware; small models may write weaker letters. Screenshots need a vision model | Free | About 15 minutes plus the model download |
| **Modal** | **Advanced, and not yet tested against a real account.** Your own model server on a rented GPU | Billed by GPU time, about $2 an hour; see the guide | Long: a 32 GB download and several steps. [Guide](docs/SETUP-KEYS.md#modal-your-own-model-server) |
| **Other** | Any OpenAI-compatible chat completions address | Depends | You enter the address and model |

Each provider has its own saved key. If you change a server address, the key is removed and you enter it again. From Docker, an Ollama on your computer is at `http://host.docker.internal:11434/v1` (on Linux also add `--add-host=host.docker.internal:host-gateway`).

> **What has been tested:** this version has been run against stand-in servers and tried by hand with one real AI provider. Gmail, Modal, Ollama and the other providers have not been run against the live services yet. Please [report](https://github.com/builditwithgk/jobdraft/issues) what you find. Model names and prices change; both are editable.

### What it costs

You pay your AI provider directly, and jobdraft cannot limit your spending: set a budget with your provider.

One job (reading the post, scoring it, writing the letter) sends roughly **4,200 tokens** to the model and gets back roughly **1,150**. That is an estimate from the app's own prompts, and it changes with the length of the job post and of your resume. A screenshot adds one more request.

| Provider | Price per million tokens (input / output) | One job, about | 100 jobs, about |
|---|---|---|---|
| OpenAI `gpt-6-luna` | $0.10 / $0.50 | $0.001 | $0.10 |
| DeepSeek `deepseek-flash`, off-peak | $0.15 / $0.60 | $0.0013 | $0.13 |
| DeepSeek `deepseek-flash`, peak hours | $0.30 / $1.20 | $0.0026 | $0.26 |

Prices were read from the providers' own pages on 9 December 2026 and can change. Reasoning models can use extra tokens, so **check the real numbers**: every job page shows the tokens used and, for known models, an estimated cost. Look at the first few jobs before you rely on these figures.

## How a letter is built

1. Greeting, using the contact's first name when the posting gives one.
2. "I came across your posting for the *role* role." The place you saw it is mentioned only if you say so.
3. One sentence on what the posting asks for, written by the model.
4. One or two of your facts, chosen by fit and copied exactly.
5. Your note, closing, signature and optional P.S.

Code checks the model's sentence: a number or tool found in neither the posting nor your facts is rejected, retried once, then dropped, and you are told. If the posting demands a particular subject line, it is used. If it asks for details such as a notice period, you are reminded; they are never made up.

**Always read the letter before you send it.** The checks catch common mistakes, not all of them.

## The score

The model judges six things; code does the arithmetic. Role type 20%, required skills 30%, preferred skills 10%, experience 15%, location 15%, seniority 10%. Anything the posting does not state is left out rather than counted as zero, and a score based on less than half is labelled. Location comes from your own lists.

## Gmail

Create an [app password](https://myaccount.google.com/apppasswords) (it needs 2-Step Verification); see the [setup guide](docs/SETUP-KEYS.md#gmail-app-password). Company Google Workspace accounts usually cannot use app passwords.

**An app password gives full access to your mailbox.** jobdraft uses it only to sign in, find the Drafts folder, add a draft and sign out. It never opens a folder or reads a message; tests enforce this. You can revoke the password at any time. Without Gmail, download the letter as an email file or copy it. Mail programs differ in whether they open that file as an editable draft.

## Your data

| | |
|---|---|
| Where | `~/.jobdraft` (change with `JOBDRAFT_HOME` or `--home`) |
| Keys and passwords | `secrets.json`, a **plain-text file** (readable only by you on Linux and macOS) |
| Back up | Copy the folder, or `jobdraft export` (leaves keys and passwords out) |
| Delete | **Settings → Delete all data**. Gmail drafts stay in Gmail |
| Sent to the AI provider | Your resume text, the job text and your facts |

## Commands

| Command | Does |
|---|---|
| `jobdraft` | Start and open the browser |
| `jobdraft demo` | Sample data |
| `jobdraft serve` | Run without a browser (`--server` requires a password) |
| `jobdraft doctor` | Check the settings, model and Gmail |
| `jobdraft export` | Save your data to a zip |
| `jobdraft password` | New sign-in password for server mode |
| `jobdraft modal setup` | Publish your own model on Modal |
| `jobdraft uninstall` | Remove the shortcut or service, then `uv tool uninstall jobdraft` |

## What it does not do

By design: no auto-apply, no sending, no reading your mail, no scraping job sites. It does not fill in company portals or application forms, and it does not change your resume. For now: one resume, one person.

## Develop

```sh
git clone https://github.com/builditwithgk/jobdraft
cd jobdraft
uv venv && uv pip install -e ".[dev]"
uv run pytest
uv run ruff check src tests
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE).
