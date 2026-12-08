// A local (stdio) MCP server that passes tool lists and tool calls to the hosted dino.markets server.
// A tool call can spend credits, so each one is sent once: no retries, no background calls and no
// network call before the AI tool asks for something. The key goes only into the Authorization header.
import { readFileSync } from 'node:fs';

import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport, StreamableHTTPError } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import {
  CallToolRequestSchema,
  CallToolResultSchema,
  ErrorCode,
  ListToolsRequestSchema,
  McpError,
  ResultSchema,
} from '@modelcontextprotocol/sdk/types.js';

const API = 'https://api.dino.markets/mcp';
const SIGNUP = 'https://dino.markets/signup/';
const LIST_TIMEOUT_MS = 10_000;
const CALL_TIMEOUT_MS = 60_000;

const readJSON = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'));
const { version } = readJSON('../package.json');
// The tool list as the hosted server gave it, used only when the live list cannot be read.
const saved = readJSON('./tools.json');

const instructions =
  'dino.markets: odds from sportsbooks and prediction markets.\n' +
  'Use list_coverage (free) to find league and book keys, list_events (1 credit for each game listed) to find games and their ids, ' +
  "and get_odds for prices of one league's games or of games named by event_ids (1 credit for each game returned with prices, up to 100 games).\n" +
  "Every tool call needs a dino.markets API key in this server's DINO_API_KEY setting.";

const statusCodes = { 401: 'unauthorized', 402: 'payment_required', 429: 'rate_limited' };

/** Returns the MCP server. `fetch` replaces the global one, for trying out error answers. */
export function createServer({ apiKey = '', fetch } = {}) {
  const key = apiKey.trim();
  let keyError;
  if (!key) {
    keyError = ['missing_api_key', `No API key. Set DINO_API_KEY in this server's settings and restart it. Get a free key at ${SIGNUP}`];
  } else if (!/^[\x21-\x7e]+$/.test(key)) {
    // Checked here because the HTTP library repeats a bad header value in its error text.
    keyError = ['invalid_api_key', 'DINO_API_KEY must be the key alone, with no spaces or line breaks.'];
  }

  let upstream;
  // One connection, opened the first time it is needed. A failed one is forgotten.
  function connect() {
    if (!upstream) {
      const client = new Client({ name: 'dino-markets-mcp', version });
      const transport = new StreamableHTTPClientTransport(new URL(API), {
        fetch,
        requestInit: { headers: { Authorization: `Bearer ${key}` } },
        reconnectionOptions: {
          initialReconnectionDelay: 1000,
          maxReconnectionDelay: 1000,
          reconnectionDelayGrowFactor: 1,
          maxRetries: 0,
        },
      });
      upstream = client.connect(transport, { timeout: LIST_TIMEOUT_MS }).then(() => client);
      upstream.catch(() => {
        upstream = undefined;
      });
    }
    return upstream;
  }

  function toolError(error, message, status) {
    const safe = key ? message.split(key).join('[key]') : message;
    return { content: [{ type: 'text', text: JSON.stringify({ error, message: safe, status }) }], isError: true };
  }

  // Turns a failed request into a tool error. `note` says what happened to the call.
  function failed(err, note) {
    if (err instanceof StreamableHTTPError && err.code > 0) {
      // The library's error text ends with the response body.
      const text = err.message.replace(/^.*?Error POSTing to endpoint: /s, '').trim();
      let body;
      try {
        body = JSON.parse(text);
      } catch {
        body = undefined;
      }
      const code = typeof body?.error === 'string' ? body.error : (statusCodes[err.code] ?? 'upstream_error');
      // A web page from something in front of the API is not a message worth passing on.
      const plain = !body && text && !text.startsWith('<') ? text.slice(0, 300) : undefined;
      const said = body?.message ?? body?.error?.message ?? plain ?? `dino.markets answered HTTP ${err.code}.`;
      return toolError(code, err.code >= 500 ? `${said} ${note}` : said, err.code);
    }
    if (err instanceof McpError && err.code === ErrorCode.RequestTimeout) {
      return toolError('timeout', `dino.markets did not answer in time. ${note}`);
    }
    const cause = err?.cause?.code ? ` (${err.cause.code})` : '';
    return toolError('connection_failed', `No answer from ${API}${cause}. ${note}`);
  }

  const server = new Server(
    { name: 'dino', title: 'dino.markets', version },
    { capabilities: { tools: {} }, instructions },
  );

  server.setRequestHandler(ListToolsRequestSchema, async (request, { signal }) => {
    if (!keyError) {
      try {
        const client = await connect();
        const params = request.params?.cursor ? { cursor: request.params.cursor } : {};
        return await client.request({ method: 'tools/list', params }, ResultSchema, { signal, timeout: LIST_TIMEOUT_MS });
      } catch {
        // Listing is free; the saved list answers instead.
      }
    }
    return { tools: saved.tools };
  });

  server.setRequestHandler(CallToolRequestSchema, async (request, { signal }) => {
    if (keyError) return toolError(...keyError);
    let client;
    try {
      client = await connect();
    } catch (err) {
      return failed(err, 'The tool call was not sent.');
    }
    // Cancelled while connecting: send nothing.
    if (signal.aborted) return toolError('cancelled', 'The tool call was cancelled and not sent.');
    const { name, arguments: args } = request.params;
    try {
      return await client.request(
        { method: 'tools/call', params: { name, arguments: args } },
        CallToolResultSchema,
        { signal, timeout: CALL_TIMEOUT_MS },
      );
    } catch (err) {
      // A JSON-RPC error from the server, such as an unknown tool, passes through as one.
      if (err instanceof McpError && err.code !== ErrorCode.RequestTimeout && err.code !== ErrorCode.ConnectionClosed) {
        throw Object.assign(new Error(err.message.replace(/^MCP error -?\d+: /, '')), { code: err.code, data: err.data });
      }
      return failed(err, 'The call was not sent again. If it reached dino.markets it may have used a credit.');
    }
  });

  return server;
}
