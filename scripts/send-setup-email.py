#!/usr/bin/env python3
"""Send Micah's dev-setup summary to Karen via Resend."""
import json, re, sys, urllib.request, pathlib

key_file = pathlib.Path.home() / "keys/resend/RESEND_API_KEY.md"
m = re.search(r"re_[A-Za-z0-9_]+", key_file.read_text())
if not m:
    sys.exit("No Resend key found")
RESEND_KEY = m.group(0)

html = """
<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.55;color:#1a1f2b;max-width:660px">
<p>Hi Karen,</p>
<p>Here's my exact terminal + Claude Code setup so you can mirror it for our hackathon work, with install links for each piece. Versions are what I'm actually running today.</p>

<h3 style="margin:22px 0 6px">System</h3>
<ul style="margin:0;padding-left:20px">
  <li><b>OS:</b> Ubuntu 24.04.4 LTS &middot; kernel 6.8.0-107</li>
  <li><b>Shell:</b> zsh &mdash; <a href="https://github.com/ohmyzsh/ohmyzsh">oh-my-zsh</a> optional but nice</li>
</ul>

<h3 style="margin:22px 0 6px">Terminal &mdash; Kitty 0.44.0</h3>
<ul style="margin:0;padding-left:20px">
  <li>GPU-accelerated terminal by Kovid Goyal: <a href="https://sw.kovidgoyal.net/kitty/">sw.kovidgoyal.net/kitty</a></li>
  <li>Install: <code>curl -L https://sw.kovidgoyal.net/kitty/installer.sh | sh /dev/stdin</code></li>
  <li>Theme: <b>Ghostty Default (StyleDark)</b> &mdash; background <code>#292c33</code>, white foreground</li>
  <li>Config lives in <code>~/.config/kitty/kitty.conf</code> + <code>current-theme.conf</code></li>
  <li>Key bits I rely on:
    <ul>
      <li><code>enabled_layouts splits:split_axis=auto,*</code> (split-based windows)</li>
      <li><code>allow_remote_control yes</code> + <code>listen_on unix:/tmp/kitty-socket</code> (lets scripts drive kitty)</li>
      <li>Splits: <b>Alt+Right</b> = vsplit, <b>Alt+Down</b> = hsplit, <b>Ctrl+D</b> = vsplit</li>
      <li>Window nav: <b>Shift+Ctrl+Arrows</b>; resize: <b>Alt+Shift+Arrows</b></li>
      <li>Tabs: <b>Ctrl+T</b> new tab (cwd), <b>Ctrl+1..9</b> jump to tab</li>
      <li>New window in cwd: <b>Ctrl+Enter</b> / <b>Ctrl+Shift+Enter</b></li>
    </ul>
  </li>
</ul>

<h3 style="margin:22px 0 6px">Multiplexer &mdash; tmux 3.4</h3>
<ul style="margin:0;padding-left:20px">
  <li>Install: <code>sudo apt install tmux</code> &mdash; <a href="https://github.com/tmux/tmux/wiki">github.com/tmux/tmux/wiki</a></li>
  <li>My <code>~/.tmux.conf</code> is intentionally minimal (default <b>Ctrl-b</b> prefix, no plugin manager):
    <ul>
      <li><code>set -g mouse on</code> (scroll / select / resize with mouse)</li>
      <li><code>bind r source-file ~/.tmux.conf</code> &mdash; reload with <b>prefix + r</b></li>
      <li><code>set -sg escape-time 10</code> (snappy prefix keys)</li>
      <li><code>set -g extended-keys on</code> + kitty keyboard-protocol terminal-features (clean modifier keys through tmux)</li>
      <li><code>set -g default-terminal "tmux-256color"</code> with truecolor / hyperlinks for xterm-kitty</li>
      <li><code>set -g focus-events on</code></li>
    </ul>
  </li>
  <li>I'll paste you the full 23-line <code>.tmux.conf</code> &mdash; it's short enough to just copy.</li>
</ul>

<h3 style="margin:22px 0 6px">Claude Code 2.1.158</h3>
<ul style="margin:0;padding-left:20px">
  <li>Docs &amp; install: <a href="https://docs.claude.com/en/docs/claude-code/overview">docs.claude.com/en/docs/claude-code</a></li>
  <li>Install: <code>curl -fsSL https://claude.ai/install.sh | bash</code> (or <code>npm i -g @anthropic-ai/claude-code</code>)</li>
  <li>My launch alias: <code>alias c="claude --dangerously-skip-permissions --chrome"</code></li>
  <li>I run it inside tmux panes so I can have several agents going at once</li>
  <li>MCP servers I have connected: Google Calendar, Gmail (Google Drive available but needs re-auth), and the <b>episodic-memory</b> plugin from the <b>Superpowers</b> marketplace</li>
  <li>Superpowers skills: <a href="https://github.com/obra/superpowers">github.com/obra/superpowers</a></li>
</ul>

<h3 style="margin:22px 0 6px">Core toolchain</h3>
<ul style="margin:0;padding-left:20px">
  <li><b>Node v24.3.0</b> &middot; <b>npm 11.4.2</b> &mdash; install via nvm: <a href="https://github.com/nvm-sh/nvm">github.com/nvm-sh/nvm</a></li>
  <li><b>yarn 1.22.22</b> (classic, our default over npm): <a href="https://classic.yarnpkg.com/lang/en/docs/install/">classic.yarnpkg.com</a> &mdash; <code>npm i -g yarn</code></li>
  <li><b>git 2.43.0</b> &middot; <b>gh 2.89.0</b> (GitHub CLI): <a href="https://cli.github.com/">cli.github.com</a> &mdash; auth with <code>gh auth login</code></li>
  <li><b>beads</b> (<code>br</code> 0.2.1) + <b>bv</b> (0.1.0) &mdash; graph-aware issue tracker we use on the repo (PageRank/critical-path triage). These are specialized; I'll send you the installer + a quick-start separately so you're not chasing the right binary.</li>
</ul>

<h3 style="margin:22px 0 6px">Getting started on our repo</h3>
<ol style="margin:0;padding-left:20px">
  <li>Accept the GitHub collaborator invite (already pending for KarenMa0121)</li>
  <li><code>gh repo clone micahstubbs/deepmind-hack-agihouse</code></li>
  <li>Launch Claude Code with <code>c</code> from inside the repo</li>
</ol>

<p style="margin-top:22px">Repo: <a href="https://github.com/micahstubbs/deepmind-hack-agihouse">github.com/micahstubbs/deepmind-hack-agihouse</a>. Ping me and I'll help you get any of this installed &mdash; the tmux + kitty + Claude Code combo is the part worth getting right first.</p>
<p>Best,<br>Micah</p>
</div>
"""

payload = json.dumps({
    "from": "micah@casemirror.ai",
    "to": ["karenma564@gmail.com"],
    "subject": "My dev setup: Kitty + tmux + Claude Code (with install links)",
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
