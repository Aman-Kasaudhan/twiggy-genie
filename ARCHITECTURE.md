# Architecture

```mermaid
flowchart LR
  U[Browser UI] -->|chat| A[Genie agent]
  U -->|buttons| W[Web routes]
  A <-->|tool calls| L[LLM on Groq]
  A -->|MCP client, user token| M[MCP server /mcp]
  X[Claude Desktop, Cursor, Inspector] -->|bearer token| M
  M --> R[Domain rules]
  W --> R
  R --> D[(SQLite)]
  R --> C[(Catalogue in memory)]
```

One Python process. Every path that changes a cart or order goes through the same functions, so no entry point can skip a rule.

## Order confirmation
```mermaid
sequenceDiagram
  participant U as User
  participant G as Genie or MCP client
  participant S as Server
  G->>S: preview_order
  S-->>G: confirmation_id (5 min)
  G->>U: items, total, ETA
  U->>G: yes
  G->>S: place_order(confirmation_id)
  S->>S: check owner, expiry, cart unchanged, rules
  S-->>G: order id, status, ETA
```

The id lives in code so a model cannot invent one, use another user's, or reuse it. In Genie, `place_order` is also blocked unless the latest message is a plain yes and the preview came from an earlier turn.

## Data model
```mermaid
erDiagram
  users ||--o{ tokens : has
  users ||--o{ cart : has
  users ||--o{ confirm : has
  users ||--o{ orders : places
  users { int id  text email  text pw  json profile }
  tokens { text token  int uid }
  cart { int uid  text dish  int qty }
  confirm { text id  int uid  json snap  real exp }
  orders { text id  int uid  json items  int total  int eta  real at  int cancelled }
```

Restaurants (120) and dishes (3,000) are read-only, loaded from `data/*.json`.

## Guardrails
- Allergen and diet are checked at search, menu, add, preview and place.
- Totals above ₹2,000 need a separate approval.
- Restaurant descriptions are never sent to a model, which removes that injection path.

## Trade-offs
| Choice | Benefit | Cost |
|---|---|---|
| Single service | Simple to run and deploy | Cannot scale to several instances |
| SQLite | No setup | Data is lost on Render's free tier |
| Catalogue in memory | Fast filters | Menu changes need a restart |
| Status from elapsed time | No background worker | Demo simulation only |
| ETA = prep + straight-line travel at 22 km/h | Predictable | Ignores roads and traffic; address is taken as the city centre |
| Own small agent loop | Full control of the confirm gate | No token-by-token streaming |

## Security notes
Passwords are hashed with scrypt and tokens are random. Tokens do not expire except on logout, there is no rate limiting, and `/api/eval/token` is public because the test contract requires it. External MCP clients are responsible for asking the user before `place_order`; the server cannot see their chat.
