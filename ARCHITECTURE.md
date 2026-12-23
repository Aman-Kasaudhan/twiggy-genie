# Architecture
Web page -> `/api/chat` -> agent -> MCP client -> `/mcp` -> domain rules -> SQLite (catalogue in memory from `data/`).

- Confirmation id lives in code: per user, 5 minutes, single use, tied to the exact cart. A model cannot invent one.
- Genie also requires a plain "yes" in a later message before `place_order`. External MCP clients must get consent themselves; the server cannot see their chat.
- Allergen and diet are checked at search, add, preview and place.
- Restaurant descriptions are never sent to any model.
- Order status is computed from elapsed time.

Limits: one process, chat history in memory, `/api/eval/token` is public (test contract), travel speed fixed at 22 km/h from a city-centre location, allergies mentioned only in chat are not enforced by code.
