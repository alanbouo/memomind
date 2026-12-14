# Security policy

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private reporting
("Security" tab, then "Report a vulnerability") on this repository, or write through the contact page at
[alanbouo.com/contact](https://alanbouo.com/contact).

Include what you found, how to reproduce it, and what it exposes. You will get an answer, but this is a
small project maintained by one person: there is no guaranteed response time and no bug bounty.

## Scope

The API in `api/`, the web app in `frontend/`, the mobile app in `mobile/`, and the transcription server in `stt_server/`.
Out of scope: third-party services (Anthropic, AssemblyAI, Resend, Google, Apple) and findings that need a modified client or a stolen device.

## Secrets

No secret belongs in this repository. If you find one, report it the same way.
