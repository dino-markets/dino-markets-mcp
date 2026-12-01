#!/usr/bin/env node
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';

import { createServer } from './server.js';

// stdout carries the MCP messages, so nothing else is written to it.
await createServer({ apiKey: process.env.DINO_API_KEY }).connect(new StdioServerTransport());
