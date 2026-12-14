/**
 * Shared/common frontend utilities for Guideline Assistant.
 * Contains API types, config, fetch helpers, DOM helpers, and safe rendering utilities.
 */

export const APP_NAME = "Guideline Assistant";

/** Backend base URL (Flask dev server). */
export const API_BASE_URL = "http://127.0.0.1:5000";

export const DEFAULT_TIMEOUT_MS = 180_000;

/* ---------------------------------- */
/* API types                          */
/* ---------------------------------- */

export type Source = {
  document: string;
  chapter: string;
  section: string | null;
  heading: string;
  page: string;
  citation: string;
};

export type AskSource = Source & {
  excerpt: string;
  quote_start: number;
  quote_end: number;
};

export type AskAnswered = {
  ok: true;
  status: "answered";
  question: string;
  answer: string;
  quote: string;
  source: AskSource;
};

export type AskRefused = {
  ok: true;
  status: "refused";
  question: string;
  reason: "not_covered" | "unverified";
  message: string;
};

export type AskResponse = AskAnswered | AskRefused;

export type Flag = {
  name: string;
  match: string;
  match_start: number;
  match_end: number;
  quote: string;
  source: Source;
};

export type CheckResult = {
  ok: true;
  status: "completed";
  description: string;
  flags_found: number;
  flags: Flag[];
  dropped: number;
  sections_searched: string[];
};

export type ApiErrorBody = {
  ok: false;
  error: {
    code: "bad_request" | "busy" | "internal" | string;
    message: string;
  };
};

export type ApiResult<T> = T | ApiErrorBody;

export function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  if (v.ok !== false || !v.error || typeof v.error !== "object") return false;
  const err = v.error as Record<string, unknown>;
  return typeof err.code === "string" && typeof err.message === "string";
}

export function isAskAnswered(value: unknown): value is AskAnswered {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return v.ok === true && v.status === "answered" && typeof v.answer === "string";
}

export function isAskRefused(value: unknown): value is AskRefused {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return v.ok === true && v.status === "refused" && typeof v.reason === "string";
}

export function isCheckResult(value: unknown): value is CheckResult {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return v.ok === true && v.status === "completed" && Array.isArray(v.flags);
}

/* ---------------------------------- */
/* Request helper                     */
/* ---------------------------------- */

export class ApiRequestError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(message: string, options: { status: number; code: string; details?: unknown }) {
    super(message);
    this.name = "ApiRequestError";
    this.status = options.status;
    this.code = options.code;
    this.details = options.details;
  }
}

export type PostJsonOptions = {
  timeoutMs?: number;
  signal?: AbortSignal;
};

export async function postJson<TResponse>(
  path: string,
  body: unknown,
  options: PostJsonOptions = {},
): Promise<TResponse> {
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(new DOMException("Request timed out", "TimeoutError")), timeoutMs);

  const onAbort = () => controller.abort(options.signal?.reason);
  if (options.signal) {
    if (options.signal.aborted) controller.abort(options.signal.reason);
    else options.signal.addEventListener("abort", onAbort, { once: true });
  }

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });

    const rawText = await response.text();
    let data: unknown = null;
    if (rawText) {
      try {
        data = JSON.parse(rawText);
      } catch {
        // Non-JSON response; keep raw text for diagnostics.
        data = null;
      }
    }

    if (!response.ok) {
      if (isApiErrorBody(data)) {
        throw new ApiRequestError(data.error.message, {
          status: response.status,
          code: data.error.code,
          details: data,
        });
      }
      const message =
        (data && typeof data === "object" && typeof (data as Record<string, unknown>).message === "string"
          ? String((data as Record<string, unknown>).message)
          : rawText.trim()) || `Request failed (${response.status})`;
      throw new ApiRequestError(message, {
        status: response.status,
        code: "http_error",
        details: data ?? rawText,
      });
    }

    if (data === null) {
      throw new ApiRequestError("The server returned an empty or invalid response.", {
        status: response.status,
        code: "invalid_response",
        details: rawText,
      });
    }

    return data as TResponse;
  } catch (error) {
    if (error instanceof ApiRequestError) throw error;

    if (error instanceof DOMException && (error.name === "AbortError" || error.name === "TimeoutError")) {
      const timedOut = error.name === "TimeoutError" || controller.signal.reason instanceof DOMException;
      throw new ApiRequestError(
        timedOut ? "The request took too long. Please try again." : "The request was cancelled.",
        { status: 0, code: timedOut ? "timeout" : "aborted", details: error },
      );
    }

    if (error instanceof TypeError) {
      // fetch() network failures surface as TypeError in browsers.
      throw new ApiRequestError("Could not reach the server. Check your connection and try again.", {
        status: 0,
        code: "network_error",
        details: error,
      });
    }

    throw new ApiRequestError("Something went wrong. Please try again.", {
      status: 0,
      code: "unknown_error",
      details: error,
    });
  } finally {
    window.clearTimeout(timeoutId);
    if (options.signal) options.signal.removeEventListener("abort", onAbort);
  }
}

export function postAsk(question: string, options?: PostJsonOptions): Promise<AskResponse> {
  return postJson<AskResponse>("/api/ask", { question }, options);
}

export function postCheck(description: string, options?: PostJsonOptions): Promise<CheckResult> {
  return postJson<CheckResult>("/api/check", { description }, options);
}

/* ---------------------------------- */
/* DOM helpers                        */
/* ---------------------------------- */

export function getRequiredElement<T extends HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) {
    throw new Error(`Missing required element: #${id}`);
  }
  return el as T;
}

