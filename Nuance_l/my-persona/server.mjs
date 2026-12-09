// @ts-check
// Local-only Nuance broker, DPAPI-protected persona logs, and SEED frame integration.
// Run: node --env-file=.env server.mjs
import { readFile, appendFile, mkdir, stat, writeFile, rename } from "node:fs/promises";
import { createServer } from "node:http";
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { join } from "node:path";

const NUANCE_API = "https://api.nuancelabs.ai";
const HOST = "127.0.0.1";
const PORT = 3000;
const GIB = 1024 ** 3;
const DEFAULT_NAME = "Mira";
const BASE_PERSONALITY = "Be honest and truthful. Check information or say you don't know. Learn and grow.";
const STORAGE_ROOTS = [
  { label: "C", root: "C:\\SEED_ROOT\\storage\\model_custom_virtual_storage", maxBytes: GIB },
  { label: "G", root: "G:\\SEED_BACKUP\\SEED_ROOT\\model_custom_virtual_storage", maxBytes: GIB },
];
const LOG_NAME = "persona-self-logs.jsonl";
const DPAPI_SCRIPT = "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Security; $encoded=[Console]::In.ReadToEnd().Trim(); $bytes=[Convert]::FromBase64String($encoded); if ($env:SEED_DPAPI_MODE -eq 'protect') { $out=[Security.Cryptography.ProtectedData]::Protect($bytes,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser) } else { $out=[Security.Cryptography.ProtectedData]::Unprotect($bytes,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser) }; [Console]::Out.Write([Convert]::ToBase64String($out))";
const storageState = {
  protection: "Windows DPAPI",
  scope: "CurrentUser",
  primary: "initializing",
  mirror: "initializing",
};

