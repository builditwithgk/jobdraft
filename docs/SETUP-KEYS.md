# Setting up keys and passwords

jobdraft needs **an AI provider** (OpenAI, DeepSeek, Modal or Ollama) and, if you want drafts saved to Gmail, **a Gmail app password**. You create these yourself, in your own accounts. Pick one AI provider; you do not need all of them.

> **Read this first.**
> - You use your own accounts under each company's terms. jobdraft is **not affiliated with, endorsed by or sponsored by** OpenAI, DeepSeek, Google, Modal or Ollama.
> - **You pay your provider directly.** jobdraft cannot limit what you spend. Add only a small amount of credit at first, and watch your balance.
> - Keys and passwords are secrets. Never paste them into chat, email, screenshots, issues or code. If one leaks, delete it at the provider and make a new one.
> - These steps were checked against the providers' own help pages on 2 December 2026. Websites change. If a page looks different, follow what the provider's page says and trust it over this guide.

Enter every key and password only in jobdraft's **Settings** page.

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

Run `jobdraft modal setup` and read what it prints first. Modal includes some free credit each month, **needs a payment card, and charges for use beyond the credit**. Set a budget in your Modal account before you start. The first run downloads about 32 GB into your Modal account.

## If something goes wrong

| You see | Likely cause |
|---|---|
| `Check the API key` | Wrong or deleted key, or a key for a different provider |
| `limiting requests or the account has no credit` | No balance left, or too many requests |
| `Sign-in was refused` (Gmail) | Normal password used, 2-Step Verification off, or the account type does not allow app passwords |
| `The model server answered HTTP 404` | Wrong model name or server address |

When asking for help, copy the message but **remove any key or password**.
