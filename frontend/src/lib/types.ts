// Short names for the types generated from docs/openapi.yaml (`npm run gen:api`).
// Never edit api-schema.ts by hand: change the contract and regenerate.
import type { components } from "./api-schema";

type S = components["schemas"];

export type Lang = S["Lang"];
export type Category = S["Category"];
export type ServiceSummary = S["ServiceSummary"];
export type ServiceList = S["ServiceList"];
export type Service = S["Service"];
export type Question = S["Question"];
export type Answers = S["Answers"];
export type Checklist = S["Checklist"];
export type Office = S["Office"];
export type Session = S["Session"];
export type Application = S["Application"];
export type ApplicationUpdate = S["ApplicationUpdate"];
export type ApplicationStatus = S["ApplicationStatus"];
export type ReminderCreate = S["ReminderCreate"];
export type Reminder = S["Reminder"];
export type ChatTurn = S["ChatTurn"];
export type AssistantQuestion = S["AssistantQuestion"];
export type AssistantAnswer = S["AssistantAnswer"];
export type Citation = S["Citation"];
export type ErrorBody = S["Error"];
export type PlanRequest = S["PlanRequest"];
export type ChecklistOffer = S["ChecklistOffer"];
export type JourneyCreate = S["JourneyCreate"];
export type JourneyPlan = S["JourneyPlan"];
export type PlanStep = S["PlanStep"];
export type Journey = S["Journey"];
