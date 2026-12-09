# Setting up keys and passwords

jobdraft needs **an AI provider** (OpenAI, DeepSeek, Modal or Ollama) and, if you want drafts saved to Gmail, **a Gmail app password**. You create these yourself, in your own accounts. Pick one AI provider; you do not need all of them.

> **Read this first.**
> - You use your own accounts under each company's terms. jobdraft is **not affiliated with, endorsed by or sponsored by** OpenAI, DeepSeek, Google, Modal or Ollama.
> - **You pay your provider directly.** jobdraft cannot limit what you spend. Add only a small amount of credit at first, and watch your balance.
> - Keys and passwords are secrets. Never paste them into chat, email, screenshots, issues or code. If one leaks, delete it at the provider and make a new one.
> - These steps were checked against the providers' own pages on 2 and 9 December 2026. Websites change. If a page looks different, follow what the provider's page says and trust it over this guide.

Enter every key and password only in jobdraft's **Settings** page.

## Which one should I pick?

**If you are unsure, start with OpenAI or DeepSeek.**

| | OpenAI | DeepSeek | Ollama | Modal |
|---|---|---|---|---|
| **Easiest?** | Yes | Yes | Medium | **No, advanced** |
| **Cost** | A tenth of a cent per job or so | A tenth to a quarter of a cent | Free | Billed by GPU time |
| **Your data** | Sent to OpenAI | Sent to DeepSeek, a company based in China | Stays on your computer | Sent to the server you run in your Modal account |
| **Needs** | Card, at least $5 credit | Account and a top-up | A computer that can run a model | Card, 32 GB download, several steps |
| **Tested with real accounts** | Tried by hand | Not yet | Not yet | **Not yet** |

## What it costs

