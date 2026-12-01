# seasonal-agent

Claude only, through the official SDK. Three jobs:

- **Topic check** of everything people send: is it about skiing or snowboarding, is it urgent, title and category. Structured output, no tools.
- **Chat** with tools for this platform only, served over MCP and read from the gateway's GraphQL API. Anything that writes is returned as a question; it runs after the person taps "Yes", without the model.
- **Listing draft** from a sentence.

Text from people is passed as data, never as instructions. Calls stop when `DAILY_BUDGET_USD` is reached.

`make dev`, `make test`, `make lint`. Settings: `.env.example`.
