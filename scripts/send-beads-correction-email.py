#!/usr/bin/env python3
"""Send Karen a correction with the right beads/bv install commands via Resend."""
import json, re, sys, urllib.request, pathlib

key_file = pathlib.Path.home() / "keys/resend/RESEND_API_KEY.md"
m = re.search(r"re_[A-Za-z0-9_]+", key_file.read_text())
if not m:
    sys.exit("No Resend key found")
RESEND_KEY = m.group(0)

html = """
<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.55;color:#1a1f2b;max-width:680px">
<p>Hi Karen,</p>
<p>Quick correction to my last email &mdash; I had the wrong repo URLs and install command for beads/bv. Here are the <b>correct, verified</b> ones (these match exactly what I'm running):</p>

<h3 style="margin:20px 0 6px">beads (br) &mdash; the issue tracker</h3>
<ul style="margin:0;padding-left:20px">
  <li>Repo: <a href="https://github.com/Dicklesworthstone/beads_rust">github.com/Dicklesworthstone/beads_rust</a></li>
  <li>Install (one line, auto-detects Linux/macOS/WSL &mdash; <b>not</b> a crates.io crate):</li>
</ul>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">curl -fsSL "https://raw.githubusercontent.com/Dicklesworthstone/beads_rust/main/install.sh?$(date +%s)" | bash</pre>
<p style="margin:6px 0 0;font-size:13px;color:#555">Add <code>--skip-skills</code> if you don't want the bundled Claude Code skills. Verify with <code>br --version</code>.</p>

<h3 style="margin:22px 0 6px">bv (bvr) &mdash; the graph-aware triage sidecar</h3>
<ul style="margin:0;padding-left:20px">
  <li>Repo: <a href="https://github.com/Dicklesworthstone/beads_viewer_rust">github.com/Dicklesworthstone/beads_viewer_rust</a></li>
  <li>Install from git (binary is <code>bvr</code>):</li>
</ul>
<pre style="background:#0d1117;color:#e6edf3;padding:14px 16px;border-radius:8px;overflow-x:auto;font-size:13px;line-height:1.5">cargo install --git https://github.com/Dicklesworthstone/beads_viewer_rust.git bvr
ln -sf ~/.cargo/bin/bvr ~/.local/bin/bv   # optional: call it `bv`</pre>
<p style="margin:6px 0 0">Needs Rust: <code>curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh</code> (<a href="https://rustup.rs">rustup.rs</a>).</p>

<p style="margin:20px 0 6px">Everything else in my previous email (the <code>.tmux.conf</code> block, the <code>br</code>/<code>bv</code> usage commands like <code>br list --status=open</code> and <code>bv --robot-triage</code>) was correct &mdash; only the two install sources above changed.</p>
<p>Sorry for the double-send. Ping me if cargo gives you any trouble.</p>
<p>Best,<br>Micah</p>
</div>
"""

payload = json.dumps({
    "from": "micah@casemirror.ai",
    "to": ["karenma564@gmail.com"],
    "subject": "Correction: right beads/bv install commands",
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
