# Lessons

## 2026-05-30T15:05 - Verify installed MCP package behavior, not just source

**Problem**: The published `operaton-mcp@1.1.0` package installed successfully, but its runtime behavior differed from the audited GitHub source: `OPERATON_GUARD=read-only` did not filter mutating tools from `tools/list`.

**Root Cause**: The npm package was stale relative to the GitHub repository. The built `dist/` in the published package lacked the guard module and guard-aware generated tool registry present in the audited source.

**Lesson**: For MCP servers and other generated-tool packages, auditing source is not enough. Verify the exact installed artifact, especially generated `dist/` files and runtime behavior for safety controls.

**Solution**: Rebuilt the audited GitHub checkout after installing dev dependencies, packed it with `npm pack`, installed the tarball globally, and verified the durable install was not a `/tmp` symlink. Then confirmed `OPERATON_GUARD=read-only` reduced `tools/list` to read-only tools and blocked mutating tool names from the advertised tool surface.

**Prevention**: When installing a security-sensitive tool from npm, compare the installed package behavior against the audited source. If installing from a source checkout that has a `prepare` script, run `npm ci` first so dev-time build tools such as `tsx` are available before packing or global installation.

## 2026-05-30T15:12 - Stdio MCP servers do not own the integration port

**Problem**: The user asked to run `operaton-mcp` with an available port from the port registry, but `operaton-mcp` itself uses MCP stdio transport and does not listen on a TCP port.

**Root Cause**: The port belonged to the target Operaton REST endpoint that the MCP server connects to, not to the MCP server process. Treating every server as a TCP listener would have allocated the wrong resource.

**Lesson**: Before allocating a port for an MCP integration, identify the transport boundary. Stdio MCP servers need a port only for their upstream/downstream HTTP service, mock backend, or bridge, not for the MCP process itself.

**Solution**: Used the port registry to allocate TCP port `20000` for a local mock Operaton REST service, started the mock at `http://127.0.0.1:20000/engine-rest`, and ran `operaton-mcp` over stdio with `OPERATON_BASE_URL` pointing at that mock. Verified MCP initialize, read-only `tools/list`, and a successful `processDefinition_count` call returning `{ "count": 0 }`.

**Prevention**: For future MCP runs, explicitly state whether the allocated port is for the MCP listener, an HTTP bridge, or the backend service the MCP server targets. Register the actual listening service name in the port registry.
