// Neuron rates from https://developers.cloudflare.com/workers-ai/platform/pricing/ and the model pages, read 2026-12-02.
export interface ModelInfo { id: string; inPerM: number; outPerM: number; extra: Record<string, unknown>; }
export const EMBED_MODEL = "@cf/baai/bge-m3";
export const EMBED_PER_M = 1075;
export const MODELS: Record<string, ModelInfo> = {
  // Gemma 4 has a built-in thinking mode. Left on, its reasoning used the whole 400-token cap and every answer came back
  // empty (live evaluation 2026-12-06: 39 of 40 "unchecked", draft ""). Cloudflare's own example turns it off with
  // this key: https://developers.cloudflare.com/workers-ai/get-started/workers-wrangler/
  "@cf/google/gemma-4-26b-a4b-it": { id: "@cf/google/gemma-4-26b-a4b-it", inPerM: 9091, outPerM: 27273,
    extra: { chat_template_kwargs: { enable_thinking: false } } },
  // GLM-4.7-Flash is a reasoning model. https://developers.cloudflare.com/workers-ai/models/glm-4.7-flash/ lists
  // `chat_template_kwargs` (object, keys undocumented) and no reasoning_effort/thinking parameter. `enable_thinking: false`
  // is the key the GLM chat template reads; unverified on Workers AI, so extractText also strips <think> blocks and the
  // evaluation (spec section 7 item 4) must measure output tokens before this model is chosen.
  "@cf/zai-org/glm-4.7-flash": { id: "@cf/zai-org/glm-4.7-flash", inPerM: 5500, outPerM: 36364,
    extra: { chat_template_kwargs: { enable_thinking: false } } },
};
export const MAX_OUTPUT_TOKENS = 400;

export function estimateNeurons(model: ModelInfo, inputChars: number, outputTokens: number): number {
  const inTok = Math.ceil(inputChars / 4);
  return Math.ceil((inTok * model.inPerM + outputTokens * model.outPerM) / 1e6 + (inTok * EMBED_PER_M) / 1e6);
}

/** Embedding cost alone (one query embedding). */
export const estimateEmbedNeurons = (inputChars: number): number => Math.ceil((Math.ceil(inputChars / 4) * EMBED_PER_M) / 1e6);
/** Generation cost alone: the prompt plus the output cap, assuming the model used the whole cap. */
export const estimateGenNeurons = (model: ModelInfo, inputChars: number, outputTokens: number): number =>
  Math.ceil((Math.ceil(inputChars / 4) * model.inPerM + outputTokens * model.outPerM) / 1e6);
