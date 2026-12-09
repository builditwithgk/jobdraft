# Changelog

## 0.1.3 (2026-12-09)

- **New look:** a dark theme, a sidebar with icons on computers and a bottom tab bar on phones, a score ring and coloured bars on each job, cards in the job list, and a drag-and-drop box for screenshots.
- **Settings are tabs,** one section at a time, with back and next links. Settings open on the first step still to do, and a save brings you back to the same tab.
- **Clearer Preferences:** each field now says what it is for and what it changes in the score, and each place list shows its score (preferred 100, acceptable 55, excluded 0).
- **Phones:** every page fits a phone screen, with finger-sized buttons and no sideways scrolling.
- **Docs:** a provider comparison, a cost section with prices and a worked example, and a step-by-step Modal guide with budget and stop instructions. The Modal setup is labelled advanced and untested.
- **Fixes:** the in-app guide links for Ollama and Modal pointed at missing headings; browsers could keep old styles or scripts after an upgrade (they now always recheck); secondary link buttons looked like main buttons; very faint text was hard to read; Settings opened scrolled halfway down on a phone.
- `jobdraft uninstall --delete-data` and Settings > Delete all data also remove the data folder when it is left empty (from 0.1.2).

## 0.1.2 (2026-12-02)

- `jobdraft uninstall --delete-data` and Settings > Delete all data now also remove the data folder when nothing else is in it.

## 0.1.1 (2026-12-02)

- Step-by-step setup guide for OpenAI, DeepSeek, Gmail app passwords, Ollama and Modal (`docs/SETUP-KEYS.md`), linked from Settings.
- A notice about costs, keys, privacy, AI mistakes and provider terms. It must be accepted once before a key or password can be saved or any model is called.
- README: "Everyday use" (start and stop on a computer and on a server) and "Your responsibility".
- The installers now say how to start and stop jobdraft, and the server installer prints the service and password commands.
- Removed an unverified claim about where DeepSeek processes data; the app now tells people to check its privacy policy.

## 0.1.0 (2026-11-29)

First version: paste a job (text or screenshot), score it, build a letter from approved
facts, and save it to Gmail Drafts, download it or copy it. Browser setup, sample-data
demo, server mode, export and delete, install scripts, Docker image.
