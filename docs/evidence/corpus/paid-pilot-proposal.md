# Paid pilot proposal — awaiting authorization

Prepared 18 November 2026. No model requests have been sent. The execution environment has neither `OPENAI_API_KEY` nor `UMANS_API_KEY` configured; provider account access/credit remains unverified. Set credentials in the execution environment rather than supplying secrets in chat. The tooling also accepts `UMANS_AI_API_KEY` for Umans.

## Concrete first approval

Authorize **only the three saved candidate-generation jobs** in [the exact plan](../../../corpus/pilot-generation/plan.json), using pinned **Umans DeepSeek V4.1 Flash 1017, high effort**, with **a $0.09 USD total maximum**. Generation may share a checker model under the settled policy; it supplies no approval. Targets are **ser**, **llover**, and **arrepentirse**, 279 required uses each. These probe irregularity/auxiliary behavior, impersonal absence and pronominal clitic forms.

Each saved request is SHA-256 bound in the plan, includes all required uses and English glosses, and caps output including reasoning at 32,768 tokens. Conservative input accounting uses UTF-8 request bytes plus a 4,096-token framing reserve, with no cache discount. Total maximum estimated list-price spend is **$0.081443** before taxes or account-level charges. The $0.09 approval would authorize a single attempt at each named request only. No corpus-wide run, retries, automatic recharge, model substitution, linguistic exceptions or reduced coverage are included.

The [Umans model page](https://app.umans.ai/models/umans-deepseek-v4.1-flash) publishes $0.15 input / $0.60 output per million tokens and the pinned 1017 identity. The [provider API documentation](https://app.umans.ai/offers/code/docs) describes chat-completions routing and reasoning within the output cap. These facts do not establish account access or a successful request.

## Separate approval after generation

After retaining the three responses, inspect structural completeness and prepare ten blind checking jobs per structurally complete entry: five chunks each for **GPT-6.1 Sol, medium** and **Umans DeepSeek V4.1 Flash 1017, high**. Each chunk has at most 64 cells and an 8,192-token output cap, including reasoning. Checker prompts exclude generator identity/reasoning and all other review history. Cost these jobs against the **actual** generated content and request approval for their exact hashes before sending them. If generation truncates, keep the failure and propose smaller jobs; do not silently retry.

The [official GPT-6.1 Sol model page](https://developers.openai.com/api/docs/models/gpt-6.1-sol) lists $2 input / $10 output per million tokens. The tooling conservatively reserves $2.50 input to cover possible cache-write pricing, applies no cache discount, and rejects prepared requests approaching the 272K-input long-context threshold. Each OpenAI review chunk reserves $0.08192 for its full output cap plus its input bound; each Umans chunk reserves $0.0049152 plus input. The exact combined check estimate is unavailable until the candidate content exists. Reasoning may exhaust the cap before returning complete JSON; malformed/incomplete reviews cannot pass.

## Scaling decision after pilot

The intended full corpus has 10,291 entries and 2,871,189 cells. One generation request per entry would have a conservative maximum around **$280** under the current request/cap/rate assumptions. Ten checking requests per entry alone reserve roughly **$4,468** of output-token capacity across both models, plus input. These are upper-cap planning figures, **not expected invoices**; actual pilot usage is needed for a useful expected-cost estimate, chunk sizing, failure rate and correction budget. Do not authorize a full run from these projections. Record pilot usage, acceptance/disagreement rates, actual provider identities and saved-artifact memory/storage observations before proposing scale-up.

No maintainer exception or reduced-coverage approval has been requested or granted. The milestone remains in progress until full accepted artifacts and their build validation exist.