function cleanName(value) {
  const name = String(value ?? "").trim().replace(/[^\p{L}\p{N} _.'-]/gu, "").slice(0, 32).trim();
  return name || DEFAULT_NAME;
}

function cleanLabel(value, fallback) {
  const label = String(value ?? "").trim().replace(/[^\p{L}\p{N} _.-]/gu, "").slice(0, 48);
  return label || fallback;
}

async function readJsonBody(request, maxBytes = 16384) {
  const chunks = [];
  let total = 0;
  for await (const chunk of request) {
    total += chunk.length;
    if (total > maxBytes) throw new Error("Request body too large");
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
}

function currentUserId(_request) {
  return "quickstart-user";
}

function dpapi(mode, value) {
  const encodedInput = Buffer.from(value).toString("base64");
  const encodedScript = Buffer.from(DPAPI_SCRIPT, "utf16le").toString("base64");
  const result = execFileSync("powershell.exe", [
    "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", encodedScript,
  ], {
    input: encodedInput + "\n",
    encoding: "utf8",
    windowsHide: true,
    env: { ...process.env, SEED_DPAPI_MODE: mode },
  }).trim();
  if (!result) throw new Error("Windows DPAPI returned an empty result.");
  return Buffer.from(result, "base64");
}

const DPAPI_BATCH_SCRIPT = "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Security; $items=[Console]::In.ReadToEnd() -split '\\r?\\n' | Where-Object { $_.Trim() -ne '' }; $results=foreach($item in $items) { $bytes=[Convert]::FromBase64String($item.Trim()); if ($env:SEED_DPAPI_MODE -eq 'protect') { $out=[Security.Cryptography.ProtectedData]::Protect($bytes,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser) } else { $out=[Security.Cryptography.ProtectedData]::Unprotect($bytes,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser) }; [Convert]::ToBase64String($out) }; ConvertTo-Json -InputObject @($results) -Compress";

function dpapiBatch(mode, base64Values) {
  if (!base64Values.length) return [];
  const encodedScript = Buffer.from(DPAPI_BATCH_SCRIPT, "utf16le").toString("base64");
  const output = execFileSync("powershell.exe", [
    "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", encodedScript,
  ], {
    input: base64Values.join("\n") + "\n",
    encoding: "utf8",
    windowsHide: true,
    maxBuffer: 16 * 1024 * 1024,
    env: { ...process.env, SEED_DPAPI_MODE: mode },
  }).trim();
  if (!output) throw new Error("Windows DPAPI batch returned an empty result.");
  const values = JSON.parse(output);
  if (!Array.isArray(values) || values.length !== base64Values.length) {
    throw new Error("Windows DPAPI batch returned an unexpected record count.");
  }
  return values.map((value) => Buffer.from(value, "base64"));
}

function encodeLogRecord(jsonText) {
  const encrypted = dpapi("protect", jsonText);
  return "DPAPI1:" + encrypted.toString("base64");
}

function decodeLogRecord(storedLine) {
  if (!storedLine.startsWith("DPAPI1:")) {
    return storedLine;
  }
  const encrypted = Buffer.from(storedLine.slice(7), "base64");
  return dpapi("unprotect", encrypted);
}

let tokenCooldownUntil = 0;
let tokenCooldownInfo = null;

async function sessionToken(userId, displayName) {
  if (Date.now() < tokenCooldownUntil) {
    const error = new Error("Nuance token limit is still active. Wait until the indicated retry time before starting again.");
    error.status = 429;
    error.code = tokenCooldownInfo?.code ?? "rate_limited";
    error.retryAfterSeconds = Math.max(1, Math.ceil((tokenCooldownUntil - Date.now()) / 1000));
    error.renewsAt = tokenCooldownInfo?.renewsAt ?? null;
    throw error;
  }
  const apiKey = process.env.NUANCE_API_KEY?.trim();
  if (!apiKey || !apiKey.startsWith("nk_")) {
    throw new Error("NUANCE_API_KEY is missing or invalid. Check the protected SEED key source and .env.");
  }
  const systemPrompt = [
    "Your display name is " + displayName + ". Use that name when introducing yourself.",
    "Your stable visual persona and base personality are Mira (persona_id mira), regardless of the display name.",
    "Do not call yourself Ava unless the user explicitly changes the display-name field to Ava.",
    BASE_PERSONALITY,
    "When asked to describe yourself, use clear labels such as Identity, Role, Base Personality, Capabilities, Limitations, Current Task, and Uncertainties.",
    "Do not invent capabilities, memories, access, actions, or facts. Distinguish verified information from assumptions.",
  ].join(" ");

  const response = await fetch(NUANCE_API + "/session-tokens", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      interface: "nuance_live",
      end_user_id: userId,
      personality: { persona_id: "mira", system_prompt: systemPrompt },
    }),
  });
  const responseText = await response.text();
  let result = {};
  try {
    result = responseText ? JSON.parse(responseText) : {};
  } catch {
    result = { detail: responseText.slice(0, 1000) };
  }
  if (!response.ok) {
    const retryHeader = Number(response.headers.get("retry-after"));
    const retryBody = Number(result.retry_after_seconds);
    const retryAfterSeconds = retryBody > 0 ? retryBody : retryHeader > 0 ? retryHeader : null;
    const renewsAt = result.renews_at ?? null;
    const code = result.code ?? result.error?.code ?? "unknown";
    const detail = String(result.detail ?? result.error?.message ?? ("Nuance token request failed with HTTP " + response.status + "."));
    const error = new Error(detail);
    error.status = response.status;
    error.code = code;
    error.retryAfterSeconds = retryAfterSeconds;
    error.renewsAt = renewsAt;
    error.requestId = result.request_id ?? response.headers.get("request-id");
    if (response.status === 429) {
      const normalizedRenewal = renewsAt && !/(Z|[+-]\d{2}:\d{2})$/i.test(String(renewsAt)) ? String(renewsAt) + "Z" : renewsAt;
      const renewalTime = normalizedRenewal ? Date.parse(normalizedRenewal) : NaN;
      const cooldownMs = retryAfterSeconds ? retryAfterSeconds * 1000 : Number.isFinite(renewalTime) && renewalTime > Date.now() ? renewalTime - Date.now() : 0;
      if (cooldownMs > 0) {
        tokenCooldownUntil = Date.now() + cooldownMs;
        tokenCooldownInfo = { code, renewsAt };
      }
    }
    throw error;
  }
  if (!result || typeof result.token !== "string" || !result.token) {
    throw new Error("Nuance response did not contain a session token.");
  }
  return result.token;
}
async function appendToRoot(target, encryptedLine) {
  await mkdir(target.root, { recursive: true });
  const file = join(target.root, LOG_NAME);
  let currentBytes = 0;
  try {
    currentBytes = (await stat(file)).size;
  } catch (error) {
    if (error?.code !== "ENOENT") throw error;
  }
  const incomingBytes = Buffer.byteLength(encryptedLine, "utf8");
  if (currentBytes + incomingBytes > target.maxBytes) {
    throw new Error(`${target.label}: model log quota reached (1 GiB).`);
  }
  await appendFile(file, encryptedLine, { encoding: "utf8" });
}

