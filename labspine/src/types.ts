/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

export interface Instrument {
  id: string;
  name: string;
  type: "pipette" | "shaker" | "reader" | "thermocycler" | "magnetic" | "gripper";
  cost: number;
  footprintSlots: number[]; // Deck slots occupied, e.g., [1, 2]
  throughputDelta: number; // multiplier or base time add
  powerKw: number;
  errorRate: number; // physical reliability rate (used in Act 2)
}

export interface DeckSlot {
  slotId: string; // "1" to "11"
  instrumentId: string | null;
  labware: string | null; // e.g., "96_well_plate", "tip_rack_300ul", "reservoir"
}

export interface WorkcellModel {
  id: string;
  version: number;
  seed: number;
  instruments: Instrument[];
  deckSlots: DeckSlot[];
  bomCost: number; // sum of instruments
  throughput: number; // sample assays processed per hour
  footprint: number; // physical footprint in m^2 (derived from occupied deck slots)
  protocolPythonCode: string; // The executable protocol code
  isFeasible: boolean;
  score: number; // Composite objective score to minimize (BOM Cost * Footprint * (100 / Throughput))
}

export interface AgentState {
  id: string;
  name: string;
  avatarSeed: string;
  status: "idle" | "proposing" | "solving" | "validating" | "repairing" | "stranded" | "merged" | "complete";
  activeProposal: {
    bomCost: number;
    throughput: number;
    footprint: number;
    changesSummary: string;
  } | null;
  color: string;
}

export interface SwarmEvent {
  id: string;
  timestamp: string; // ISO format
  agentId: string;
  agentName: string;
  mode: "baseline" | "composed";
  type: "start" | "proposal" | "simulation" | "rebase" | "promotion" | "discard" | "clobbered";
  message: string;
  metrics?: {
    bomCost: number;
    throughput: number;
    footprint: number;
    score: number;
  };
  details?: string;
}

export interface DiagnosisNode {
  id: string;
  label: string;
  type: "robots" | "lims" | "bioinformatics";
  status: "success" | "warning" | "error";
  details: string;
  timestamp: string;
  icon?: string;
  linksTo: string[]; // downstream node IDs
}

export interface DiagnosticianReport {
  faultInjected: "silent_drop" | "wrong_id" | "lims_reject";
  detectedBreakId: string; // direct ID of the faulty node
  summaryMarkdown: string; // Gemini generated structured explanation
  nodes: DiagnosisNode[];
}