export function queryRequiredElement<T extends Element>(root: ParentNode, selector: string): T {
  const el = root.querySelector(selector);
  if (!el) {
    throw new Error(`Missing required element: ${selector}`);
  }
  return el as T;
}

export function show(element: HTMLElement): void {
  element.classList.remove("is-hidden");
}

export function hide(element: HTMLElement): void {
  element.classList.add("is-hidden");
}

export function setHidden(element: HTMLElement, hidden: boolean): void {
  element.classList.toggle("is-hidden", hidden);
}

export function setText(element: HTMLElement, text: string): void {
  element.textContent = text;
}

export function clearChildren(element: HTMLElement): void {
  element.replaceChildren();
}

/** Renders plain text as a single text node (safe). */
export function renderPlainText(container: HTMLElement, text: string): void {
  clearChildren(container);
  container.append(document.createTextNode(text));
}

export function scrollIntoViewIfNeeded(element: HTMLElement): void {
  const rect = element.getBoundingClientRect();
  const inView = rect.top >= 0 && rect.bottom <= window.innerHeight;
  if (!inView) element.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/* ---------------------------------- */
/* Safe highlighting (offset-based)   */
/* ---------------------------------- */

export type HighlightRange = {
  start: number;
  end: number;
  className?: string;
  mark?: boolean;
};

function normalizeRanges(textLength: number, ranges: HighlightRange[]): HighlightRange[] {
  const valid = ranges
    .filter((r) => Number.isFinite(r.start) && Number.isFinite(r.end))
    .map((r) => ({
      start: Math.max(0, Math.min(textLength, Math.trunc(r.start))),
      end: Math.max(0, Math.min(textLength, Math.trunc(r.end))),
      className: r.className ?? "hl",
      mark: r.mark ?? true,
    }))
    .filter((r) => r.end > r.start)
    .sort((a, b) => a.start - b.start || a.end - b.end);

  // Drop overlaps (API says flags never overlap; keep defensive).
  const nonOverlapping: HighlightRange[] = [];
  let lastEnd = -1;
  for (const range of valid) {
    if (range.start < lastEnd) continue;
    nonOverlapping.push(range);
    lastEnd = range.end;
  }
  return nonOverlapping;
}

/**
 * Render text with highlighted ranges using DOM nodes (no innerHTML).
 * Offsets must match JS string indices (as provided by the API).
 */
export function renderTextWithHighlights(
  container: HTMLElement,
  text: string,
  ranges: HighlightRange[],
): void {
  clearChildren(container);
  const safeRanges = normalizeRanges(text.length, ranges);

  let cursor = 0;
  for (const range of safeRanges) {
    if (range.start > cursor) {
      container.append(document.createTextNode(text.slice(cursor, range.start)));
    }

    const chunk = text.slice(range.start, range.end);
    if (range.mark === false) {
      const span = document.createElement("span");
      if (range.className) span.className = range.className;
      span.textContent = chunk;
      container.append(span);
    } else {
      const mark = document.createElement("mark");
      mark.className = range.className ?? "hl";
      mark.textContent = chunk;
      container.append(mark);
    }

    cursor = range.end;
  }

  if (cursor < text.length) {
    container.append(document.createTextNode(text.slice(cursor)));
  }
}

export function renderExcerptWithQuote(
  container: HTMLElement,
  excerpt: string,
  quoteStart: number,
  quoteEnd: number,
): void {
  renderTextWithHighlights(container, excerpt, [
    { start: quoteStart, end: quoteEnd, className: "hl" },
  ]);
}

export function renderDescriptionWithFlags(
  container: HTMLElement,
  description: string,
  flags: Pick<Flag, "match_start" | "match_end">[],
): void {
  renderTextWithHighlights(
    container,
    description,
    flags.map((flag) => ({
      start: flag.match_start,
      end: flag.match_end,
      className: "flag",
    })),
  );
}

/* ---------------------------------- */
/* UI helpers                         */
/* ---------------------------------- */

export function setButtonLoading(
  button: HTMLButtonElement,
  isLoading: boolean,
  loadingLabel = "Loading...",
): void {
  if (isLoading) {
    if (!button.dataset.originalLabel) {
      button.dataset.originalLabel = button.textContent?.trim() || "";
    }
    button.disabled = true;
    button.textContent = loadingLabel;
    button.setAttribute("aria-busy", "true");
    return;
  }

  button.disabled = false;
  button.textContent = button.dataset.originalLabel || button.textContent || "";
  button.removeAttribute("aria-busy");
}

export function showErrorMessage(container: HTMLElement, messageElement: HTMLElement, message: string): void {
  setText(messageElement, message);
  show(container);
}

export async function copyTextToClipboard(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }

  // Fallback for older browsers / insecure contexts.
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "true");
  textarea.style.position = "absolute";
  textarea.style.left = "-9999px";
  document.body.append(textarea);
  textarea.select();
  const ok = document.execCommand("copy");
  textarea.remove();
  if (!ok) throw new Error("Copy failed");
}

export function getErrorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  if (error instanceof ApiRequestError) return error.message;
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

/* ---------------------------------- */
/* Session persistence helpers        */
/* ---------------------------------- */

export function saveSessionState<T>(key: string, value: T): void {
  try {
    sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage errors (private mode/quota restrictions).
  }
}

export function loadSessionState<T>(key: string): T | null {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return null;
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function clearSessionState(key: string): void {
  try {
    sessionStorage.removeItem(key);
  } catch {
    // Ignore storage errors.
  }
}