async function readRootRecords(target) {
  const file = join(target.root, LOG_NAME);
  let content;
  try {
    content = await readFile(file, "utf8");
  } catch (error) {
    if (error?.code === "ENOENT") return [];
    throw error;
  }
  const lines = content.split(/\r?\n/).filter(Boolean);
  const decodedRows = new Array(lines.length);
  const encryptedIndexes = [];
  const encryptedValues = [];
  const legacyIndexes = [];
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (line.startsWith("DPAPI1:")) {
      encryptedIndexes.push(index);
      encryptedValues.push(line.slice(7));
    } else {
      legacyIndexes.push(index);
      decodedRows[index] = line;
    }
  }

  if (encryptedValues.length) {
    const decrypted = dpapiBatch("unprotect", encryptedValues);
    for (let index = 0; index < encryptedIndexes.length; index += 1) {
      decodedRows[encryptedIndexes[index]] = decrypted[index].toString("utf8");
    }
  }

  const needsMigration = legacyIndexes.length > 0;
  const encryptedLines = lines.slice();
  if (needsMigration) {
    const plaintextValues = legacyIndexes.map((index) => Buffer.from(decodedRows[index], "utf8").toString("base64"));
    const protectedValues = dpapiBatch("protect", plaintextValues);
    for (let index = 0; index < legacyIndexes.length; index += 1) {
      encryptedLines[legacyIndexes[index]] = "DPAPI1:" + protectedValues[index].toString("base64");
    }
  }

  const records = [];
  for (const decoded of decodedRows) {
    try {
      records.push(JSON.parse(decoded));
    } catch {
      // Ignore malformed historical rows; do not echo their contents.
    }
  }

  if (needsMigration) {
    const temporary = file + ".dpapi.tmp";
    await writeFile(temporary, encryptedLines.join("\n") + (encryptedLines.length ? "\n" : ""), "utf8");
    await rename(temporary, file);
    console.log(`Migrated legacy log records to DPAPI: ${target.label}`);
  }
  return records;
}

async function writeModelLog(body) {
  const displayName = cleanName(body.persona_name);
  const text = String(body.text ?? "").slice(0, 8000);
  if (!text.trim()) throw new Error("Empty log entry");
  const record = {
    id: randomUUID(),
    created_at: new Date().toISOString(),
    persona_id: "mira",
    persona_name: displayName,
    record_label: cleanLabel(body.label, "assistant_transcript"),
    self_label: cleanLabel(body.self_label, displayName),
    speaker: body.speaker === "user" ? "user" : "assistant",
    source: "nuance-js-sdk",
    content: text,
  };
  const encryptedLine = encodeLogRecord(JSON.stringify(record)) + "\n";
  await appendToRoot(STORAGE_ROOTS[0], encryptedLine);
  storageState.primary = "C: ready (DPAPI protected; 1 GiB logical quota)";
  let gMirrorWritten = false;
  let mirrorWarning = null;
  try {
    await appendToRoot(STORAGE_ROOTS[1], encryptedLine);
    gMirrorWritten = true;
    storageState.mirror = "G: mirrored (DPAPI protected; 1 GiB logical quota)";
  } catch (error) {
    mirrorWarning = error instanceof Error ? error.message : "G: mirror unavailable";
    storageState.mirror = "G: unavailable";
    console.warn(`[model log mirror] ${mirrorWarning}`);
  }
  return { primaryWritten: true, gMirrorWritten, mirrorWarning };
}

async function readRecentLogs(limit = 100) {
  const records = await readRootRecords(STORAGE_ROOTS[0]);
  try {
    await readRootRecords(STORAGE_ROOTS[1]);
    storageState.mirror = "G: available (DPAPI protected; 1 GiB logical quota)";
  } catch {
    storageState.mirror = "G: unavailable";
  }
  return records.slice(-limit);
}

async function initializeStorage() {
  for (const target of STORAGE_ROOTS) {
    try {
      await mkdir(target.root, { recursive: true });
      await readRootRecords(target);
      storageState[target.label === "C" ? "primary" : "mirror"] =
        `${target.label}: available (DPAPI protected; 1 GiB logical quota)`;
    } catch (error) {
      storageState[target.label === "C" ? "primary" : "mirror"] = `${target.label}: unavailable`;
      if (target.label === "C") throw error;
      console.warn("[storage mirror] G: is unavailable; C: remains primary.");
    }
  }
}

