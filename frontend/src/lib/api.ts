/**
 * Every call to the GovAssist backend goes through this file, so pages never build URLs,
 * headers or error handling themselves.
 */
import { readSse } from "./sse";
import type {
  Answers,
  Application,
  ApplicationUpdate,
  AssistantAnswer,
  AssistantQuestion,
  Category,
  Checklist,
  Citation,
  ErrorBody,
  Journey,
  JourneyCreate,
  JourneyPlan,
  Lang,
  PlanRequest,
  Reminder,
  ReminderCreate,
  Service,
  ServiceList,
  Session,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);

/** An error in the contract's shape; `message` is safe to show to citizens. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as ErrorBody;
    return new ApiError(res.status, body.error.code, body.error.message);
  } catch {
    return new ApiError(res.status, "internal_error", "Something went wrong.");
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers },
    });
  } catch {
    throw new ApiError(0, "offline", "Can't reach GovAssist. Check your connection.");
  }
  if (!res.ok) throw await toApiError(res);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

const json = (body: unknown) => JSON.stringify(body);

// ---------- catalogue ----------

// The catalogue changes rarely, so each answer is kept for a while: going back to a page, or
// switching category, shows it at once instead of waiting for the database again.
const CATALOGUE_TTL_MS = 10 * 60 * 1000;
const catalogue = new Map<string, { at: number; value: Promise<unknown> }>();

function cached<T>(path: string): Promise<T> {
  const hit = catalogue.get(path);
  if (hit && Date.now() - hit.at < CATALOGUE_TTL_MS) return hit.value as Promise<T>;
  const value = request<T>(path);
  catalogue.set(path, { at: Date.now(), value });
  value.catch(() => catalogue.delete(path)); // don't keep failures: the next try asks again
  return value;
}

export const getCategories = async (lang: Lang) =>
  (await cached<{ items: Category[] }>(`/api/categories?lang=${lang}`)).items;

export function searchServices(lang: Lang, q = "", category = "") {
  const params = new URLSearchParams({ lang, limit: "50" });
  if (q) params.set("q", q);
  if (category) params.set("category", category);
  return cached<ServiceList>(`/api/services?${params}`);
}

export const getService = (slug: string, lang: Lang) =>
  cached<Service>(`/api/services/${encodeURIComponent(slug)}?lang=${lang}`);

/** Starts loading the catalogue in the background, so the Services page opens instantly. */
export function prefetchCatalogue(lang: Lang) {
  getCategories(lang).catch(() => {});
  searchServices(lang).catch(() => {});
}

export const buildChecklist = (slug: string, answers: Answers, lang: Lang) =>
  request<Checklist>(`/api/services/${encodeURIComponent(slug)}/checklist?lang=${lang}`, {
    method: "POST",
    body: json({ answers }),
  });

// ---------- anonymous session (no login) ----------

const TOKEN_KEY = "govassist.session";

async function newSession(): Promise<string> {
  const session = await request<Session>("/api/sessions", { method: "POST" });
  localStorage.setItem(TOKEN_KEY, session.token);
  return session.token;
}

/** Calls an endpoint that needs the session; creates one (or a new one if expired) as needed. */
async function authed<T>(path: string, init: RequestInit = {}): Promise<T> {
  const call = (token: string) =>
    request<T>(path, { ...init, headers: { ...init.headers, Authorization: `Bearer ${token}` } });
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return call(await newSession());
  try {
    return await call(token);
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return call(await newSession());
    throw e;
  }
}

export const hasSession = () => !!localStorage.getItem(TOKEN_KEY);

// ---------- saved journeys ----------

export const listApplications = async () =>
  (await authed<{ items: Application[] }>("/api/applications")).items;

export const getApplication = (id: string) => authed<Application>(`/api/applications/${id}`);

export const createApplication = (service_slug: string, answers: Answers) =>
  authed<Application>("/api/applications", {
    method: "POST",
    body: json({ service_slug, answers }),
  });

export const updateApplication = (id: string, update: ApplicationUpdate) =>
  authed<Application>(`/api/applications/${id}`, { method: "PATCH", body: json(update) });

export const deleteApplication = (id: string) =>
  authed<void>(`/api/applications/${id}`, { method: "DELETE" });

// ---------- journey planner (GA-048) ----------

/** Which services, in which order, for a goal. Saves nothing; no session needed. */
export const planJourney = (body: PlanRequest, lang: Lang) =>
  request<JourneyPlan>(`/api/journeys/plan?lang=${lang}`, { method: "POST", body: json(body) });

/** Saves the plan: one application per step, later steps locked until earlier ones are done. */
export const createJourney = (body: JourneyCreate) =>
  authed<Journey>("/api/journeys", { method: "POST", body: json(body) });

export const addReminder = (id: string, reminder: ReminderCreate) =>
  authed<Reminder>(`/api/applications/${id}/reminders`, {
    method: "POST",
    body: json(reminder),
  });

export const cancelReminder = (id: string, reminderId: string) =>
  authed<void>(`/api/applications/${id}/reminders/${reminderId}`, { method: "DELETE" });

// ---------- assistant (streaming) ----------

export type StreamHandlers = {
  onToken: (text: string) => void;
  onCitations: (citations: Citation[]) => void;
};

/**
 * Asks the assistant and streams the answer: tokens first, then citations, then the final
 * answer (resolved). Errors before or during the stream throw an ApiError.
 */
export async function askAssistant(
  question: AssistantQuestion,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<AssistantAnswer> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/assistant/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: json(question),
      signal,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError(0, "offline", "Can't reach GovAssist. Check your connection.");
  }
  if (!res.ok || !res.body) throw await toApiError(res);

  for await (const { event, data } of readSse(res.body)) {
    if (event === "token") handlers.onToken((data as { text: string }).text);
    else if (event === "citations") handlers.onCitations((data as { citations: Citation[] }).citations);
    else if (event === "done") return data as AssistantAnswer;
    else if (event === "error") {
      const err = (data as ErrorBody).error;
      throw new ApiError(503, err.code, err.message);
    }
  }
  throw new ApiError(503, "upstream_unavailable", "The answer was cut off. Please try again.");
}
