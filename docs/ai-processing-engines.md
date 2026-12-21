# CINAI video-engine connections

CINAI remains the web application and API gateway. The four engines run as separate services; Vercel does not run their video-generation workers. CINAI stores only each engine's task reference and proxies the completed video through an authenticated project route.

## Configure service URLs

Set these variables in the CINAI backend environment (including Vercel):

| Variable | Service |
| --- | --- |
| `MONEYPRINTERTURBO_URL` | MoneyPrinterTurbo API base URL |
| `MONEYPRINTERTURBO_API_KEY` | API key configured in MoneyPrinterTurbo |
| `AGNES_VIDEO_URL` | Agnes API base URL |
| `AGNES_SERVICE_TOKEN` | Same token as Agnes `CINAI_SERVICE_TOKEN` |
| `SHORTDECK_URL` | ShortDeck API base URL |
| `SHORTDECK_SERVICE_TOKEN` | Same token as ShortDeck `CINAI_SERVICE_TOKEN` |
| `NARRATOAI_BRIDGE_URL` | NarratoAI bridge base URL |
| `NARRATOAI_BRIDGE_TOKEN` | Same token as the bridge `CINAI_BRIDGE_TOKEN` |

Use HTTPS URLs for services reachable over the public internet. Keep service tokens in the hosting provider's secret environment settings, not in source files or browser code.

Set `CINAI_SERVICE_TOKEN` on the Agnes and ShortDeck services. Their API routes require the matching token when it is configured. MoneyPrinterTurbo must have API-key authentication enabled. The NarratoAI bridge requires `CINAI_BRIDGE_TOKEN`.

## Run the NarratoAI bridge

The bridge uses NarratoAI's existing video-analysis, script-matching, voice, subtitle, and composition services. Configure NarratoAI's `config.toml` with its video and text LLM providers before starting the bridge.

From the NarratoAI project directory, install the updated dependencies and run one worker:

```powershell
uv sync
$env:CINAI_BRIDGE_TOKEN = "set-a-long-random-secret"
uv run uvicorn cinai_bridge:app --host 0.0.0.0 --port 8000
```

The bridge accepts only CINAI-authenticated requests. It analyzes an existing completed CINAI render, creates a review script, synthesizes narration, and returns the rendered video. Its task state is persisted in the NarratoAI task directory; jobs interrupted by a service restart are reported as failed.

## Use in CINAI

Open Studio → Tạo video to select an engine, enter a prompt, confirm external processing, and start the job. NarratoAI additionally needs a completed render from the selected project. Use Dựng & xuất phim to assemble approved scene assets, preview completed renders, and download the video or subtitles. CINAI does not charge its Credits for external jobs; an engine or its AI providers may charge separately.

Studio checks `/api/media/engine-capabilities` before allowing a job. Unconfigured engines are marked as unavailable and cannot be submitted; configure the matching URL and token above, then restart the backend and reload Studio.

Generated videos are streamed from the engine service rather than copied into CINAI storage. Keep the engine service and its task files available while users watch or download the result. ShortDeck exposes one current task/result, so starting a later ShortDeck task can make an older result unavailable.

The current CINAI storage implementation is local disk. On Vercel, local files are not guaranteed to persist or be available to another function instance; therefore NarratoAI needs shared persistent storage for source renders before it can be relied on in production. Configure a persistent object store or run the backend and bridge with shared storage before enabling that workflow for deployed projects.

## Using the engines before shared storage is available

Cloudflare R2 is optional. For local development, run CINAI and the selected engine on machines that can reach each other, and keep their storage directories intact. Configure the engine URL and token in the backend environment. This is suitable for testing, but it does not make Vercel's local disk persistent.

For a Vercel deployment, MoneyPrinterTurbo, Agnes, and ShortDeck can generate videos independently of a CINAI source render. Each engine still needs its own reachable HTTPS service and durable storage for its task files and results. CINAI streams the result from that service; it does not copy the video into CINAI storage. If an engine host uses ephemeral disk, its result may disappear after a restart.

Do not enable NarratoAI for deployed projects while CINAI renders are only on local disk. NarratoAI needs an existing completed render, and the current CINAI gateway reads that render from the backend's local storage before uploading it to the bridge. It is suitable for local testing when the backend can access the render file.

## Hosted video API providers

The Studio can also submit jobs directly to Replicate, fal.ai, Hugging Face Inference Providers, Runway, and Luma AI. Set the provider credentials as backend/Vercel environment variables; never put API keys in `studio.html` or commit them. After changing environment variables, restart the local backend or redeploy Vercel.

