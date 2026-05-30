# Security Audit Report: Operaton MCP

**Audit Date:** 2026-05-30  
**Project:** `operaton-mcp` external MCP server referenced by local `Opetron MCP` pointer file  
**Repository:** https://github.com/operaton/operaton-mcp.git  
**Audited Commit:** `b4720eae735d73781d08f69094cfacb04f637ce3`  
**Auditor:** Codex Security Analysis

## Executive Summary

**VERDICT: CONCERNS FOUND**

The pulled file `Opetron MCP` is not an MCP server implementation. It is a single-line pointer to `https://github.com/operaton/operaton-mcp.git`. I cloned that repository into `/tmp/operaton-mcp-audit` and audited it without installing dependencies or running the server.

I did not find malware indicators, hidden executable payloads, credential exfiltration code, or suspicious non-registry dependencies. The main concerns are operational rather than malicious: this is an Operaton BPMN/DMN workflow-engine MCP server, not an Opentrons/OT-2 lab-automation server; it exposes powerful mutating tools by default; production dependency audit reports current high/moderate transitive vulnerabilities; and its default guard mode is unrestricted unless deployers configure it.

## Project Overview

| Attribute | Value |
|-----------|-------|
| Language | TypeScript / Node.js |
| Runtime | Node `>=22.0.0` |
| Framework | Model Context Protocol SDK over stdio |
| Purpose | Expose Operaton BPMN/DMN REST API operations as MCP tools |
| Install Surface | npm package / `npx operaton-mcp` |
| Local Reference | `Opetron MCP` pointer file, 45 bytes |

## Relevance Assessment

**Direct relevance to CellForge / Opentrons lab automation: low.** The current project is a vendor-neutral lab-automation workcell agent with Opentrons as the first liquid-handler backend. Operaton is a BPMN/DMN workflow engine. The name in the local pointer, `Opetron`, appears to be a typo or confusion with `Operaton`, and should not be treated as an Opentrons MCP server.

**Indirect relevance: moderate.** The repository is useful as a reference implementation for the "MCP Foundry" idea in this project: it generates MCP tool wrappers from an OpenAPI spec, maintains a tool manifest, supports guard metadata, and has smoke tests. Those patterns are worth mining if this project later generates MCP servers from instrument APIs or scheduler APIs.

**Not a drop-in dependency.** I would not add it to this project unless the hackathon scope explicitly includes BPMN/DMN workflow orchestration. For lab robotics, use or build an Opentrons-focused adapter instead.

## Dependency Analysis

### npm Dependencies

| Package | Source | Version / Range | Status |
|---------|--------|-----------------|--------|
| `@modelcontextprotocol/sdk` | npm registry | `^1.27.1`, locked `1.29.0` | Concern: transitive advisories |
| `zod` | npm registry | `^4.3.6` | OK |
| `zod-to-json-schema` | npm registry | `^3.25.1` | OK |
| `@commitlint/*`, `typescript`, `tsx`, `vitest`, `msw`, `tsc-alias` | npm registry | dev only | Standard dev toolchain |

Dependency source check found no Git dependencies, no HTTP tarball dependencies, and no non-`registry.npmjs.org` resolved packages in `package-lock.json`.

Install-script check found transitive packages with install scripts: `esbuild`, `fsevents`, and `msw`. These are expected for this ecosystem, but they still mean `npm ci` is not a zero-code-execution operation.

The root `package.json` defines a `prepare` script:

```json
"prepare": "npm run generate && tsc && tsc-alias"
```

That is normal for TypeScript packages, but it is still arbitrary local build execution when working from the repository or installing from Git.

### npm Audit

I ran:

```bash
npm audit --package-lock-only --omit=dev --json
```

Result: **7 production vulnerabilities**: 2 high, 5 moderate, 0 critical.

High severity:

| Package | Finding |
|---------|---------|
| `fast-uri <=3.1.1` | Path traversal / host-confusion advisories |
| `path-to-regexp 8.0.0 - 8.3.0` | ReDoS advisories |

Moderate severity:

| Package | Finding |
|---------|---------|
| `@hono/node-server <1.19.13` | Static middleware bypass advisory |
| `hono <=4.12.17` | Multiple cookie, path, cache, JSX, and body-limit advisories |
| `express-rate-limit 8.0.1 - 8.5.0` | Via `ip-address` |
| `ip-address <=10.1.0` | HTML-emitting XSS advisory |
| `qs 6.11.1 - 6.15.1` | DoS advisory |

These appear to come through the MCP SDK dependency tree. This server uses stdio transport, so not all HTTP-server advisories are necessarily reachable in normal operation, but the lockfile is stale enough that I would update before production use.

## Code Analysis

### Checks Performed

| Category | Status |
|----------|--------|
| Command execution | No runtime command execution in server source; test-only `child_process` usage |
| Network calls | Found expected calls to configured Operaton API and OIDC token endpoint |
| File operations | Found config-file read and generator/script writes |
| Obfuscated code | None detected |
| Environment access | Expected config via `OPERATON_*` env vars |
| Hidden files | Only normal repo metadata/config files found |
| Hardcoded secrets | No live secrets detected; examples use placeholder/demo values |

