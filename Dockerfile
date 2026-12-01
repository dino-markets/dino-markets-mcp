# Starts the local MCP server on stdio. Listing tools needs no key; tool calls need DINO_API_KEY.
FROM node:22-alpine
WORKDIR /app
COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund
COPY src ./src
USER node
ENTRYPOINT ["node", "src/cli.js"]
