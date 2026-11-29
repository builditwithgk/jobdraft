# Security

## Reporting

Please use GitHub's **Report a vulnerability** button (Security tab) rather than a
public issue. Do not include real keys, passwords or personal data.

## What jobdraft protects against

- Other websites reaching the local app (host name allow-list, origin check, form token).
- Pasted job text trying to instruct the model: it is marked as data, the model has no
  tools, and its reply is validated. This lowers the risk; it does not remove it, so read
  every letter before sending it.
- Unwanted access in server mode: a password is required whenever the app listens beyond
  the local machine, with limited sign-in attempts.
- Keys going to the wrong place: one key per provider, removed when the address changes.

## What it does not protect against

- Other programs or users on the same computer. In local mode there is no password.
- Secrets at rest: `secrets.json` is a plain-text file.
- A Gmail app password has full mailbox access. jobdraft only adds drafts, but anyone who
  obtains the password can do more. Revoke it if in doubt.
- Plain HTTP on a public address. Use an SSH tunnel or your own HTTPS proxy.