### Runtime Network Behavior

The HTTP client sends all tool calls to the configured engine URL and attaches Basic or Bearer auth headers. Relevant audited locations in the clone:

| File | Behavior |
|------|----------|
| `src/http/client.ts:63` | Builds Basic or Bearer auth header |
| `src/http/client.ts:102` | Creates requests to `${baseUrl}${resolvedPath}` |
| `src/http/client.ts:122` | Uses `fetch` for JSON calls |
| `src/http/client.ts:153` | Uses `fetch` for multipart deployment upload |
| `src/auth/token-manager.ts:53` | Fetches OIDC tokens from configured `tokenUrl` |

This is expected, but it makes configuration integrity important: if `OPERATON_BASE_URL` or `OPERATON_TOKEN_URL` is attacker-controlled, credentials are sent to attacker-controlled endpoints.

### Configuration and Secret Handling

The config loader reads environment variables or an `OPERATON_CONFIG` JSON file. It validates guard values and auth mode ambiguity, but it does not validate that URLs use HTTPS or belong to an allowlisted host.

Relevant locations:

| File | Behavior |
|------|----------|
| `src/config.ts:75` | Loads guard env vars |
| `src/config.ts:161` | Loads main config |
| `src/config.ts:170` | Reads arbitrary path from `OPERATON_CONFIG` |
| `src/config.ts:223` | Basic auth env mode |
| `src/config.ts:251` | OIDC env mode |

This is acceptable for a local MCP server when the operator controls environment variables, but it is risky in shared environments or if MCP configs are generated by another agent.

### Guard / Authorization Model

The guard system is a positive design feature. It hides disallowed tools from `tools/list` and blocks direct calls at execution time. However, the default is `unrestricted`, which exposes mutating tools unless configured.

Manifest counts:

| Operation Class | Count |
|-----------------|-------|
| `read` | 119 |
| `update` | 43 |
| `delete` | 15 |
| `create` | 12 |
| `suspend-resume` | 11 |
| `deploy` | 1 |

There are 86 exposed tools in `config/tool-manifest.json`. Mutating capabilities include deployment creation, user/group changes, process-instance updates, deletion, job execution/retry, suspension/resume, and migrations. The README recommends `OPERATON_GUARD=safe`, but the code default remains unrestricted.

## Security Concerns

| Severity | Finding | Evidence | Recommendation |
|----------|---------|----------|----------------|
| High | Not relevant to Opentrons / lab hardware despite similar-looking name | Local pointer targets `operaton/operaton-mcp`, not Opentrons | Rename/remove the pointer unless BPMN orchestration is intentional |
| High | Production dependency advisories in lockfile | `npm audit --package-lock-only --omit=dev` reports 2 high, 5 moderate | Update `@modelcontextprotocol/sdk` and lockfile, rerun audit |
| Medium | Default guard mode is unrestricted | `src/config.ts:80` default; manifest contains many mutating ops | In any trial, set `OPERATON_GUARD=read-only` or `safe` |
| Medium | Credentials sent to configured URLs without HTTPS/host enforcement | `src/http/client.ts`, `src/auth/token-manager.ts` | Use HTTPS URLs and service accounts; consider URL allowlisting if embedding in another agent |
| Medium | MCP tools can mutate external workflow state | Tool manifest includes delete, deploy, update, suspend/resume operations | Least-privilege Operaton credentials; restrict tool classes |
| Low | Config file can contain raw secrets | `OPERATON_CONFIG` JSON includes auth material | Keep config file out of repo and mode `0600`; prefer env/secret manager |
| Low | Install/build lifecycle executes scripts | root `prepare`, transitive install scripts | Prefer audited tarball with lockfile; avoid running unreviewed Git install scripts |

## Recommendations

1. Do not treat this as an Opentrons server. If the intended target was Opentrons, replace the pointer with a correct Opentrons-specific implementation or issue.
2. Keep it only as a reference for MCP generation architecture unless BPMN/DMN workflow orchestration is in scope.
3. If evaluating it live, run with `OPERATON_GUARD=read-only` first. Move to `safe` only after reviewing the specific mutating tools needed.
4. Use a dedicated low-privilege Operaton service account, not admin/demo credentials.
5. Use HTTPS for both `OPERATON_BASE_URL` and `OPERATON_TOKEN_URL`; do not point it at arbitrary URLs generated by an agent.
6. Update dependencies and rerun `npm audit --package-lock-only --omit=dev` before any production use.
7. For this repository, consider renaming `Opetron MCP` to something explicit like `references/operaton-mcp.url` or deleting it to avoid Opentrons/Operaton confusion.

## Conclusion

`operaton-mcp` does not look malicious, but it is a powerful workflow-engine control surface with stale transitive dependencies and permissive defaults. Its direct relevance to the current CellForge lab-automation direction is low; its value is mainly as a pattern library for generated MCP tools, manifests, and guard enforcement.
