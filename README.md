# PBMCP

A zero-dependency Python phonebook with 10,000 deterministic sample contacts, a simple browser UI, REST search, and an authenticated MCP Streamable HTTP endpoint.

## Run with Docker

```bash
docker build -t pbmcp .
docker run --rm -p 8000:8000 -e API_KEY='replace-with-a-long-random-secret' -v phonebook-data:/data pbmcp
```

Open `http://localhost:8000`. Data is generated on first boot and persisted in the `phonebook-data` volume.

## MCP connection

- URL: `http://localhost:8000/mcp`
- Transport: Streamable HTTP
- Authentication: `Authorization: Bearer <API_KEY>`
- Tools: `search_phonebook`, `get_contact`, `phonebook_stats`

Example initialization:

```bash
curl http://localhost:8000/mcp \
  -H 'Authorization: Bearer replace-with-a-long-random-secret' \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"example","version":"1"}}}'
```

## EasyPanel

Create an App service from this GitHub repository using the Dockerfile. Set `API_KEY` to a strong secret, mount a persistent volume at `/data`, expose port `8000`, and enable HTTPS. The MCP URL is `https://your-domain.example/mcp`.

## Security

The UI itself is public, while contact data and MCP calls require the bearer token. Replace the default API key in every deployment and only expose the service over HTTPS.