| Provider | API key variable | Model variable | Notes |
| --- | --- | --- | --- |
| Replicate | `REPLICATE_API_TOKEN` | `REPLICATE_VIDEO_MODEL` | Use a video model slug in `owner/model` form. Optional image input field name: `REPLICATE_VIDEO_IMAGE_FIELD` (default `image`). |
| fal.ai | `FAL_KEY` | `FAL_VIDEO_MODEL` | Set a queue endpoint/model ID whose input schema accepts `prompt`, `aspect_ratio`, and optionally `image_url`. |
| Hugging Face | `HF_TOKEN` | `HF_VIDEO_MODEL` | Choose a text-to-video model available through Inference Providers; image input is not enabled. Output is written to CINAI's local storage. |
| Runway | `RUNWAYML_API_SECRET` | `RUNWAY_VIDEO_MODEL` | Uses the Runway task API; check the model's availability and account billing before use. |
| Luma AI | `LUMA_API_KEY` | `LUMA_VIDEO_MODEL` | Uses the Dream Machine generations API. |

`backend/.env.example` lists the variable names. Replicate and fal.ai model IDs are deliberately left blank because their request fields depend on the exact model. For fal.ai, select a queue model with the expected input fields; if its schema differs, it will need a matching adapter rather than just a different key. The image-to-video field accepts a publicly reachable HTTPS image URL, not a local file or authenticated CINAI storage URL. Hugging Face currently supports text-to-video only in this integration.

These are not guaranteed free APIs. Provider credits, trials, model rates, and account eligibility change; the provider may charge for generation. CINAI does not deduct its own Credits. Confirm pricing and model input requirements with the provider before running a job. The Studio's external-processing confirmation must be checked for each request.

Provider documentation: [Replicate predictions](https://replicate.com/docs/topics/predictions/create-a-prediction), [fal queue API](https://fal.ai/docs/documentation/model-apis/inference/queue), [Hugging Face text-to-video](https://huggingface.co/docs/inference-providers/en/tasks/text-to-video), [Runway API](https://docs.dev.runwayml.com/api/), and [Luma API](https://docs.agents.lumalabs.ai/).

Replicate, fal.ai, Runway, and Luma jobs are polled asynchronously. Their output is streamed by redirecting the authenticated CINAI video route to the provider's HTTPS output URL; URLs may expire according to provider policy. Hugging Face generation runs synchronously and is limited to 150 seconds and 256 MB; its local output can disappear on Vercel or another ephemeral filesystem. Download generated videos promptly. Neither flow is a durable media archive, and successful submission is not proof that output will remain available.

## Known limitations and deferred work

| Engine | Current state | Limitation to resolve or verify |
| --- | --- | --- |
| MoneyPrinterTurbo | Gateway adapter is implemented. | No live service has been configured or verified. The engine must retain its task output while CINAI streams it. |
| Agnes | Gateway adapter and optional service-token protection are implemented. | No live service has been configured or verified. The full Agnes test suite needs its engine dependencies, including MoviePy. |
| ShortDeck | CINAI auto-runs the default workflow; server typecheck and unit tests pass. | It exposes one current task/result, so a later task can make an earlier result unavailable. Use durable service storage and avoid overlapping jobs until results are retained per job. |
| NarratoAI | Private bridge and task workflow are implemented. | Not verified with real provider credentials. It uses local task files, one worker, and requires a completed CINAI render; do not rely on it on Vercel until shared storage is implemented. |
| Replicate, fal.ai, Runway, Luma AI | Hosted API adapters are implemented. | Not live-verified. Model input schemas, availability, pricing, and signed output URL lifetime vary by model/account. |
| Hugging Face | Synchronous text-to-video adapter is implemented. | Not live-verified. The hosting function must permit a request up to 150 seconds; local output storage is ephemeral on Vercel. |

Deferred production work:

- Add a storage adapter for a private object store (R2, S3-compatible storage, or another provider) while preserving local disk for development.
- Store object keys instead of local `/storage/...` paths, and use short-lived signed access for private media.
- Update the NarratoAI path to read source renders from shared storage and persist its results there.
- Retain engine outputs by CINAI job ID instead of depending on a service's current task or local worker disk.
- Run end-to-end tests against deployed engine services and verify recovery after worker restarts.

Until that work is complete, use the engines for local testing or deploy them with durable storage. Do not treat successful engine-job submission as proof that a video will remain available after the engine restarts.
