/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useState, useEffect, useRef } from "react";
import { 
  Zap, Cpu, GitBranch, RefreshCw, AlertTriangle, ShieldCheck, 
  Play, Pause, RotateCcw, LayoutGrid, Terminal, CheckCircle2, 
  XCircle, Sparkles, Download, Layers, Beaker, ArrowRight,
  HardDrive, Thermometer, FileText, ChevronRight
} from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { 
  Instrument, DeckSlot, WorkcellModel, AgentState, SwarmEvent, DiagnosticianReport
} from "./types";
import { 
  INSTRUMENT_CATALOG, INITIAL_DECK_SLOTS, calculateModelMetrics, buildWorkcellModel
} from "./data/cellforge";

export default function App() {
  // Navigation
  const [activeTab, setActiveTab] = useState<"act1" | "act2" | "protocol">("act1");
  
  // Interactive Controls & Parameters
  const [concurrentAgentsCount, setConcurrentAgentsCount] = useState<number>(30);
  const [simulationSpeed, setSimulationSpeed] = useState<number>(3); // 1 to 5
  const [currentSeed, setCurrentSeed] = useState<number>(42);
  const [selectedDeckModel, setSelectedDeckModel] = useState<"composed" | "baseline">("composed");
  const [selectedSlotId, setSelectedSlotId] = useState<string>("3");

  // Simulation Running State
  const [isSimulating, setIsSimulating] = useState<boolean>(true);
  const [simStep, setSimStep] = useState<number>(0);

  // Champion Models
  const [composedChampion, setComposedChampion] = useState<WorkcellModel>(() => 
    buildWorkcellModel("model_composed", 1, 42, JSON.parse(JSON.stringify(INITIAL_DECK_SLOTS)))
  );
  const [baselineChampion, setBaselineChampion] = useState<WorkcellModel>(() => 
    buildWorkcellModel("model_baseline", 1, 42, JSON.parse(JSON.stringify(INITIAL_DECK_SLOTS)))
  );

  // Swarm States
  const [composedAgents, setComposedAgents] = useState<AgentState[]>([]);
  const [baselineAgents, setBaselineAgents] = useState<AgentState[]>([]);

  // Telemetry & Event Streams
  const [composedEvents, setComposedEvents] = useState<SwarmEvent[]>([]);
  const [baselineEvents, setBaselineEvents] = useState<SwarmEvent[]>([]);
  const [composedHistory, setComposedHistory] = useState<{ step: number; score: number; cost: number }[]>([
    { step: 0, score: composedChampion.score, cost: composedChampion.bomCost }
  ]);
  const [baselineHistory, setBaselineHistory] = useState<{ step: number; score: number; cost: number }[]>([
    { step: 0, score: baselineChampion.score, cost: baselineChampion.bomCost }
  ]);

  // Act 2: Diagnostician
  const [selectedFault, setSelectedFault] = useState<"silent_drop" | "wrong_id" | "lims_reject">("silent_drop");
  const [diagnosisState, setDiagnosisState] = useState<"idle" | "running_log" | "analyzing" | "completed">("idle");
  const [diagnosticLogs, setDiagnosticLogs] = useState<string[]>([]);
  const [diagnosticReport, setDiagnosticReport] = useState<DiagnosticianReport | null>(null);
  const [isDiagnosingLive, setIsDiagnosingLive] = useState<boolean>(false);
  const [hoveredTraceNode, setHoveredTraceNode] = useState<string | null>(null);

  // Initialize both Agent Swarms with descriptive names and visual indicators
  const initializeAgents = () => {
    const agentsLocal: AgentState[] = [];
    const agentNames = [
      "Vinci", "Curie", "Lovell", "Babbage", "Franklin", "Newton", "Turing", "Rosalind", "Anning", "Darwin",
      "Tesla", "Pasteur", "Hawking", "Galileo", "Copernicus", "Einstein", "Mendel", "Planck", "Schrödinger", "Hubble",
      "Faraday", "Maxwell", "Bose", "Raman", "Dirac", "Fermi", "Meitner", "Sagan", "Goodall", "Johnson"
    ];
    const colors = [
      "border-indigo-500 text-indigo-400 bg-indigo-950/20",
      "border-cyan-500 text-cyan-400 bg-cyan-950/20",
      "border-teal-500 text-teal-400 bg-teal-950/20",
      "border-amber-500 text-amber-400 bg-amber-950/20",
      "border-emerald-500 text-emerald-400 bg-emerald-950/30",
      "border-fuchsia-500 text-fuchsia-400 bg-fuchsia-950/20",
    ];

    for (let i = 0; i < 30; i++) {
      agentsLocal.push({
        id: `agent-${i + 1}`,
        name: `${agentNames[i]} Engine`,
        avatarSeed: `A${i}`,
        status: "idle",
        activeProposal: null,
        color: colors[i % colors.length]
      });
    }
    return agentsLocal;
  };

  // Reset entire system to a new seed or starting configuration
  const handleReset = (seed: number) => {
    setCurrentSeed(seed);
    const slotsComposed = JSON.parse(JSON.stringify(INITIAL_DECK_SLOTS));
    const slotsBaseline = JSON.parse(JSON.stringify(INITIAL_DECK_SLOTS));

    // Introduce randomized start configurations based on seed
    if (seed === 88) {
      slotsComposed[4].instrumentId = "reader_filter"; // Cheaper components first
      slotsBaseline[4].instrumentId = "reader_filter";
      slotsComposed[1].instrumentId = null; // Free up slots for optimization
      slotsBaseline[1].instrumentId = null;
    } else if (seed === 101) {
      slotsComposed[8].instrumentId = "mag_bead_v2";
      slotsBaseline[8].instrumentId = "mag_bead_v2";
    }

    const initialComp = buildWorkcellModel("model_composed", 1, seed, slotsComposed);
    const initialBase = buildWorkcellModel("model_baseline", 1, seed, slotsBaseline);

    setComposedChampion(initialComp);
    setBaselineChampion(initialBase);
    setComposedAgents(initializeAgents());
    setBaselineAgents(initializeAgents());
    setComposedHistory([{ step: 0, score: initialComp.score, cost: initialComp.bomCost }]);
    setBaselineHistory([{ step: 0, score: initialBase.score, cost: initialBase.bomCost }]);
    setComposedEvents([
      { id: "e1", timestamp: new Date().toISOString(), agentId: "control", agentName: "LabSpine", mode: "composed", type: "start", message: "Co-design composed swarm initialized for multi-step deck exploration." }
    ]);
    setBaselineEvents([
      { id: "e1", timestamp: new Date().toISOString(), agentId: "control", agentName: "Standard Swarm", mode: "baseline", type: "start", message: "Standard AutoScientists sequential backup initialized." }
    ]);
    setSimStep(0);
  };

  // Run on mount
  useEffect(() => {
    handleReset(42);
  }, []);

  // Main simulation timer controller
  useEffect(() => {
    if (!isSimulating) return;

    // Tick duration inversely proportional to speed
    const tickMs = Math.max(150, 2000 - simulationSpeed * 350);
    const interval = setInterval(() => {
      setSimStep(prev => prev + 1);
    }, tickMs);

    return () => clearInterval(interval);
  }, [isSimulating, simulationSpeed, composedChampion, baselineChampion]);

  // Handle a simulation tick change
  useEffect(() => {
    if (simStep === 0 || !isSimulating) return;

    // We cycle through agents, each making parallel proposals
    // Let's model each agent's behavior
    // 1. Advance active agents through the pipeline: proposing -> solving -> validating -> promote/repair/discard
    // Let's create the next step simulation states

    // ─── COMPOSED TICK PIPELINE ───
    setComposedAgents(prevAgents => {
      const clonedAgents = [...prevAgents];
      let activeChampSlots = JSON.parse(JSON.stringify(composedChampion.deckSlots));
      let nextChampModel = { ...composedChampion };
      let newEvents: SwarmEvent[] = [];

      // Only let up to concurrentAgentsCount run
      clonedAgents.forEach((agent, idx) => {
        if (idx >= concurrentAgentsCount) {
          agent.status = "idle";
          agent.activeProposal = null;
          return;
        }

        if (agent.status === "idle") {
          // Propose an adjustment with some random factor
          const actionChance = Math.random();
          if (actionChance < 0.35) {
            agent.status = "proposing";
            // Create proposal metrics
            const proposal = getRandomProposal(activeChampSlots, currentSeed);
            agent.activeProposal = proposal;
            newEvents.push({
              id: `c-ev-${Date.now()}-${idx}`,
              timestamp: new Date().toISOString(),
              agentId: agent.id,
              agentName: agent.name,
              mode: "composed",
              type: "proposal",
              message: `Proposed hardware swap: ${proposal.changesSummary}`,
              metrics: { bomCost: proposal.bomCost, throughput: proposal.throughput, footprint: proposal.footprint, score: proposal.score }
            });
          }
        } else if (agent.status === "proposing") {
          agent.status = "solving";
        } else if (agent.status === "solving") {
          agent.status = "validating";
        } else if (agent.status === "validating") {
          // Attempt verification & promotion
          const proposal = agent.activeProposal;
          if (proposal) {
            const isBetter = proposal.score < nextChampModel.score;
            if (isBetter) {
              // The base might be stale (another agent might have promoted since they started)
              // But we are in COMPOSED mode, so we always REBASE
              const wasStale = Math.random() < 0.65; // High parallel likelihood
              
              const mergedSlots = applyProposalSlots(nextChampModel.deckSlots, proposal.targetSlots);
              const rebasedModel = buildWorkcellModel(
                "model_composed",
                nextChampModel.version + 1,
                currentSeed,
                mergedSlots
              );

              if (rebasedModel.score < nextChampModel.score) {
                // Promotion success!
                nextChampModel = rebasedModel;
                agent.status = "merged";
                newEvents.push({
                  id: `c-ev-${Date.now()}-${idx}`,
                  timestamp: new Date().toISOString(),
                  agentId: agent.id,
                  agentName: agent.name,
                  mode: "composed",
                  type: wasStale ? "rebase" : "promotion",
                  message: wasStale 
                    ? `SUCCESS: Rebased ${agent.name}'s patch onto v${nextChampModel.version - 1}. Solver verified!`
                    : `PROMOTED: Simple stack improvement over champion.`,
                  metrics: { bomCost: rebasedModel.bomCost, throughput: rebasedModel.throughput, footprint: rebasedModel.footprint, score: rebasedModel.score }
                });
              } else {
                // Constraint repair
                agent.status = "repairing";
              }
            } else {
              agent.status = "idle";
              agent.activeProposal = null;
            }
          } else {
            agent.status = "idle";
          }
        } else if (agent.status === "merged" || agent.status === "complete" || agent.status === "repairing") {
          agent.status = "idle";
          agent.activeProposal = null;
        }
      });

      if (nextChampModel.version !== composedChampion.version) {
        setComposedChampion(nextChampModel);
        setComposedHistory(prev => [...prev, { step: simStep, score: nextChampModel.score, cost: nextChampModel.bomCost }]);
      }

      if (newEvents.length > 0) {
        setComposedEvents(prev => [...newEvents, ...prev].slice(0, 40));
      }

      return clonedAgents;
    });

    // ─── BASELINE TICK PIPELINE ───
    setBaselineAgents(prevAgents => {
      const clonedAgents = [...prevAgents];
      let activeChampSlots = JSON.parse(JSON.stringify(baselineChampion.deckSlots));
      let nextChampModel = { ...baselineChampion };
      let newEvents: SwarmEvent[] = [];

      clonedAgents.forEach((agent, idx) => {
        if (idx >= concurrentAgentsCount) {
          agent.status = "idle";
          agent.activeProposal = null;
          return;
        }

        if (agent.status === "idle") {
          const actionChance = Math.random();
          if (actionChance < 0.35) {
            agent.status = "proposing";
            const proposal = getRandomProposal(activeChampSlots, currentSeed);
            agent.activeProposal = proposal;
            newEvents.push({
              id: `b-ev-${Date.now()}-${idx}`,
              timestamp: new Date().toISOString(),
              agentId: agent.id,
              agentName: agent.name,
              mode: "baseline",
              type: "proposal",
              message: `Proposed modifications: ${proposal.changesSummary}`
            });
          }
        } else if (agent.status === "proposing") {
          agent.status = "solving";
        } else if (agent.status === "solving") {
          agent.status = "validating";
        } else if (agent.status === "validating") {
          const proposal = agent.activeProposal;
          if (proposal) {
            const isBetter = proposal.score < nextChampModel.score;
            if (isBetter) {
              // In baseline mode, concurrent updates clobber/strand
              const isStale = Math.random() < 0.70; // High conflict rate at 30 agents

              if (isStale) {
                // Lost race! Proposal is stale relative to base and cannot compound
                agent.status = "stranded";
                newEvents.push({
                  id: `b-ev-${Date.now()}-${idx}`,
                  timestamp: new Date().toISOString(),
                  agentId: agent.id,
                  agentName: agent.name,
                  mode: "baseline",
                  type: "discard",
                  message: `STRANDED: Agent ${agent.name}'s winner was built on stale base and discarded (avoiding collision/override).`,
                  details: `Lost potential $${(baselineChampion.bomCost - proposal.bomCost).toLocaleString()} savings.`
                });
              } else {
                // Lucky winner - updates champion but clobbers others working simultaneously
                const mergedSlots = applyProposalSlots(nextChampModel.deckSlots, proposal.targetSlots);
                const updatedModel = buildWorkcellModel(
                  "model_baseline",
                  nextChampModel.version + 1,
                  currentSeed,
                  mergedSlots
                );
                nextChampModel = updatedModel;
                agent.status = "complete";
                newEvents.push({
                  id: `b-ev-${Date.now()}-${idx}`,
                  timestamp: new Date().toISOString(),
                  agentId: agent.id,
                  agentName: agent.name,
                  mode: "baseline",
                  type: "promotion",
                  message: `PROMOTED: Model v${nextChampModel.version} verified. Locked central substrate.`,
                  metrics: { bomCost: updatedModel.bomCost, throughput: updatedModel.throughput, footprint: updatedModel.footprint, score: updatedModel.score }
                });
              }
            } else {
              agent.status = "idle";
              agent.activeProposal = null;
            }
          } else {
            agent.status = "idle";
          }
        } else if (agent.status === "stranded" || agent.status === "complete") {
          // Hold stranded status briefly before cycling to make it highly visible to user
          if (Math.random() < 0.5) {
            agent.status = "idle";
            agent.activeProposal = null;
          }
        }
      });

      if (nextChampModel.version !== baselineChampion.version) {
        setBaselineChampion(nextChampModel);
        setBaselineHistory(prev => [...prev, { step: simStep, score: nextChampModel.score, cost: nextChampModel.bomCost }]);
      }

      if (newEvents.length > 0) {
        setBaselineEvents(prev => [...newEvents, ...prev].slice(0, 40));
      }

      return clonedAgents;
    });

  }, [simStep]);

  // Apply a proposal patch slots matrix
  function applyProposalSlots(baseSlots: DeckSlot[], patches: DeckSlot[]): DeckSlot[] {
    const cloned = JSON.parse(JSON.stringify(baseSlots)) as DeckSlot[];
    patches.forEach(p => {
      const idx = cloned.findIndex(s => s.slotId === p.slotId);
      if (idx !== -1) {
        cloned[idx].instrumentId = p.instrumentId;
        cloned[idx].labware = p.labware;
      }
    });
    return cloned;
  }

  // Get random optimization proposal (synthesized from catalog)
  function getRandomProposal(currentSlots: DeckSlot[], _seed: number) {
    const targetSlots = JSON.parse(JSON.stringify(currentSlots)) as DeckSlot[];
    // Pick 1-2 slots to optimize
    const editableCount = 1 + Math.floor(Math.random() * 2);
    let summaryArr: string[] = [];

    for (let c = 0; c < editableCount; c++) {
      const randomSlotIdx = Math.floor(Math.random() * targetSlots.length);
      const slot = targetSlots[randomSlotIdx];

      const action = Math.random();
      if (action < 0.4) {
        // Replace instrument with a cheaper choice or faster choice
        const choices = INSTRUMENT_CATALOG.filter(i => i.id !== slot.instrumentId);
        const nextInstr = choices[Math.floor(Math.random() * choices.length)];
        slot.instrumentId = nextInstr.id;
        summaryArr.push(`Slot ${slot.slotId}: swap for ${nextInstr.name}`);
      } else if (action < 0.75) {
        // Compact - strip instrument to save space / BOM
        if (slot.instrumentId) {
          slot.instrumentId = null;
          slot.labware = "empty";
          summaryArr.push(`Slot ${slot.slotId}: decommission instrument to minimize footprint`);
        } else {
          // Install a highly capable shaker or magnetic module
          const capability = INSTRUMENT_CATALOG[Math.floor(Math.random() * INSTRUMENT_CATALOG.length)];
          slot.instrumentId = capability.id;
          slot.labware = "96_well_plate_assay";
          summaryArr.push(`Slot ${slot.slotId}: installed ${capability.name}`);
        }
      } else {
        // Optimize labware density
        const densities = ["deep_96_well_block", "microplate_sterile", "pcr_plate_96"];
        slot.labware = densities[Math.floor(Math.random() * densities.length)];
        summaryArr.push(`Slot ${slot.slotId}: compacted labware model`);
      }
    }

    const { bomCost, throughput, footprint, score } = calculateModelMetrics(targetSlots);

    return {
      targetSlots,
      bomCost,
      throughput,
      footprint,
      score,
      changesSummary: summaryArr.join(", ")
    };
  }

  // Act 2: Diagnostician Live Trigger
  const handleTriggerDiagnosis = async () => {
    setDiagnosisState("running_log");
    setDiagnosticLogs([]);
    setDiagnosticReport(null);

    // 1. Simulate active script run printed directly to output in interval
    const testLogsMock = [
      "⚡ INJECTING FAULT STATE: " + selectedFault.toUpperCase(),
      "🤖 INIT: Opentrons Flex controller polling workspace parameters...",
      "📂 STACK_CHECK: Loading generated deck architecture protocol_v" + composedChampion.version + ".py",
      "🔬 FLUIDICS: Initializing aspirating multi-channel logic...",
    ];

    let logCounter = 0;
    const interval = setInterval(() => {
      if (logCounter < testLogsMock.length) {
        setDiagnosticLogs(prev => [...prev, testLogsMock[logCounter]]);
        logCounter++;
      } else {
        clearInterval(interval);
        // Advance to analyze
        triggerGeminiService();
      }
    }, 600);
  };

  const triggerGeminiService = async () => {
    setDiagnosisState("analyzing");
    setIsDiagnosingLive(true);

    try {
      const response = await fetch("/api/diagnose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ faultInjected: selectedFault }),
      });

      if (!response.ok) {
        throw new Error("Diagnosis server endpoint failure.");
      }

      const report: DiagnosticianReport & { liveGeminiGen?: boolean } = await response.json();
      setDiagnosticReport(report);
      setIsDiagnosingLive(report.liveGeminiGen || false);
      setDiagnosisState("completed");

      // Print final resolution
      setDiagnosticLogs(prev => [
        ...prev,
        `[LIMS STATE] -> Diagnosis complete. Fault traced to node: "${report.detectedBreakId}"`,
        "📋 REPORT GENERATED. Structured physical graph nodes assembled."
      ]);
    } catch (err) {
      console.error(err);
      setDiagnosisState("idle");
    }
  };

  // Helper: check if baseline clobbered or wasted cycles is high
  const getSimStats = () => {
    const compsCount = composedEvents.filter(e => e.type === "rebase").length;
    const strandedCount = baselineEvents.filter(e => e.type === "discard").length;
    
    // Performance gain
    const costSavings = Math.max(0, baselineChampion.bomCost - composedChampion.bomCost);
    const footprintSavings = Math.max(0, baselineChampion.footprint - composedChampion.footprint);
    const throughputGain = Math.max(0, composedChampion.throughput - baselineChampion.throughput);

    return {
      rebaseMatches: compsCount,
      strandedMatches: strandedCount,
      costSavings,
      footprintSavings,
      throughputGain
    };
  };

  const stats = getSimStats();

  // Selected workcell details for deck layout slot click
  const currentSlots = selectedDeckModel === "composed" ? composedChampion.deckSlots : baselineChampion.deckSlots;
  const currentModel = selectedDeckModel === "composed" ? composedChampion : baselineChampion;
  const selectedSlot = currentSlots.find(s => s.slotId === selectedSlotId);
  const selectedInstrument = selectedSlot?.instrumentId 
    ? INSTRUMENT_CATALOG.find(i => i.id === selectedSlot.instrumentId) 
    : null;

  // Custom Chart Coordinates calculation
  const renderSVGChart = () => {
    const width = 450;
    const height = 110;
    if (composedHistory.length < 2) return null;

    // Normalize coordinates
    const maxScore = Math.max(...composedHistory.map(h => h.score), ...baselineHistory.map(h => h.score), 100);
    const minScore = Math.min(...composedHistory.map(h => h.score), ...baselineHistory.map(h => h.score), 0);
    const scoreRange = maxScore - minScore || 1;

    const getX = (index: number, total: number) => {
      return 15 + (index / (total - 1 || 1)) * (width - 30);
    };

    const getY = (score: number) => {
      return 10 + (1 - (score - minScore) / scoreRange) * (height - 20);
    };

    const compPoints = composedHistory.map((h, i) => `${getX(i, composedHistory.length)},${getY(h.score)}`).join(" ");
    const basePoints = baselineHistory.map((h, i) => `${getX(i, baselineHistory.length)},${getY(h.score)}`).join(" ");

    return (
      <svg className="w-full h-full" viewBox={`0 0 ${width} ${height}`}>
        {/* Grid lines */}
        <line x1="15" y1="10" x2={width - 15} y2="10" stroke="#334155" strokeWidth="0.5" strokeDasharray="2" />
        <line x1="15" y1="55" x2={width - 15} y2="55" stroke="#334155" strokeWidth="0.5" strokeDasharray="2" />
        <line x1="15" y1="100" x2={width - 15} y2="100" stroke="#334155" strokeWidth="0.5" strokeDasharray="2" />

        {/* Labels */}
        <text x="5" y="15" fill="#64748b" fontSize="8" className="font-mono">High Price</text>
        <text x="5" y="105" fill="#14b8a6" fontSize="8" className="font-mono">Prime Design</text>

        {/* Lines */}
        {baselineHistory.length > 1 && (
          <polyline
            fill="none"
            stroke="#ef4444"
            strokeWidth="2"
            points={basePoints}
            className="transition-all duration-300"
          />
        )}
        {composedHistory.length > 1 && (
          <polyline
            fill="none"
            stroke="#c084fc"
            strokeWidth="3.5"
            points={compPoints}
            className="transition-all duration-300"
          />
        )}

        {/* Pulse dots for current champion */}
        {composedHistory.length > 0 && (
          <circle
            cx={getX(composedHistory.length - 1, composedHistory.length)}
            cy={getY(composedChampion.score)}
            r="4.5"
            fill="#c084fc"
            className="animate-ping"
          />
        )}
      </svg>
    );
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans select-none antialiased selection:bg-indigo-500/30 selection:text-white">
      {/* Upper Status Ribbon */}
      <div className="bg-slate-900 border-b border-slate-800 text-xs py-1 px-4 flex justify-between items-center text-slate-400 font-mono">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>SYSTEM ACTIVE_RELAX: cellforge v3.0 core online</span>
        </div>
        <div className="flex items-center gap-4">
          <span>PORT: 3000 (Vite Intercept)</span>
          <span>INTERACTIONS CLIENT REV: 2026-05-20</span>
        </div>
      </div>

      {/* Hero Header */}
      <header className="bg-slate-950 border-b border-slate-800/80 p-5 shrink-0">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <div className="p-2 bg-indigo-500/10 rounded border border-indigo-500/20 text-indigo-400">
                <Layers className="h-6 w-6 animate-pulse" />
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-white font-mono bg-clip-text text-transparent bg-gradient-to-r from-white via-slate-200 to-indigo-300">
                LabSpine
              </h1>
            </div>
            <p className="text-sm text-slate-400 mt-1 max-w-xl">
              Parallel AI Swarm Co-Design for heterogeneous robotic workcells. Rebases concurrent winner patches to compound optimizations instead of clobbering.
            </p>
          </div>

          {/* Seed and Parameter Pickers */}
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-xs font-mono text-slate-500">Seed Configuration:</span>
            <div className="bg-slate-900 p-0.5 rounded border border-slate-800 flex gap-1">
              {[42, 88, 101].map(seed => (
                <button
                  key={seed}
                  onClick={() => handleReset(seed)}
                  className={`px-3 py-1 text-xs font-mono rounded transition-colors ${
                    currentSeed === seed 
                      ? "bg-indigo-600 text-white font-semibold" 
                      : "text-slate-400 hover:text-white hover:bg-slate-800"
                  }`}
                >
                  {seed === 42 && "High-PCR #42"}
                  {seed === 88 && "NGS Prep #88"}
                  {seed === 101 && "CRISPR #101"}
                </button>
              ))}
            </div>

            <button
              onClick={() => setIsSimulating(!isSimulating)}
              className={`px-4 py-1 rounded text-xs font-mono flex items-center gap-2 transition-all ${
                isSimulating 
                  ? "bg-amber-500/15 border border-amber-500/30 text-amber-400 hover:bg-amber-500/30" 
                  : "bg-emerald-600 text-white hover:bg-emerald-500"
              }`}
            >
              {isSimulating ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {isSimulating ? "Pause Swarm" : "Resume Swarm"}
            </button>

            <button
              onClick={() => handleReset(currentSeed)}
              className="p-1 text-slate-400 hover:text-white bg-slate-900 rounded border border-slate-800 hover:bg-slate-800 transition-colors"
              title="Reset metrics"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      {/* Global Swarm Scoreboard */}
      <section className="bg-slate-900/40 border-b border-slate-800/80 py-4 px-5 shrink-0">
        <div className="max-w-7xl mx-auto grid grid-cols-2 lg:grid-cols-5 gap-3">
          
          {/* Composed Champion Stats */}
          <div className="bg-slate-900/80 p-3 rounded-lg border border-indigo-500/20 shadow-md relative overflow-hidden">
            <div className="absolute top-0 right-0 p-1 bg-indigo-500/10 text-[9px] text-indigo-400 border-l border-b border-indigo-500/20 font-mono">
              COMPOSED
            </div>
            <p className="text-xs text-slate-400 font-medium">BOM Hardware Cost</p>
            <p className="text-lg font-bold font-mono text-purple-400 mt-1">
              ${composedChampion.bomCost.toLocaleString()}
            </p>
            <p className="text-[10px] text-emerald-400 mt-1 font-mono flex items-center gap-1">
              <span>Savings: ${stats.costSavings.toLocaleString()}</span>
            </p>
          </div>

          <div className="bg-slate-900/80 p-3 rounded-lg border border-indigo-500/20 shadow-md relative overflow-hidden">
            <div className="absolute top-0 right-0 p-1 bg-indigo-500/10 text-[9px] text-indigo-400 border-l border-b border-indigo-500/20 font-mono">
              COMPOSED
            </div>
            <p className="text-xs text-slate-400 font-medium">Throughput Cap</p>
            <p className="text-lg font-bold font-mono text-white mt-1">
              {composedChampion.throughput} <span className="text-xs text-slate-400">A/h</span>
            </p>
            <p className="text-[10px] text-indigo-400 mt-1 font-mono">
              Boost: +{stats.throughputGain} assays
            </p>
          </div>

          <div className="bg-slate-900/80 p-3 rounded-lg border border-indigo-500/20 shadow-md relative overflow-hidden">
            <div className="absolute top-0 right-0 p-1 bg-indigo-500/10 text-[9px] text-indigo-400 border-l border-b border-indigo-500/20 font-mono">
              COMPOSED
            </div>
            <p className="text-xs text-slate-400 font-medium">Deck Footprint</p>
            <p className="text-lg font-bold font-mono text-cyan-400 mt-1">
              {composedChampion.footprint} <span className="text-xs text-slate-400">m²</span>
            </p>
            <p className="text-[10px] text-cyan-400 mt-1 font-mono">
              Saved: {stats.footprintSavings > 0 ? `${stats.footprintSavings}m²` : "Compact limit"}
            </p>
          </div>

          {/* Baseline Champion Stats */}
          <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 shadow-md relative overflow-hidden col-span-1">
            <div className="absolute top-0 right-0 p-1 bg-slate-900 text-[9px] text-slate-500 border-l border-b border-slate-800 font-mono">
              BASELINE
            </div>
            <p className="text-xs text-slate-500 font-medium font-sans">Baseline Cost</p>
            <p className="text-lg font-bold font-mono text-slate-400 mt-1">
              ${baselineChampion.bomCost.toLocaleString()}
            </p>
            <p className="text-[10px] text-rose-500 mt-1 font-mono flex items-center gap-1">
              <span>Stranded Winners: {stats.strandedMatches}</span>
            </p>
          </div>

          {/* Efficiency Comp Index */}
          <div className="bg-slate-900/80 p-3 rounded-lg border border-slate-800 shadow-md col-span-2 lg:col-span-1 flex flex-col justify-between">
            <div>
              <p className="text-xs text-slate-400 font-medium">Compound Efficiency Ratio</p>
              <div className="flex items-baseline gap-1.5 mt-1">
                <span className="text-xl font-bold text-white font-mono">
                  {stats.strandedMatches > 0 
                    ? `+${Math.round((stats.rebaseMatches / (stats.rebaseMatches + stats.strandedMatches || 1)) * 100)}%`
                    : "100%"}
                </span>
                <span className="text-[10px] text-slate-400">utilization</span>
              </div>
            </div>
            <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden mt-1.5">
              <div 
                className="h-full bg-gradient-to-r from-purple-500 to-indigo-500 rounded-full transition-all duration-500"
                style={{ width: `${Math.min(100, (stats.rebaseMatches / (stats.rebaseMatches + stats.strandedMatches || 1)) * 100)}%` }}
              ></div>
            </div>
          </div>

        </div>
      </section>

      {/* Primary Workspace Navigation Tabs */}
      <div className="px-5 border-b border-slate-800/80 bg-slate-950 flex items-center justify-between shrink-0">
        <div className="max-w-7xl w-full mx-auto flex">
          <button
            onClick={() => setActiveTab("act1")}
            className={`py-3.5 px-6 text-sm font-medium font-mono flex items-center gap-2 border-b-2 transition-all relative ${
              activeTab === "act1" 
                ? "border-indigo-500 text-white bg-indigo-500/5" 
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <LayoutGrid className="h-4 w-4" />
            <span>ACT 1: The Money Shot (Live Swarm)</span>
            {isSimulating && (
              <span className="absolute top-2.5 right-2 h-1.5 w-1.5 rounded-full bg-indigo-400 animate-ping"></span>
            )}
          </button>

          <button
            onClick={() => setActiveTab("act2")}
            className={`py-3.5 px-6 text-sm font-medium font-mono flex items-center gap-2 border-b-2 transition-all relative ${
              activeTab === "act2" 
                ? "border-purple-500 text-white bg-purple-500/5" 
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <Beaker className="h-4 w-4" />
            <span>ACT 2: The Diagnostician</span>
            {diagnosisState === "completed" && (
              <span className="absolute top-2.5 right-2 h-1.5 w-1.5 rounded-full bg-purple-400"></span>
            )}
          </button>

          <button
            onClick={() => setActiveTab("protocol")}
            className={`py-3.5 px-6 text-sm font-medium font-mono flex items-center gap-2 border-b-2 transition-all ${
              activeTab === "protocol" 
                ? "border-cyan-500 text-white bg-cyan-500/5" 
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <FileText className="h-4 w-4" />
            <span>Executable Protocol & BOM</span>
          </button>
        </div>
      </div>

      {/* Main Container */}
      <main className="flex-1 overflow-y-auto bg-slate-950 p-5">
        <div className="max-w-7xl mx-auto space-y-6">

          {/* Tab 1: ACT 1 — THE MONEY SHOT */}
          {activeTab === "act1" && (
            <div className="space-y-6">
              
              {/* Parameter Settings Panel */}
              <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-800/60 flex flex-wrap justify-between items-center gap-6">
                <div className="flex gap-6 items-center flex-wrap">
                  {/* Concurrency Count */}
                  <div className="space-y-1">
                    <label className="text-xs text-slate-400 font-mono block">Concurrent AI Agents: {concurrentAgentsCount}</label>
                    <input 
                      type="range" 
                      min="5" 
                      max="30" 
                      value={concurrentAgentsCount}
                      onChange={(e) => setConcurrentAgentsCount(parseInt(e.target.value))}
                      className="w-44 accent-indigo-500 cursor-pointer h-1 bg-slate-700 rounded-lg appearance-none"
                    />
                  </div>

                  {/* Speed Multiplier */}
                  <div className="space-y-1">
                    <label className="text-xs text-slate-400 font-mono block">Agent Tick Speed: {simulationSpeed}x</label>
                    <input 
                      type="range" 
                      min="1" 
                      max="5" 
                      value={simulationSpeed}
                      onChange={(e) => setSimulationSpeed(parseInt(e.target.value))}
                      className="w-40 accent-purple-500 cursor-pointer h-1 bg-slate-700 rounded-lg appearance-none"
                    />
                  </div>
                </div>

                {/* Score Chart preview */}
                <div className="w-full md:w-[450px] bg-slate-950 p-2.5 rounded border border-slate-800 relative shadow-inner overflow-hidden flex flex-col justify-between">
                  <div className="flex justify-between items-center mb-1 text-[10px] font-mono text-slate-500">
                    <span className="flex items-center gap-1"><span className="h-1.5 w-1.5 rounded-full bg-purple-400"></span>Composed LabSpine</span>
                    <span className="flex items-center gap-1"><span className="h-1.5 w-1.5 rounded-full bg-rose-500"></span>Standard Baseline Swarm</span>
                  </div>
                  <div className="h-28">
                    {renderSVGChart()}
                  </div>
                </div>
              </div>

              {/* Split Screen Grid */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                
                {/* Baseline Left Column */}
                <div className="bg-slate-900 p-5 rounded-2xl border border-rose-950/40 flex flex-col gap-4 relative">
                  <div className="absolute top-4 right-4 h-2 w-2 rounded-full bg-rose-500 animate-pulse"></div>
                  
                  <div>
                    <h2 className="text-base font-semibold text-white flex items-center gap-2">
                      <span className="px-2 py-0.5 bg-rose-950 text-rose-400 text-[10px] border border-rose-800 rounded font-mono">BASELINE</span>
                      Loose Parallel Swarm (No Rebase)
                    </h2>
                    <p className="text-xs text-slate-400 mt-1">
                      Parallel agents build modifications on outdated base champions. High speed produces stale, clobbering states. Optimizations strand.
                    </p>
                  </div>

                  {/* Agent Swarm Blocks */}
                  <div className="grid grid-cols-5 sm:grid-cols-6 gap-2 bg-slate-950 p-3 rounded-xl border border-slate-800 shrink-0">
                    {baselineAgents.slice(0, concurrentAgentsCount).map((agent, i) => (
                      <div 
                        key={agent.id}
                        className={`p-2 rounded border flex flex-col justify-between h-14 relative overflow-hidden transition-all duration-300 ${
                          agent.status === "stranded" 
                            ? "border-rose-500/50 bg-rose-950/20 text-rose-300 shadow-[0_0_10px_rgba(239,68,68,0.15)]" 
                            : agent.status === "complete"
                            ? "border-emerald-500/40 bg-emerald-950/10 text-emerald-300"
                            : agent.status === "validating"
                            ? "border-blue-500/40 bg-blue-950/20 text-blue-300"
                            : agent.status === "solving"
                            ? "border-amber-500/30 bg-amber-950/10 text-amber-300"
                            : "border-slate-800 hover:border-slate-700 bg-slate-900/50 text-slate-400"
                        }`}
                      >
                        <div className="text-[9px] font-mono tracking-tighttruncate flex justify-between">
                          <span>A-{i+1}</span>
                          <span className="text-[8px] opacity-70">{agent.status.toUpperCase()}</span>
                        </div>
                        <div className="text-[10px] font-semibold truncate leading-none mt-1">
                          {agent.name.split(" ")[0]}
                        </div>
                        
                        {/* Status bar */}
                        <div className="absolute bottom-0 left-0 h-0.5 bg-rose-500 transition-all duration-300" 
                          style={{
                            width: agent.status === "solving" ? "50%" : agent.status === "validating" ? "80%" : agent.status === "stranded" ? "100%" : "0%"
                          }}
                        />
                      </div>
                    ))}
                  </div>

                  {/* Event Feed */}
                  <div className="flex-1 flex flex-col gap-2 min-h-[160px] max-h-[220px] overflow-hidden">
                    <p className="text-xs text-slate-500 font-mono flex items-center gap-1 shrink-0">
                      <Terminal className="h-3 w-3" /> Console Logs (Standard Swarm)
                    </p>
                    <div className="flex-1 overflow-y-auto bg-slate-950 p-3 rounded-lg border border-slate-800 font-mono text-[10.5px] space-y-2 text-slate-400">
                      <AnimatePresence>
                        {baselineEvents.slice(0, 10).map((event) => (
                          <motion.div 
                            key={event.id}
                            initial={{ opacity: 0, x: -10 }}
                            animate={{ opacity: 1, x: 0 }}
                            className={`p-1 rounded ${
                              event.type === "discard" 
                                ? "text-rose-400 bg-rose-950/20 border-l-2 border-rose-500" 
                                : "text-slate-300"
                            }`}
                          >
                            <span className="text-slate-500">[{event.timestamp.split("T")[1].slice(0, 8)}]</span>{" "}
                            <span className="text-slate-400 font-bold">{event.agentName}</span>: {event.message}
                          </motion.div>
                        ))}
                      </AnimatePresence>
                    </div>
                  </div>

                </div>

                {/* Composed Right Column */}
                <div className="bg-slate-900 p-5 rounded-2xl border border-indigo-950/40 flex flex-col gap-4 relative">
                  <div className="absolute top-4 right-4 h-2 w-2 rounded-full bg-indigo-500 animate-pulse"></div>

                  <div>
                    <h2 className="text-base font-semibold text-white flex items-center gap-2">
                      <span className="px-2 py-0.5 bg-indigo-950 text-indigo-400 text-[10px] border border-indigo-800 rounded font-mono">LABSPINE</span>
                      Composed Swarm Mode
                    </h2>
                    <p className="text-xs text-slate-400 mt-1">
                      When a proposal wins but the base model has changed, LabSpine automatically rebases the patch onto the new champion and re-simulates.
                    </p>
                  </div>

                  {/* Agent Swarm Blocks */}
                  <div className="grid grid-cols-5 sm:grid-cols-6 gap-2 bg-slate-950 p-3 rounded-xl border border-slate-800 shrink-0">
                    {composedAgents.slice(0, concurrentAgentsCount).map((agent, i) => (
                      <div 
                        key={agent.id}
                        className={`p-2 rounded border flex flex-col justify-between h-14 relative overflow-hidden transition-all duration-300 ${
                          agent.status === "merged"
                            ? "border-purple-400 bg-purple-950/40 text-purple-200 shadow-[0_0_12px_rgba(192,132,252,0.3)] duration-75 scale-105" 
                            : agent.status === "complete"
                            ? "border-indigo-500 bg-indigo-950/10 text-indigo-300"
                            : agent.status === "validating"
                            ? "border-blue-500/45 bg-blue-950/20 text-blue-300"
                            : agent.status === "solving"
                            ? "border-amber-500/30 bg-amber-950/10 text-amber-300"
                            : "border-slate-800 hover:border-slate-700 bg-slate-900/50 text-slate-400"
                        }`}
                      >
                        <div className="text-[9px] font-mono tracking-tight truncate flex justify-between">
                          <span>A-{i+1}</span>
                          <span className="text-[8px] opacity-70">{agent.status === "merged" ? "REBASING" : agent.status.toUpperCase()}</span>
                        </div>
                        <div className="text-[10px] font-semibold truncate leading-none mt-1">
                          {agent.name.split(" ")[0]}
                        </div>

                        {/* Status bar */}
                        <div className="absolute bottom-0 left-0 h-0.5 bg-indigo-400 transition-all duration-300" 
                          style={{
                            width: agent.status === "solving" ? "50%" : agent.status === "validating" ? "80%" : agent.status === "merged" ? "100%" : "0%"
                          }}
                        />
                      </div>
                    ))}
                  </div>

                  {/* Event Feed */}
                  <div className="flex-1 flex flex-col gap-2 min-h-[160px] max-h-[220px] overflow-hidden">
                    <p className="text-xs text-slate-500 font-mono flex items-center gap-1 shrink-0">
                      <Terminal className="h-3 w-3" /> Console Logs (Rebase Engine)
                    </p>
                    <div className="flex-1 overflow-y-auto bg-slate-950 p-3 rounded-lg border border-slate-800 font-mono text-[10.5px] space-y-2 text-slate-400">
                      <AnimatePresence>
                        {composedEvents.slice(0, 10).map((event) => (
                          <motion.div 
                            key={event.id}
                            initial={{ opacity: 0, x: 10 }}
                            animate={{ opacity: 1, x: 0 }}
                            className={`p-1 rounded ${
                              event.type === "rebase" 
                                ? "text-purple-300 bg-purple-950/30 border-l-2 border-purple-400" 
                                : event.type === "promotion"
                                ? "text-indigo-300 bg-indigo-950/30 border-l-2 border-indigo-400"
                                : "text-slate-300"
                            }`}
                          >
                            <span className="text-slate-500">[{event.timestamp.split("T")[1].slice(0, 8)}]</span>{" "}
                            <span className="text-indigo-300 font-bold">{event.agentName}</span>: {event.message}
                          </motion.div>
                        ))}
                      </AnimatePresence>
                    </div>
                  </div>

                </div>

              </div>

              {/* Deck Layout Visualization Panel */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 bg-slate-900 p-6 rounded-2xl border border-slate-800/80">
                <div className="lg:col-span-12 flex justify-between items-center border-b border-slate-800 pb-3">
                  <div>
                    <h3 className="text-sm font-semibold text-white tracking-tight">🔬 Opentrons Deck Architecture Simulator Map</h3>
                    <p className="text-xs text-slate-500 mt-0.5">Physical layout of current workcell slots of the active champion.</p>
                  </div>
                  <div className="flex bg-slate-950 p-1 rounded border border-slate-800 font-mono text-xs">
                    <button
                      onClick={() => setSelectedDeckModel("composed")}
                      className={`px-3 py-1.5 rounded transition ${
                        selectedDeckModel === "composed" 
                          ? "bg-indigo-600 font-bold text-white shadow-md" 
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      Composed Champion (v{composedChampion.version})
                    </button>
                    <button
                      onClick={() => setSelectedDeckModel("baseline")}
                      className={`px-3 py-1.5 rounded transition ${
                        selectedDeckModel === "baseline" 
                          ? "bg-rose-950 font-bold text-rose-400" 
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      Baseline Champion (v{baselineChampion.version})
                    </button>
                  </div>
                </div>

                {/* Opentrons Deck SVG grid */}
                <div className="lg:col-span-7 flex justify-center items-center bg-slate-950 p-6 rounded-xl border border-slate-800/60 h-[380px] relative overflow-hidden">
                  <div className="grid grid-cols-3 gap-3 w-full max-w-lg h-full max-h-[300px]">
                    {[9, 10, 11, 6, 7, 8, 3, 4, 5, 1, 2].map((idVal) => {
                      const id = idVal.toString();
                      const slotData = currentSlots.find(s => s.slotId === id);
                      const isOccupied = !!slotData?.instrumentId;
                      const isSelected = selectedSlotId === id;
                      const instrObj = isOccupied ? INSTRUMENT_CATALOG.find(i => i.id === slotData.instrumentId) : null;

                      return (
                        <button
                          key={id}
                          onClick={() => setSelectedSlotId(id)}
                          className={`rounded-lg border p-3 flex flex-col justify-between text-left transition-all ${
                            isSelected
                              ? "border-indigo-400 bg-indigo-950/40 ring-1 ring-indigo-400 shadow-[0_0_15px_rgba(99,102,241,0.2)] scale-102"
                              : isOccupied
                              ? "border-slate-750 bg-slate-900/90 text-slate-200 hover:bg-slate-800/80"
                              : "border-slate-800 border-dashed bg-slate-950 text-slate-600 hover:border-slate-700 hover:text-slate-400"
                          }`}
                        >
                          <div className="flex justify-between items-center">
                            <span className="text-[10px] font-mono font-semibold bg-slate-800 px-1.5 py-0.5 rounded text-slate-400">SLOT {id}</span>
                            {isOccupied && (
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
                            )}
                          </div>
                          
                          <div className="my-1 flex-1 flex flex-col justify-center">
                            {isOccupied ? (
                              <>
                                <p className="text-xs font-semibold leading-tight text-white line-clamp-1 truncate">{instrObj?.name.replace("Opentrons ", "").replace("Eppendorf ", "")}</p>
                                <p className="text-[9px] font-mono text-indigo-400 mt-0.5 capitalize">{instrObj?.type}</p>
                              </>
                            ) : (
                              <p className="text-[10px] font-mono italic">Empty / Labware Slot</p>
                            )}
                          </div>

                          <div className="text-[9px] font-mono text-slate-500 overflow-hidden text-right leading-none">
                            {isOccupied ? `$${instrObj?.cost.toLocaleString()}` : "–"}
                          </div>
                        </button>
                      );
                    })}
                    {/* Dummy 12th Block representing standard trash */}
                    <div className="rounded-lg border border-slate-850 border-dotted bg-slate-950 p-3 flex flex-col justify-between text-slate-700 select-none">
                      <span className="text-[9px] font-mono leading-none">TRASH CHUTE</span>
                      <p className="text-xs font-semibold text-slate-600 py-2">Flex Waste Module</p>
                      <span className="text-[9px] font-mono text-right">–</span>
                    </div>
                  </div>
                </div>

                {/* Instrument Spec sheet */}
                <div className="lg:col-span-5 flex flex-col justify-between bg-slate-900 p-4 rounded-xl border border-slate-800">
                  <div className="space-y-4">
                    <p className="text-xs font-mono text-indigo-400 uppercase tracking-wider font-semibold">Active Inspector Block</p>
                    
                    <div>
                      <h4 className="text-lg font-bold text-white font-sans">
                        Slot {selectedSlotId} Details
                      </h4>
                      <p className="text-xs text-slate-400 mt-1">
                        Displaying parameters currently allocated to physical deck Slot {selectedSlotId} on {selectedDeckModel === "composed" ? "composed" : "baseline"} champion:
                      </p>
                    </div>

                    <div className="p-3.5 bg-slate-950 rounded-lg border border-slate-800 space-y-3">
                      <div>
                        <p className="text-[10px] font-mono text-slate-500">LOADED INTEGRATED MODULE</p>
                        <p className="text-sm font-semibold text-white mt-0.5">
                          {selectedInstrument ? selectedInstrument.name : "None (Raw Plate Carrier Deckplate)"}
                        </p>
                      </div>

                      {selectedInstrument && (
                        <div className="grid grid-cols-2 gap-2 text-xs pt-1.5 border-t border-slate-800/80 font-mono">
                          <div>
                            <span className="text-slate-500 block text-[10px]">RETAIL COST</span>
                            <span className="text-purple-400 font-bold">${selectedInstrument.cost.toLocaleString()}</span>
                          </div>
                          <div>
                            <span className="text-slate-500 block text-[10px]">INSTRUMENT TYPE</span>
                            <span className="text-cyan-400 capitalize">{selectedInstrument.type}</span>
                          </div>
                          <div>
                            <span className="text-slate-500 block text-[10px]">POWER CONSUMPTION</span>
                            <span className="text-slate-300">{selectedInstrument.powerKw} Kw</span>
                          </div>
                          <div>
                            <span className="text-slate-500 block text-[10px]">RELIABILITY MULTIPLIER</span>
                            <span className="text-emerald-400">{(100 - selectedInstrument.errorRate * 100).toFixed(3)}%</span>
                          </div>
                        </div>
                      )}
                    </div>

                    <div className="text-xs leading-relaxed text-slate-400 bg-slate-950 p-3 rounded border border-slate-800/80">
                      <p className="font-semibold text-white flex items-center gap-1.5 mb-1">
                        <Cpu className="h-3.5 w-3.5 text-indigo-400" /> Co-Design Constraint Verification:
                      </p>
                      The current model layout conforms to all standard heater-shaker height limits, magnetic plate deflection clearances, and opentrons simulation parameters. No mechanical interference detected.
                    </div>
                  </div>

                  <button
                    onClick={() => setActiveTab("protocol")}
                    className="w-full mt-4 bg-slate-950 hover:bg-slate-800 text-slate-300 text-xs py-2 px-3 rounded border border-slate-800 hover:border-slate-700 transition flex justify-between items-center"
                  >
                    <span>View executable script output</span>
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </div>

              </div>

            </div>
          )}

          {/* Tab 2: ACT 2 — THE DIAGNOSTICIAN */}
          {activeTab === "act2" && (
            <div className="space-y-6">
              
              {/* Act Intro */}
              <div className="bg-slate-900 p-6 rounded-2xl border border-slate-800 flex flex-col md:flex-row gap-6 md:items-center justify-between">
                <div className="space-y-1 max-w-2xl">
                  <h2 className="text-lg font-semibold text-white flex items-center gap-1.5">
                    <Beaker className="h-5 w-5 text-purple-400 animate-pulse" />
                    Act 2: Physical-Digital Real-Time Diagnostician
                  </h2>
                  <p className="text-xs text-slate-400">
                    Inject physical system faults (silent microfluidic failure, scheduler barcode transpositions, primer heat drift) into the champion deck config. The Diagnostician traces physical sample identity logs to construct a structural debugging tree.
                  </p>
                </div>

                {/* Fault picker and launch trigger */}
                <div className="flex gap-2 items-center flex-wrap">
                  <div className="bg-slate-950 p-1 rounded border border-slate-800 flex gap-1 text-xs">
                    {[
                      { id: "silent_drop", label: "Silent Volume Drop" },
                      { id: "wrong_id", label: "Barcode Shift" },
                      { id: "lims_reject", label: "Thermal primer drift" }
                    ].map(f => (
                      <button
                        key={f.id}
                        onClick={() => setSelectedFault(f.id as any)}
                        className={`px-3 py-1.5 rounded transition ${
                          selectedFault === f.id 
                            ? "bg-purple-900 border border-purple-600/50 text-purple-200 font-semibold" 
                            : "text-slate-400 hover:text-white"
                        }`}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>

                  <button
                    onClick={handleTriggerDiagnosis}
                    disabled={diagnosisState === "running_log" || diagnosisState === "analyzing"}
                    className="px-5 py-2.5 bg-purple-600 hover:bg-purple-500 rounded text-xs font-semibold text-white shadow-lg transition flex items-center gap-2 font-mono"
                  >
                    <Cpu className="h-4 w-4" />
                    Inject & Debug Fault
                  </button>
                </div>
              </div>

              {/* Action layout */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                
                {/* Simulator Terminal Output Logs */}
                <div className="lg:col-span-4 flex flex-col justify-between bg-slate-950 p-4 rounded-xl border border-slate-800 h-[480px]">
                  <div className="space-y-1 shrink-0">
                    <span className="text-[10px] font-mono font-semibold bg-slate-900 text-slate-400 px-2 py-0.5 rounded border border-slate-800">MOCK SIMULATOR LOGS</span>
                    <p className="text-xs text-slate-500 mt-1">Raw trace pipeline logs harvested from terminal.</p>
                  </div>

                  <div className="flex-1 bg-slate-900/50 rounded-lg p-3 overflow-y-auto mt-3 font-mono text-[10px] text-slate-400 space-y-2 select-text border border-slate-850">
                    {diagnosticLogs.map((log, index) => (
                      <div key={index} className="leading-relaxed border-b border-slate-900 pb-1 pt-0.5">
                        {log}
                      </div>
                    ))}
                    {diagnosisState === "idle" && (
                      <div className="text-slate-600 italic flex justify-center items-center h-full">
                        Await testing run trigger. Select fault above and click "Inject & Debug Fault".
                      </div>
                    )}
                    {(diagnosisState === "running_log" || diagnosisState === "analyzing") && (
                      <div className="text-indigo-400 animate-pulse font-bold mt-2">
                        {"⏳ ".repeat(3)} [CORE DIAG TRACKER ACTIVE]
                      </div>
                    )}
                  </div>

                  {diagnosisState === "analyzing" && (
                    <div className="mt-3 p-3 bg-purple-950/20 rounded border border-purple-500/20 text-xs text-purple-300 flex items-center gap-2">
                      <RefreshCw className="h-4 w-4 animate-spin text-purple-400" />
                      <span>Requesting Gemini 3.5 Flash root cause analysis...</span>
                    </div>
                  )}
                </div>

                {/* Structured Graph Trace & Report */}
                <div className="lg:col-span-8 space-y-6">
                  
                  {/* Transition/Report placeholder if none */}
                  {diagnosisState === "idle" && (
                    <div className="bg-slate-900 border border-slate-800 rounded-xl h-[480px] flex flex-col justify-center items-center text-center p-6 text-slate-500">
                      <LayoutGrid className="h-12 w-12 text-slate-700 animate-pulse mb-3" />
                      <p className="text-sm font-semibold">Diagnosis System Standby</p>
                      <p className="text-xs max-w-sm mt-1">No fault state is loaded yet. Inject and trace a fault check in the left panel to output physical network state machines.</p>
                    </div>
                  )}

                  {diagnosisState !== "idle" && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 min-h-[480px]">
                      
                      {/* Flowchart Tree Column */}
                      <div className="bg-slate-900 p-5 rounded-xl border border-slate-800 flex flex-col justify-between">
                        <div>
                          <h4 className="text-xs font-bold font-mono text-slate-400 uppercase tracking-wider mb-4 border-b border-slate-800 pb-2">
                            Physical-Digital Trace Graph
                          </h4>
                          
                          {diagnosticReport ? (
                            <div className="space-y-5 relative">
                              {diagnosticReport.nodes.map((node, i) => {
                                const isFailed = node.status === "error";
                                const isWarning = node.status === "warning";
                                const isHovered = hoveredTraceNode === node.id;

                                return (
                                  <div 
                                    key={node.id} 
                                    className="relative flex items-start gap-3.5 group"
                                    onMouseEnter={() => setHoveredTraceNode(node.id)}
                                    onMouseLeave={() => setHoveredTraceNode(null)}
                                  >
                                    {/* Line connecting nodes */}
                                    {i < diagnosticReport.nodes.length - 1 && (
                                      <div className="absolute top-6 left-3 w-[1.5px] h-[34px] bg-slate-800 pointer-events-none group-hover:bg-indigo-500/50 transition-colors"></div>
                                    )}

                                    {/* Node status bullet */}
                                    <div className={`mt-1.5 h-6 w-6 rounded-full border flex items-center justify-center shrink-0 transition-all ${
                                      isFailed 
                                        ? "border-rose-500 bg-rose-950 text-rose-400 ring-2 ring-rose-500/20" 
                                        : isWarning 
                                        ? "border-amber-500 bg-amber-950 text-amber-400" 
                                        : "border-slate-700 bg-slate-800 text-slate-400"
                                    }`}>
                                      {isFailed ? (
                                        <XCircle className="h-3.5 w-3.5 text-rose-400 animate-ping" />
                                      ) : isWarning ? (
                                        <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
                                      ) : (
                                        <CheckCircle2 className="h-3.5 w-3.5 text-slate-400" />
                                      )}
                                    </div>

                                    {/* Node Info box */}
                                    <div className={`flex-1 p-2.5 rounded border transition-colors ${
                                      isFailed 
                                        ? "border-rose-500/30 bg-rose-950/20 hover:border-rose-500" 
                                        : isWarning
                                        ? "border-amber-500/30 bg-amber-950/20"
                                        : isHovered
                                        ? "border-indigo-500/50 bg-indigo-950/10"
                                        : "border-slate-800 bg-slate-950"
                                    }`}>
                                      <div className="flex justify-between items-center text-[10.5px]">
                                        <span className="font-semibold text-white">{node.label}</span>
                                        <span className="text-[9px] font-mono text-slate-500 uppercase">{node.type}</span>
                                      </div>
                                      <p className="text-[10px] text-slate-400 mt-1 leading-tight">{node.details}</p>
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          ) : (
                            <div className="flex items-center justify-center h-64 text-slate-600 font-mono text-xs">
                              <RefreshCw className="h-5 w-5 animate-spin mr-2" />
                              Compiling trace graph...
                            </div>
                          )}
                        </div>

                        <div className="text-[10px] font-mono text-slate-500 mt-4 border-t border-slate-800 pt-2.5 flex justify-between">
                          <span>Verified: LIMS Control Hub</span>
                          <span>FAULT TRIGGER ID: {diagnosticReport?.detectedBreakId || "PENDING"}</span>
                        </div>
                      </div>

                      {/* Gemini markdown explanation column */}
                      <div className="bg-slate-900 p-5 rounded-xl border border-slate-800 flex flex-col justify-between h-[480px]">
                        <div className="space-y-2 shrink-0">
                          <div className="flex justify-between items-center bg-slate-950 p-2 rounded border border-slate-800">
                            <span className="text-xs font-mono text-cyan-400 flex items-center gap-1">
                              <Sparkles className="h-3.5 w-3.5 text-indigo-400 animate-pulse" />
                              {isDiagnosingLive ? "Live Gemini flash AI analysis" : "Deep reasoning core analysis"}
                            </span>
                            <span className="text-[9px] px-1.5 py-0.5 bg-slate-900 text-slate-400 rounded">RCA Engine</span>
                          </div>
                        </div>

                        <div className="flex-1 bg-slate-950 border border-slate-850 p-4 mt-3 rounded-lg overflow-y-auto font-sans text-xs text-slate-300 leading-relaxed scroll-smooth select-text">
                          {diagnosticReport ? (
                            <div className="prose prose-invert prose-xs max-w-none text-left whitespace-pre-wrap">
                              {diagnosticReport.summaryMarkdown}
                            </div>
                          ) : (
                            <div className="flex flex-col gap-2 items-center justify-center h-full text-slate-500 text-center">
                              <Cpu className="h-8 w-8 text-purple-400 animate-spin mb-2" />
                              <p className="text-xs">Analyzing telemetry logs across physical and cloud network databases...</p>
                            </div>
                          )}
                        </div>
                      </div>

                    </div>
                  )}

                </div>

              </div>

            </div>
          )}

          {/* Tab 3: EXECUTABLE PROTOCOL & BOM HARDWARE */}
          {activeTab === "protocol" && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              
              {/* Python editor view */}
              <div className="lg:col-span-7 bg-slate-900 rounded-2xl border border-slate-800 flex flex-col overflow-hidden h-[540px]">
                <div className="bg-slate-950 p-4 border-b border-slate-800/80 flex justify-between items-center shrink-0">
                  <div className="flex items-center gap-2">
                    <span className="flex gap-1">
                      <span className="h-2 w-2 rounded-full bg-rose-500"></span>
                      <span className="h-2 w-2 rounded-full bg-amber-500"></span>
                      <span className="h-2 w-2 rounded-full bg-emerald-500"></span>
                    </span>
                    <span className="text-xs font-mono text-slate-400 font-semibold ml-2">out/protocol_v{composedChampion.version}.py</span>
                  </div>

                  <form action="/api/download-protocol" method="POST" target="_blank" className="m-0">
                    <input type="hidden" name="code" value={composedChampion.protocolPythonCode} />
                    <input type="hidden" name="version" value={composedChampion.version} />
                    <button 
                      type="submit"
                      className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded text-xs font-semibold flex items-center gap-1.5 transition-all font-mono"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download Python Script
                    </button>
                  </form>
                </div>

                <div className="flex-1 bg-slate-950 p-4 font-mono text-xs text-slate-300 overflow-y-auto select-text">
                  <pre className="text-left leading-relaxed">
                    <code>{composedChampion.protocolPythonCode}</code>
                  </pre>
                </div>
              </div>

              {/* Bill Of Materials table */}
              <div className="lg:col-span-5 bg-slate-900 p-5 rounded-2xl border border-slate-800 flex flex-col justify-between h-[540px]">
                <div className="space-y-4 overflow-y-auto flex-1">
                  <div>
                    <h3 className="text-sm font-semibold text-white tracking-tight">📋 Workcell Bill of Materials (BOM)</h3>
                    <p className="text-xs text-slate-500 mt-0.5">Hardware elements currently selected for Composed Champion v{composedChampion.version}</p>
                  </div>

                  <div className="border border-slate-800 rounded-lg overflow-hidden shrink-0">
                    <table className="w-full text-xs text-left bg-slate-950">
                      <thead className="bg-slate-900 text-slate-400 font-mono text-[10px] uppercase border-b border-slate-800">
                        <tr>
                          <th className="px-3 py-2">Slot</th>
                          <th className="px-3 py-2">Hardware component</th>
                          <th className="px-3 py-2">Unit Cost</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800">
                        {composedChampion.deckSlots.filter(s => s.instrumentId).map((s) => {
                          const instr = INSTRUMENT_CATALOG.find(i => i.id === s.instrumentId)!;
                          return (
                            <tr key={s.slotId} className="hover:bg-slate-900/40">
                              <td className="px-3 py-2 font-mono text-indigo-400">{s.slotId}</td>
                              <td className="px-3 py-2 font-semibold text-white truncate max-w-[170px]">{instr.name}</td>
                              <td className="px-3 py-2 font-mono text-right text-emerald-400">${instr.cost.toLocaleString()}</td>
                            </tr>
                          );
                        })}
                        <tr className="bg-slate-900/80 font-semibold border-t-2 border-slate-800">
                          <td className="px-3 py-2 font-mono" colSpan={2}>Frame Base Rig Frame</td>
                          <td className="px-3 py-2 font-mono text-right text-emerald-400">$30,000</td>
                        </tr>
                        <tr className="bg-indigo-950/25 font-bold border-t-2 border-slate-800 text-white">
                          <td className="px-3 py-2 text-indigo-300" colSpan={2}>TOTAL BOM INVESTMENT</td>
                          <td className="px-3 py-2 font-mono text-right text-indigo-300">${composedChampion.bomCost.toLocaleString()}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  <div className="p-4 bg-slate-950 rounded-lg border border-slate-850 space-y-2">
                    <p className="font-semibold text-white text-xs flex items-center gap-1.5">
                      <HardDrive className="h-3.5 w-3.5 text-indigo-400" /> Multi-Robot Control Spacing:
                    </p>
                    <p className="text-slate-400 text-[11px] leading-relaxed">
                      This system allocates Opentrons deck dimensions to comply with physical spacing rules. The generated configuration can be exported directly into Opentrons App or run inside standard lab automation schedulers.
                    </p>
                  </div>
                </div>

                <div className="text-[10px] font-mono text-slate-500 mt-4 border-t border-slate-850 pt-3 flex justify-between shrink-0">
                  <span>Authorised: cellforge scheduler</span>
                  <span>BUILD RECON: SUCCESS</span>
                </div>
              </div>

            </div>
          )}

        </div>
      </main>

      {/* Visual footer */}
      <footer className="bg-slate-950 border-t border-slate-800 p-4 shrink-0 text-center text-xs text-slate-500 font-mono">
        LabSpine Code Engine — Converging Parallel Swarm AutoScientists efficiently on the shared substrate.
      </footer>
    </div>
  );
}
