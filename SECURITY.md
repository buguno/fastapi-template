# Security policy

## Supported versions

This repository is a template, not a released package. Only the latest commit on `master` receives security fixes.

A project that was created from the template does not receive them automatically: when a fix lands here, apply it to your own repository by hand.

## Reporting a vulnerability

**Do not open a public issue or pull request for a security problem.**

Use GitHub's private reporting instead: open the **Security** tab of this repository and choose **Report a vulnerability**. Only the maintainer can read the report.

A useful report has:

- what is affected: the file or endpoint, and the commit you tested;
- the steps to reproduce it, with the smallest request or input that shows the problem;
- the impact: what an attacker gains, and what they need first (an account, a stolen token, network access);
- a suggested fix, if you have one.

## What to expect

- An acknowledgement within **7 days**.
- An assessment and, if the report is valid, a fix on `master`, with a note in the pull request that closes it.
- Credit in that note if you want it. Say so in the report.

This is a project run by one person, so these are goals and not a service-level agreement. There is no bug bounty.

## Scope

In scope: the code in this repository, including the API under `app/`, the migrations, the `Dockerfile` and the CI workflow.

Out of scope:

- **The placeholder values in `.env.example`** (`change-me...`, the database password in `compose.yaml`). They are public on purpose; the application refuses the `change-me` placeholders when `ENVIRONMENT=production`.
- **Limits that the README already lists as trade-offs.** Among them: signup tells the caller whether a username or email is taken (closing it needs email confirmation), refresh tokens are not rotated and reuse is not detected, and the rate-limit counters live in one process unless you configure Redis. A report that shows a way to make one of these worse than documented is welcome.
- Vulnerabilities in a dependency with no path from this code to the affected function. Report those to the dependency.
- Findings that need access the attacker already has: control of the server, the `.env` file or the database.
- Denial of service by sending a large volume of traffic, and social engineering.

Please test only against your own copy of the template. Do not probe servers that you do not own.

## Disclosure

Please keep the details private until a fix is available on `master`. After that, you are free to write about it.

## If you use this template

Replace this file with your own policy before you publish a project built from it. Otherwise, reports about your application are directed at this repository's maintainer, who cannot fix them. Keep the private reporting switch on in your repository (Settings, Code security) so that the **Report a vulnerability** button works.