One job sends roughly 4,200 tokens and gets back roughly 1,150 (an estimate from the app's own prompts; it varies with the length of the post and your resume).

| Provider | Price per million tokens (input / output) | One job, about | 100 jobs, about |
|---|---|---|---|
| OpenAI `gpt-6-luna` | $0.10 / $0.50 | $0.001 | $0.10 |
| DeepSeek `deepseek-flash`, off-peak | $0.15 / $0.60 | $0.0013 | $0.13 |
| DeepSeek `deepseek-flash`, peak hours | $0.30 / $1.20 | $0.0026 | $0.26 |

These come from the providers' own pricing pages and change. Reasoning models can use extra tokens, and a screenshot adds a request. **Look at the first few jobs:** each job page shows the tokens used and an estimated cost. You pay the provider, not jobdraft, and jobdraft cannot stop you spending, so set a budget or keep your credit small.

## OpenAI

1. Sign in at <https://platform.openai.com/>.
2. Add credit so requests work: open <https://platform.openai.com/account/billing>, choose **Add payment details**, and complete the payment step. The first purchase is at least **$5**.
3. Look at **auto-reload**. It may be on by default while you set up billing. **Turn it off** if you do not want automatic purchases, or set a small monthly limit for it.
4. Open <https://platform.openai.com/api-keys> and create a new secret key.
5. **Copy it right away.** OpenAI shows a full key only once. If you lose it, delete it and create another.
6. In jobdraft: **Settings → 1. AI model**, Provider **OpenAI**, paste the key, press **Save and test**. You should see `Connected to …`.

Good to know:
- Credit is spent as you use it; credit expires after a year and is generally not refundable.
- OpenAI says not to rely on the balance as an instant cut-off, so use may briefly go past it.
- If requests start failing with `credit_balance_exhausted`, add credit at the billing page.
- Each job uses a few thousand tokens. The job page shows the tokens used and an estimate. Prices change; check OpenAI's pricing page.

## DeepSeek

1. Sign in at <https://platform.deepseek.com/>.
2. Open the API keys page, <https://platform.deepseek.com/api_keys>, and create a key. (DeepSeek's website could not be read when this guide was written, so the button names may differ.)
3. Add balance on the top-up page, <https://platform.deepseek.com/top_up>. A `402 Insufficient Balance` error means the balance has run out; `401` means the key is wrong; `429` means too many requests.
4. In jobdraft: **Settings → 1. AI model**, Provider **DeepSeek**, paste the key, **Save and test**.

Good to know:
- Billing is by tokens. DeepSeek's prices differ at peak and off-peak hours and can change; see <https://api-docs.deepseek.com/quick_start/pricing>.
- DeepSeek is a company based in China. **Read its privacy policy to see where your resume and job text are processed** before you send them.

## Gmail app password

This is optional. Without it you can still download the letter as an email file or copy it. jobdraft uses the password only to sign in, find your Drafts folder and add a draft. It never reads or sends mail.

> **An app password gives full access to your mailbox.** Treat it like your Google password. You can remove it at any time (step 6).

1. Your Google Account needs **2-Step Verification** turned on: Google Account → **Security** → **2-Step Verification**.
2. Open <https://myaccount.google.com/apppasswords> and sign in if asked.
3. Create an app password and give it a name you will recognise, such as `jobdraft`.
4. Google shows a **16-character password**. Copy it right away. If you lose it, remove it and create another.
5. In jobdraft: **Settings → 5. Gmail**, enter your Gmail address and the password (spaces do not matter), press **Save and test**. You should see `Signed in. Drafts will go to …`.
6. **To remove access:** go back to the same app passwords page and remove it. Changing your Google password also removes all app passwords.

Good to know:
- Google says app passwords are not recommended and are unnecessary in most cases; jobdraft uses one because it has no other way to add a draft.
- **You may not see the option** if 2-Step Verification is set up only with security keys, if the account belongs to work, school or another organisation, or if it uses Google's Advanced Protection. In that case use the email file or the copy button.
- If sign-in is refused: check that you used the app password and not your normal password, and that your account still offers IMAP access.

## Ollama (free, runs on your own computer)

1. Install Ollama from <https://ollama.com/download>.
2. Choose a model from <https://ollama.com/library> and download it: `ollama pull MODELNAME`.
3. In jobdraft: **Settings → 1. AI model**, Provider **Ollama**, put the model name in **Model name**, press **Save and test**. No key is needed.

Good to know:
- Nothing leaves your computer. Quality and speed depend on the model and your hardware; small models often write weaker letters or fail to return the format jobdraft needs. Try a larger one if you see errors.
- Screenshots of jobs need a model that can read images.

## Modal (your own model server)

> **Advanced, and not yet tested against a real Modal account.** Choose OpenAI or DeepSeek unless you specifically want your own model server. If a step here does not match what you see, stop and follow Modal's own pages.

jobdraft can publish a vision-capable model on a rented GPU in **your own** Modal account and use it. Your job text goes to that server rather than to an AI company, and you pay Modal for the server time.

**What it costs**
- Modal's pricing page lists an L40S GPU at about **$2 an hour** (it changes; check <https://modal.com/pricing>). It is billed by the second **while the server runs**, including its start-up and the 3 minutes it stays on after the last request. When it has scaled to zero, nothing is charged for compute.
- Starting the server can take **several minutes**, and that time is billed. A 15-minute session at $2 an hour is about $0.50.
- Modal's free plan includes some credit each month, but **a payment method must be on file to use Modal**. Anything beyond the credit is charged.
- The model is stored in a Modal Volume. Modal's pricing page lists volume storage as free up to 1 TiB a month.

**Steps**
1. Create an account at <https://modal.com/> and add a payment method.
2. **Set a budget first.** Go to <https://modal.com/settings/usage> (Usage & Billing) and set a monthly workspace budget and, if you like, a spend limit. Only workspace owners and managers can. Modal's pages describe these caps but not email alerts, so treat the cap as your safety net.
3. On **your own computer** (not inside Docker), run `jobdraft modal setup`. It prints the cost notice and waits for you to type `yes`.
4. It then runs four Modal steps in turn. Follow what Modal shows you on screen for the sign-in:
   1. Sign in to Modal.
   2. Store a new random server key in a Modal secret named `jobdraft-llm-key`.
   3. Download the model, about **32 GB**. This is done once and can take a long time.
   4. Publish the server, an app named `jobdraft-llm`.
5. When it finishes, jobdraft is switched to Modal and the address and key are saved. In **Settings → 1. AI model** press **Save and test**. The first request after a quiet spell waits for the server to start, for up to 15 minutes.

**To stop paying**
- Stop the server: `modal app stop jobdraft-llm` (this stops the app and ends its running containers). `modal app list` shows what is deployed.
- To remove the stored model as well: `modal volume delete huggingface-cache` and `modal volume delete vllm-cache`, and delete the secret `jobdraft-llm-key` in your Modal dashboard. **Be careful:** if you use those volume names for another project of yours, deleting them breaks it.

## If something goes wrong

| You see | Likely cause |
|---|---|
| `Check the API key` | Wrong or deleted key, or a key for a different provider |
| `limiting requests or the account has no credit` | No balance left, or too many requests |
| `Sign-in was refused` (Gmail) | Normal password used, 2-Step Verification off, or the account type does not allow app passwords |
| `The model server answered HTTP 404` | Wrong model name or server address |

When asking for help, copy the message but **remove any key or password**.
