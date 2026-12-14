import {
  getErrorMessage,
  getRequiredElement,
  hide,
  isAskAnswered,
  isAskRefused,
  loadSessionState,
  postAsk,
  renderExcerptWithQuote,
  renderPlainText,
  saveSessionState,
  setButtonLoading,
  setText,
  show,
  showErrorMessage,
  copyTextToClipboard,
} from "./script";
import type { AskAnswered, AskRefused } from "./script";

type AskState = "empty" | "loading" | "answered" | "refused" | "error";

const ASK_STATE_KEY = "ga.ask.state.v1";

type SavedAskState =
  | { version: 1; status: "answered"; question: string; result: AskAnswered }
  | { version: 1; status: "refused"; question: string; result: AskRefused };

const form = getRequiredElement<HTMLFormElement>("ask_form");
const questionInput = getRequiredElement<HTMLTextAreaElement>("question_input");
const submitBtn = getRequiredElement<HTMLButtonElement>("ask_submit_btn");
const exampleChips = Array.from(document.querySelectorAll<HTMLButtonElement>(".chip[data-question]"));

const emptyState = getRequiredElement<HTMLElement>("empty_state");
const loadingState = getRequiredElement<HTMLElement>("loading_state");
const answerState = getRequiredElement<HTMLElement>("answer_state");
const refusedState = getRequiredElement<HTMLElement>("rejected_question_card");
const errorState = getRequiredElement<HTMLElement>("error_state");

const askedMeta = getRequiredElement<HTMLElement>("asked_meta");
const askedReflection = getRequiredElement<HTMLElement>("asked_reflection");
const answerEl = getRequiredElement<HTMLElement>("answer");
const quotationEl = getRequiredElement<HTMLElement>("quotation");
const sourceRefEl = getRequiredElement<HTMLElement>("source_ref");
const sourceTextEl = getRequiredElement<HTMLElement>("source_text");

const copyCitationBtn = getRequiredElement<HTMLButtonElement>("copy_citation_btn");
const copyStatus = getRequiredElement<HTMLElement>("copy_status");
const rephraseBtn = getRequiredElement<HTMLButtonElement>("rephrase_btn");
const retryBtn = getRequiredElement<HTMLButtonElement>("retry_btn");
const errorMessageEl = getRequiredElement<HTMLElement>("error_message");
const refusalMessageEl = getRequiredElement<HTMLElement>("refusal_message");

let lastQuestion = "";
let activeController: AbortController | null = null;
let currentCitation = "";

function setState(state: AskState): void {
  hide(emptyState);
  hide(loadingState);
  hide(answerState);
  hide(refusedState);
  hide(errorState);

  switch (state) {
    case "empty":
      show(emptyState);
      break;
    case "loading":
      show(loadingState);
      break;
    case "answered":
      show(answerState);
      break;
    case "refused":
      show(refusedState);
      break;
    case "error":
      show(errorState);
      break;
  }
}

function clearCopyStatus(): void {
  setText(copyStatus, "");
  hide(copyStatus);
}

function showCopyStatus(message: string): void {
  setText(copyStatus, message);
  show(copyStatus);
}

function resetOutputs(): void {
  setText(askedReflection, "");
  setText(answerEl, "");
  setText(quotationEl, "");
  setText(sourceRefEl, "");
  renderPlainText(sourceTextEl, "");
  currentCitation = "";
  clearCopyStatus();
  hide(askedMeta);
}

function setFormBusy(isBusy: boolean): void {
  setButtonLoading(submitBtn, isBusy, "Searching the guideline...");
  questionInput.disabled = isBusy;
  for (const chip of exampleChips) chip.disabled = isBusy;
}

function normalizeQuestion(raw: string): string {
  return raw.trim();
}

function showLocalError(message: string): void {
  resetOutputs();
  showErrorMessage(errorState, errorMessageEl, message);
  setState("error");
}

function renderAnswered(result: AskAnswered, question: string): void {
  resetOutputs();
  setText(askedReflection, result.question || question);
  setText(answerEl, result.answer);
  setText(quotationEl, `“${result.quote}”`);
  setText(sourceRefEl, result.source.citation);
  renderExcerptWithQuote(sourceTextEl, result.source.excerpt, result.source.quote_start, result.source.quote_end);
  currentCitation = result.source.citation;
  show(askedMeta);
  setState("answered");
}

function renderRefused(result: AskRefused): void {
  resetOutputs();
  const message =
    result.reason === "unverified"
      ? "We found a possible answer, but we could not verify an exact quote from UCG 2023. Try rephrasing, or check the full guideline or a senior colleague."
      : "We couldn’t find this in UCG 2023, so we won’t guess. Try rephrasing, or check the full guideline or a senior colleague.";
  setText(refusalMessageEl, message);
  setState("refused");
}

function saveAskState(state: SavedAskState): void {
  saveSessionState(ASK_STATE_KEY, state);
}

function restoreAskState(): void {
  const saved = loadSessionState<SavedAskState>(ASK_STATE_KEY);
  if (!saved || saved.version !== 1) return;

  if (saved.status === "answered" && isAskAnswered(saved.result)) {
    const question = saved.question || saved.result.question || "";
    questionInput.value = question;
    lastQuestion = question;
    renderAnswered(saved.result, question);
    return;
  }

  if (saved.status === "refused" && isAskRefused(saved.result)) {
    const question = saved.question || saved.result.question || "";
    questionInput.value = question;
    lastQuestion = question;
    renderRefused(saved.result);
  }
}

async function runAsk(questionRaw: string): Promise<void> {
  const question = normalizeQuestion(questionRaw);
  if (!question) {
    showLocalError("Please enter a question.");
    questionInput.focus();
    return;
  }

  // Cancel any in-flight request.
  if (activeController) activeController.abort();
  const controller = new AbortController();
  activeController = controller;

  lastQuestion = question;
  questionInput.value = question;
  resetOutputs();
  setFormBusy(true);
  setState("loading");

  try {
    const result = await postAsk(question, { signal: controller.signal });

    // Ignore stale responses from an older request.
    if (activeController !== controller) return;

    if (isAskAnswered(result)) {
      renderAnswered(result, question);
      saveAskState({ version: 1, status: "answered", question, result });
      return;
    }

    if (isAskRefused(result)) {
      renderRefused(result);
      saveAskState({ version: 1, status: "refused", question, result });
      return;
    }

    showLocalError("The server returned an unexpected response. Please try again.");
  } catch (error) {
    if (activeController !== controller) return;
    const message = getErrorMessage(error);
    if (message === "The request was cancelled.") return;
    showLocalError(message);
  } finally {
    if (activeController === controller) {
      setFormBusy(false);
      activeController = null;
    }
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  void runAsk(questionInput.value);
});

for (const chip of exampleChips) {
  chip.addEventListener("click", () => {
    const question = chip.dataset.question;
    if (!question) return;
    questionInput.value = question;
    void runAsk(question);
  });
}

copyCitationBtn.addEventListener("click", async () => {
  if (!currentCitation) return;
  try {
    await copyTextToClipboard(currentCitation);
    showCopyStatus("Citation copied.");
    window.setTimeout(clearCopyStatus, 1800);
  } catch {
    showCopyStatus("Could not copy citation.");
  }
});

rephraseBtn.addEventListener("click", () => {
  questionInput.focus();
  questionInput.select();
});

retryBtn.addEventListener("click", () => {
  const value = lastQuestion || questionInput.value;
  if (!value.trim()) {
    questionInput.focus();
    return;
  }
  void runAsk(value);
});

// Initial state
resetOutputs();
setState("empty");
restoreAskState();
