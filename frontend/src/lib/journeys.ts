/**
 * Journeys (GA-048): applications saved together by the journey planner share a `journey_id`.
 * Locks are decided by the backend (`locked`, `waiting_for`); this file only arranges them.
 */
import type { Application } from "./types";

export type JourneyGroup = { id: string; steps: Application[] };

/** Steps in journey order: a step comes after every step it depends on. */
export function orderSteps(steps: Application[]): Application[] {
  const byId = new Map(steps.map((s) => [s.id, s]));
  const depth = new Map<string, number>();
  const depthOf = (app: Application, seen: Set<string> = new Set()): number => {
    const known = depth.get(app.id);
    if (known !== undefined) return known;
    if (seen.has(app.id)) return 0; // never happens with planner data; guards against loops
    seen.add(app.id);
    const deps = (app.depends_on ?? []).map((id) => byId.get(id)).filter((d) => d !== undefined);
    const d = deps.length ? 1 + Math.max(...deps.map((dep) => depthOf(dep, seen))) : 0;
    depth.set(app.id, d);
    return d;
  };
  return [...steps].sort(
    (a, b) => depthOf(a) - depthOf(b) || a.created_at.localeCompare(b.created_at),
  );
}

/** Split saved applications into journeys (in order) and single services, keeping list order. */
export function groupJourneys(apps: Application[]): {
  journeys: JourneyGroup[];
  single: Application[];
} {
  const groups = new Map<string, Application[]>();
  const single: Application[] = [];
  for (const app of apps) {
    if (app.journey_id) groups.set(app.journey_id, [...(groups.get(app.journey_id) ?? []), app]);
    else single.push(app);
  }
  return {
    journeys: [...groups].map(([id, steps]) => ({ id, steps: orderSteps(steps) })),
    single,
  };
}
