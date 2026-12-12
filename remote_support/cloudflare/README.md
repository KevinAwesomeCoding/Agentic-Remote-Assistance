# Cloudflare relay

The Worker at `src/index.mjs` exposes the authenticated MCP endpoint and Durable Object broker. Configure a new Cloudflare Worker named `agentic-remote-assistance`, then set `OAUTH_ISSUER`, `OAUTH_AUDIENCE`, `OAUTH_ALLOWED_SUB`, and the appropriate JWKS source using Wrangler secrets/vars. The identity provider must issue `remote-assistance:diagnostics` and `remote-assistance:control` scopes with separate grants.

Review `wrangler.jsonc` and the provider configuration before deploying. Do not copy account-specific `.wrangler` state or credentials into source control.

```sh
wrangler dev
node --test test/worker.test.mjs
```

For deployment, use `npx wrangler deploy` only after the identity provider, OAuth audience, allowed supporter identity, and durable-object binding have been configured and reviewed. Deployment is not performed by this repository setup.
