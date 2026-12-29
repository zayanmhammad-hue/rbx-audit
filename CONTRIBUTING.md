# Contributing to rbx-audit

Thanks for helping. Small, focused changes are easiest to review.

## Setup

No dependencies — you just need Python 3.10+.

```bash
git clone https://github.com/zayanmhammad-hue/rbx-audit
cd rbx-audit
python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m rbx_audit examples/sample.rbxmx
```

## Guidelines

- Keep it dependency-free and read-only: the auditor must never modify the
  file it inspects.
- Every new check needs a test with a small inline `.rbxmx` sample.
- Findings should say what is wrong **and** what to do about it, in plain
  language a new Roblox developer can act on.
- Be honest about approximations (for example rotated-part bounds) in both
  code comments and user-facing text.

## Reporting a bug

Open an issue with the smallest `.rbxmx` file that reproduces it, the command
you ran, and the output you got versus what you expected.