const storageReady = initializeStorage();

const FILES = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/page.js": ["page.js", "text/javascript; charset=utf-8"],
};

createServer(async (request, response) => {
  if (request.method === "POST" && request.url === "/api/nuance-token") {
    try {
      const body = await readJsonBody(request, 4096);
      const userId = currentUserId(request);
      if (!userId) {
        response.writeHead(401, { "Cache-Control": "no-store" }).end("Sign in to start a conversation");
        return;
      }
      const displayName = cleanName(body.persona_name);
      const token = await sessionToken(userId, displayName);
      response.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      response.end(JSON.stringify({ token, persona_name: displayName, persona_id: "mira" }));
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown token error";
      const status = Number(error?.status) || (message === "Request body too large" ? 413 : 502);
      const payload = {
        detail: message,
        status,
        code: error?.code ?? null,
        retry_after_seconds: error?.retryAfterSeconds ?? null,
        renews_at: error?.renewsAt ?? null,
        request_id: error?.requestId ?? null,
      };
      console.error("[Nuance session-token error] HTTP " + status + "; code=" + (payload.code ?? "none") + "; retry_after=" + (payload.retry_after_seconds ?? "none") + "; renews_at=" + (payload.renews_at ?? "none") + "; request_id=" + (payload.request_id ?? "none"));
      const headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
      };
      if (payload.retry_after_seconds) headers["Retry-After"] = String(payload.retry_after_seconds);
      response.writeHead(status, headers).end(JSON.stringify(payload));
    }    return;
  }

  if (request.method === "POST" && request.url === "/api/model-log") {
    try {
      await storageReady;
      const body = await readJsonBody(request, 16384);
      const result = await writeModelLog(body);
      response.writeHead(201, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
      });
      response.end(JSON.stringify({
        saved: true,
        encrypted: true,
        protection: "Windows DPAPI CurrentUser",
        primary: result.primaryWritten,
        g_mirror: result.gMirrorWritten,
        mirror_warning: result.mirrorWarning,
      }));
    } catch (error) {
      const message = error instanceof Error ? error.message : "Log write failed";
      console.error(`[model log write] ${message}`);
      response.writeHead(message.includes("quota reached") ? 507 : 400, {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "no-store",
      }).end(message);
    }
    return;
  }

  const requestUrl = new URL(request.url ?? "/", `http://${HOST}:${PORT}`);
  if (request.method === "GET" && requestUrl.pathname === "/api/model-logs") {
    try {
      await storageReady;
      const requested = Number(requestUrl.searchParams.get("limit") ?? 100);
      const limit = Math.min(100, Math.max(1, Number.isFinite(requested) ? Math.floor(requested) : 100));
      const records = await readRecentLogs(limit);
      response.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
      }).end(JSON.stringify({ records, encrypted_at_rest: true }));
    } catch {
      console.error("[model log read] Local DPAPI log read failed.");
      response.writeHead(500, { "Cache-Control": "no-store" }).end("Local model logs could not be read or decrypted for this Windows user");
    }
    return;
  }

  if (request.method === "GET" && requestUrl.pathname === "/api/seed/capabilities") {
    try {
      const registry = await readFile(new URL("./capability-registry.json", import.meta.url), "utf8");
      response.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      }).end(registry);
    } catch {
      response.writeHead(503, { "Cache-Control": "no-store" }).end(JSON.stringify({ error: "Capability registry unavailable" }));
    }
    return;
  }

  if (request.method === "GET" && requestUrl.pathname === "/api/storage-status") {
    await storageReady;
    response.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    }).end(JSON.stringify({
      protection: storageState.protection,
      scope: storageState.scope,
      primary: storageState.primary,
      mirror: storageState.mirror,
    }));
    return;
  }

  const file = FILES[requestUrl.pathname];
  if (request.method === "GET" && file) {
    try {
      const body = await readFile(new URL(file[0], import.meta.url));
      response.writeHead(200, {
        "Content-Type": file[1],
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
      }).end(body);
    } catch {
      response.writeHead(500).end("Page file could not be read");
    }
    return;
  }
  response.writeHead(404).end();
}).listen(PORT, HOST, () => {
  console.log(`Nuance local server ready at http://${HOST}:${PORT}`);
});
