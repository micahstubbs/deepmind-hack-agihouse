#!/usr/bin/env python3
"""Send Karen the full .tmux.conf + beads/bv install quick-start via Resend."""
import json, re, sys, urllib.request, pathlib

key_file = pathlib.Path.home() / "keys/resend/RESEND_API_KEY.md"
m = re.search(r"re_[A-Za-z0-9_]+", key_file.read_text())
if not m:
    sys.exit("No Resend key found")
RESEND_KEY = m.group(0)

tmux_conf = pathlib.Path.home().joinpath(".tmux.conf").read_text()

html = f"""
<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.55;color:#1a1f2b;max-width:680px">
<p>Hi Karen,</p>
<p>As promised, here's (1) my full <code>~/.tmux.conf</code> to copy verbatim, and (2) the beads + bv quick-start so you can work the issue tracker on our repo.</p>

<h3 style="margin:22px 0 6px">1. ~/.tmux.conf (copy the whole block)</h3>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">{tmux_conf.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')}</pre>
<p style="margin:6px 0 0">Save that to <code>~/.tmux.conf</code>, then inside tmux press <b>Ctrl-b</b> then <b>r</b> to reload (or just start a new session). The kitty-specific lines give you truecolor, hyperlinks, and clean modifier keys when running Claude Code in panes.</p>

<h3 style="margin:24px 0 6px">2. beads (br) &mdash; the issue tracker</h3>
<ul style="margin:0;padding-left:20px">
  <li>Repo: <a href="https://github.com/steveyegge/beads_rust">github.com/steveyegge/beads_rust</a></li>
  <li>Needs Rust first (if you don't have it): <code>curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh</code> &mdash; <a href="https://rustup.rs">rustup.rs</a></li>
  <li>Install: <code>cargo install beads_rust</code> (gives you the <code>br</code> binary in <code>~/.cargo/bin</code>)</li>
  <li>Verify: <code>br --version</code></li>
</ul>
<p style="margin:8px 0 0"><b>Quick start in the repo:</b></p>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">cd deepmind-hack-agihouse
br list --status=open          # see open issues
br create --title "..." --type=task --priority=2   # make one
br sync                        # export to .beads/*.jsonl before committing</pre>
<p style="margin:6px 0 0;font-size:13px;color:#555">Note: <code>br</code> never auto-commits &mdash; run <code>br sync</code> then <code>git add .beads && git commit</code> so issue changes travel with the code.</p>

<h3 style="margin:24px 0 6px">3. bv &mdash; the graph-aware triage sidecar</h3>
<ul style="margin:0;padding-left:20px">
  <li>Repo: <a href="https://github.com/steveyegge/beads_viewer_rust">github.com/steveyegge/beads_viewer_rust</a> (the binary is <code>bvr</code>; I symlink it to <code>bv</code>)</li>
  <li>It's not on crates.io, so install straight from git:</li>
</ul>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">cargo install --git https://github.com/steveyegge/beads_viewer_rust
ln -sf ~/.cargo/bin/bvr ~/.local/bin/bv   # optional: call it `bv`</pre>
<p style="margin:8px 0 0"><b>The one command to remember</b> &mdash; always use the robot flags (bare <code>bv</code> opens a blocking TUI):</p>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">bv --robot-triage    # ranked "what to work on next", with copy-paste commands
bv --robot-next      # just the single top pick</pre>
<p style="margin:6px 0 0">It computes PageRank / critical-path / parallel tracks from <code>.beads/beads.jsonl</code> so we don't have to eyeball the dependency graph.</p>

<p style="margin:24px 0 0">That's the full kit. If <code>cargo install</code> is a hassle on your machine, tell me your OS and I'll get you a prebuilt binary instead. Looking forward to building with you!</p>
<p>Best,<br>Micah</p>
</div>
"""

payload = json.dumps({
    "from": "micah@casemirror.ai",
    "to": ["karenma564@gmail.com"],
    "subject": "Part 2: full .tmux.conf + beads/bv install quick-start",
    "html": html,
}).encode()

req = urllib.request.Request(
    "https://api.resend.com/emails", data=payload,
    headers={
        "Authorization": f"Bearer {RESEND_KEY}",
        "Content-Type": "application/json",
        # Resend is behind Cloudflare, which blocks urllib's default UA (error 1010).
        "User-Agent": "curl/8.5.0",
    },
    method="POST",
)
with urllib.request.urlopen(req) as r:
    print(r.read().decode())
