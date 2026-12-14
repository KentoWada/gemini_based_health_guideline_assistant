import {
  clearChildren,
  getErrorMessage,
  getRequiredElement,
  hide,
  isCheckResult,
  postCheck,
  renderDescriptionWithFlags,
  renderPlainText,
  setButtonLoading,
  setText,
  show,
  showErrorMessage,
} from "./script";
import type { Flag } from "./script";

type CheckState = "empty" | "loading" | "completed" | "error";

const form = getRequiredElement<HTMLFormElement>("check_form");
const descriptionInput = getRequiredElement<HTMLTextAreaElement>("patient_description");
const submitBtn = getRequiredElement<HTMLButtonElement>("check_submit_btn");

const emptyState = getRequiredElement<HTMLElement>("check_empty_state");
const loadingState = getRequiredElement<HTMLElement>("check_loading_state");
const errorState = getRequiredElement<HTMLElement>("check_error_state");
const resultState = getRequiredElement<HTMLElement>("check_result_state");

const errorMessageEl = getRequiredElement<HTMLElement>("check_error_message");
const retryBtn = getRequiredElement<HTMLButtonElement>("check_retry_btn");

const totalFindingsText = getRequiredElement<HTMLElement>("total_findings_text");
const totalFindingsBanner = getRequiredElement<HTMLElement>("total_findings");
const highlightedTextEl = getRequiredElement<HTMLElement>("highlighted_text");
const noFlagsState = getRequiredElement<HTMLElement>("no_flags_state");
const flagsList = getRequiredElement<HTMLElement>("flags_list");
const sectionsSearchedWrap = getRequiredElement<HTMLElement>("sections_searched_wrap");
const sectionsSearchedList = getRequiredElement<HTMLElement>("sections_searched_list");

let lastDescription = "";
let activeController: AbortController | null = null;

function setState(state: CheckState): void {
  hide(emptyState);
  hide(loadingState);
  hide(errorState);
  hide(resultState);

  switch (state) {
    case "empty":
      show(emptyState);
      break;
    case "loading":
      show(loadingState);
      break;
    case "completed":
      show(resultState);
      break;
    case "error":
      show(errorState);
      break;
  }
}

function setFormBusy(isBusy: boolean): void {
  setButtonLoading(submitBtn, isBusy, "Checking the guideline...");
  descriptionInput.disabled = isBusy;
}

function normalizeDescription(raw: string): string {
  return raw.trim();
}

function showLocalError(message: string): void {
  showErrorMessage(errorState, errorMessageEl, message);
  hide(emptyState);
  hide(loadingState);
  hide(resultState);
}

function pluralizeFlags(count: number): string {
  return count === 1 ? "1 red flag found in this description" : `${count} red flags found in this description`;
}

function renderSectionsSearched(sections: string[]): void {
  clearChildren(sectionsSearchedList);

  if (!sections.length) {
    hide(sectionsSearchedWrap);
    return;
  }

  for (const section of sections) {
    const li = document.createElement("li");
    li.textContent = section;
    sectionsSearchedList.append(li);
  }

  show(sectionsSearchedWrap);
}

function createFlagCard(flag: Flag): HTMLElement {
  const article = document.createElement("article");
  article.className = "flag-item";

  const title = document.createElement("p");
  title.className = "flag-item-title";
  title.textContent = flag.name;

  const meta = document.createElement("p");
  meta.className = "flag-item-meta";
  meta.textContent = `Listed in ${flag.source.citation}`;

  const quote = document.createElement("p");
  quote.className = "flag-item-quote";
  quote.textContent = flag.quote;

  article.append(title, meta, quote);
  return article;
}

function renderFlags(flags: Flag[]): void {
  clearChildren(flagsList);

  if (flags.length === 0) {
    show(noFlagsState);
    hide(flagsList);
    setText(totalFindingsText, "No red flags found in this description");
    totalFindingsBanner.classList.add("flag-banner-muted");
    return;
  }

  hide(noFlagsState);
  show(flagsList);
  totalFindingsBanner.classList.remove("flag-banner-muted");
  setText(totalFindingsText, pluralizeFlags(flags.length));

  for (const flag of flags) {
    flagsList.append(createFlagCard(flag));
  }
}

function renderCompleted(description: string, flags: Flag[], sectionsSearched: string[]): void {
  renderDescriptionWithFlags(highlightedTextEl, description, flags);
  renderFlags(flags);
  renderSectionsSearched(sectionsSearched);
  setState("completed");
}

async function runCheck(descriptionRaw: string): Promise<void> {
  const description = normalizeDescription(descriptionRaw);
  if (!description) {
    showLocalError("Please enter a simulated patient description.");
    descriptionInput.focus();
    return;
  }

  if (activeController) activeController.abort();
  const controller = new AbortController();
  activeController = controller;

  lastDescription = description;
  descriptionInput.value = description;
  setFormBusy(true);
  setState("loading");

  try {
    const result = await postCheck(description, { signal: controller.signal });

    if (isCheckResult(result)) {
      const flags = Array.isArray(result.flags) ? result.flags : [];
      const sections = Array.isArray(result.sections_searched) ? result.sections_searched : [];
      // Use the returned description for highlighting so offsets match.
      renderCompleted(result.description || description, flags, sections);
      return;
    }

    showLocalError("The server returned an unexpected response. Please try again.");
  } catch (error) {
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
  void runCheck(descriptionInput.value);
});

retryBtn.addEventListener("click", () => {
  if (lastDescription) {
    void runCheck(lastDescription);
    return;
  }
  if (descriptionInput.value.trim()) {
    void runCheck(descriptionInput.value);
    return;
  }
  descriptionInput.focus();
});

// Initial state
renderPlainText(highlightedTextEl, "");
clearChildren(flagsList);
renderSectionsSearched([]);
setState("empty");
