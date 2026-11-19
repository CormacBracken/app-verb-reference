# Generation authorization and pilot scope

Prepared 18 November 2026; routing updated following the user's instruction to use the existing GPT account. The user approved paid Umans generation and generation through GPT-6.1 on the existing account. Corpus generation is now underway; no linguistic approval follows from this authorization. The Umans key is read from the user-supplied workspace-root `.env` without sourcing it or printing it. A read-only authenticated model-list request succeeded and listed the pinned model. GPT uses the existing Codex ChatGPT login; a tiny GPT-6.1 Sol/medium account probe succeeded. These probes do not constitute corpus review or linguistic approval.

## Concrete first approval

The initial authorization was recorded for **the three saved candidate-generation jobs** in [the exact plan](../../../corpus/pilot-generation/plan.json), using pinned **Umans DeepSeek V4.1 Flash 1017, high effort**, with **a $0.09 USD total maximum**. Generation supplies no approval. Targets are **ser**, **llover**, and **arrepentirse**, 279 required uses each, probing irregularity/auxiliary behavior, impersonal absence and pronominal forms.

Each saved request is SHA-256 bound in the plan, includes all required uses and English glosses, and caps output including reasoning at 32,768 tokens. Conservative input accounting uses UTF-8 request bytes plus a 4,096-token framing reserve, without cache discounts. Total maximum estimated list-price spend is **$0.08144325** before taxes or account-level charges. The $0.09 approval authorizes a single attempt at each named request only. No corpus-wide run, retries, automatic recharge, model substitution, linguistic exceptions or reduced coverage are included.

The [Umans model page](https://app.umans.ai/models/umans-deepseek-v4.1-flash) publishes $0.15 input / $0.60 output per million tokens. The [provider API documentation](https://app.umans.ai/offers/code/docs) describes chat-completions routing and reasoning within the output cap. Credit availability remains to be established by actual use; a model-list response does not prove a funded balance.

## Chunked generation after truncation

All three whole-entry Umans responses hit their 32,768-token cap. Their reported usage corresponds to **$0.0649869** at published list rates. The final responses are retained as failures, without model reasoning. They supplied no complete candidate or approval.

Under the user's explicit generation authorization, the next plan uses five GPT account requests for **ser** and ten Umans requests for **llover/arrepentirse**, each covering at most 64 uses. Its exact Umans reservation is **$0.22164330** under a conservative $0.35 batch cap; account allowances/credits apply to GPT. See [the chunked plan](../../../corpus/generation-pilot/plan.json). This changes request sizing after a transport/output-limit failure; it does not retry a failed linguistic judgment until it passes.

## Separate checking stage

After retaining the three responses, inspect structural completeness and prepare ten blind checking jobs per complete entry: five chunks each for **GPT-6.1 Sol, medium**, using the **existing ChatGPT login**, and **Umans DeepSeek V4.1 Flash 1017, high**, using the local key. Each chunk has at most 64 cells. Checker prompts exclude generator identity/reasoning and all other review history. Bind checking authorization to the actual candidate requests before sending. If generation truncates, keep the failure and propose smaller jobs; do not silently retry.

GPT runs in fresh ephemeral Codex processes with repository context, user configuration and optional tools disabled. No OpenAI API key is needed or used. GPT usage consumes the existing account's allowances/credits; a zero API-dollar reservation in the job plan is not a promise of free or unlimited account usage. Codex CLI does not provide an explicit per-request output-token cap here. See [official account authentication](https://learn.chatgpt.com/docs/auth) and [Codex configuration](https://learn.chatgpt.com/docs/config-file/config-reference).

The initial Umans checking plan capped output including reasoning at 8,192 tokens and reserved $0.0049152 for output plus input. Its authorized 19 November execution demonstrated that cap was too small; new reviews default to 32,768 tokens. See [the concrete retry proposal](umans-review-results.md). Exact Umans checking costs will be available once candidate content exists. Malformed, uncertain or incomplete reviews cannot pass.

## Scaling after pilot

The intended full corpus has 10,291 entries and 2,871,189 cells. One generation request per entry has a conservative maximum around **$280** under current assumptions. Five Umans checking requests per entry reserve roughly **$253** of output-token capacity, plus input. These are upper-cap planning figures, not expected invoices; actual pilot usage is needed for chunk sizing, corrections and a useful expected-cost estimate. GPT account allowance/credit usage also needs measurement, rather than an OpenAI API-price projection.

Do not authorize full runs from these figures. Record pilot usage, provider identity/routing, disagreement rates and saved-artifact memory/storage observations before proposing scale-up. No maintainer exception or reduced-coverage approval has been requested or granted. The milestone remains in progress until accepted full-coverage artifacts and their build validation exist.
