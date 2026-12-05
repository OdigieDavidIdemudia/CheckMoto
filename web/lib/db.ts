import Dexie, { type Table } from "dexie";
import type { Answer, Persona, VehicleOut } from "./api";

export interface CachedChecklist {
  key: string;
  vehicleId: string;
  persona: Persona;
  items: unknown[];
  savedAt: number;
}

export interface CachedVehicle {
  id: string;
  data: VehicleOut;
  savedAt: number;
}

export interface LocalAudit {
  localId?: number;
  vehicleId: string;
  vehicleLabel: string;
  persona: Persona;
  condition: string;
  modelYear: number;
  askingPrice: number;
  answers: Answer[];
  report: unknown;
  summary?: string;
  script?: string;
  median?: number;
  findings?: { prompt: string; status: string; repair_cost_ngn: number }[];
  serverId?: string;
  synced: boolean;
  savedAt: number;
  // Kept only until the offline verdict syncs, then cleared to free storage.
  vin?: string | null;
  vinUnavailableReason?: string | null;
  skipPrice?: boolean;
  odometerValue?: number | null;
  odometerUnit?: "km" | "mi";
  consent?: Record<string, unknown>;
  media?: {
    audio?: Blob;
    dashboard?: Blob;
    dashboardRunning?: Blob;
    vinPhoto?: Blob;
  };
  itemEvidence?: { itemId: string; kind: "image" | "audio"; blob: Blob }[];
}

class CheckMotoDb extends Dexie {
  vehicles!: Table<CachedVehicle, string>;
  checklists!: Table<CachedChecklist, string>;
  audits!: Table<LocalAudit, number>;

  constructor() {
    super("checkmoto");
    this.version(1).stores({
      vehicles: "id, savedAt",
      checklists: "key, vehicleId",
      audits: "++localId, savedAt, synced",
    });
  }
}

let instance: CheckMotoDb | null = null;

export function getDb(): CheckMotoDb {
  if (!instance) instance = new CheckMotoDb();
  return instance;
}

export async function cacheVehicles(vehicles: VehicleOut[]): Promise<void> {
  const db = getDb();
  await db.vehicles.bulkPut(vehicles.map((vehicle) => ({ id: vehicle.id, data: vehicle, savedAt: Date.now() })));
}

export async function readVehicles(): Promise<VehicleOut[]> {
  const db = getDb();
  const rows = await db.vehicles.toArray();
  return rows
    .sort(
      (a, b) =>
        a.data.make.localeCompare(b.data.make) || a.data.model.localeCompare(b.data.model),
    )
    .map((row) => row.data);
}

export async function cacheChecklist(vehicleId: string, persona: Persona, items: unknown[]): Promise<void> {
  const db = getDb();
  await db.checklists.put({ key: `${vehicleId}:${persona}`, vehicleId, persona, items, savedAt: Date.now() });
}

export async function readChecklist(vehicleId: string, persona: Persona): Promise<unknown[] | null> {
  const db = getDb();
  const row = await db.checklists.get(`${vehicleId}:${persona}`);
  return row ? row.items : null;
}

export async function saveAudit(audit: LocalAudit): Promise<void> {
  await getDb().audits.add(audit);
}

export async function listAudits(): Promise<LocalAudit[]> {
  return getDb().audits.orderBy("savedAt").reverse().toArray();
}

export async function updateAudit(localId: number, patch: Partial<LocalAudit>): Promise<void> {
  await getDb().audits.update(localId, patch);
}

export async function deleteAudit(localId: number): Promise<void> {
  await getDb().audits.delete(localId);
}

export async function clearLocalData(): Promise<void> {
  const db = getDb();
  await db.audits.clear();
  await db.vehicles.clear();
  await db.checklists.clear();
}
