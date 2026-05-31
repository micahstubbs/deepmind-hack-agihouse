/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import express, { Request, Response } from "express";
import path from "path";
import { createServer as createViteServer } from "vite";
import { GoogleGenAI, Type } from "@google/genai";
import { generateSimulatorTrace } from "./src/data/cellforge";

async function startServer() {
  const app = express();
  const PORT = Number(process.env.PORT || 8080);

  app.use(express.json());

  // API Route - Health Check
  app.get("/api/health", (req: Request, res: Response) => {
    res.json({ status: "ok", timestamp: new Date().toISOString() });
  });

  // API Route - Diagnostician Step via server-side Gemini 3.5 Flash
  app.post("/api/diagnose", async (req: Request, res: Response) => {
    const { faultInjected } = req.body;
    
    if (!faultInjected || !["silent_drop", "wrong_id", "lims_reject"].includes(faultInjected)) {
      res.status(400).json({ error: "Invalid fault type injected." });
      return;
    }

    const traceLogs = generateSimulatorTrace(faultInjected);
    const geminiApiKey = process.env.GEMINI_API_KEY;

    // Check if API key is valid or placeholder or missing
    const isApiKeyConfigured = !!geminiApiKey && geminiApiKey !== "MY_GEMINI_API_KEY" && geminiApiKey.trim() !== "";

    if (!isApiKeyConfigured) {
      // Return beautiful pre-crafted detailed structured analysis as high-fidelity fallback
      // indicating how Gemini would analyze this, so the app remains fully functional
      // even in environments with pending api keys.
      const simulatedReport = getSimulatedDiagnosis(faultInjected, traceLogs, false);
      res.json(simulatedReport);
      return;
    }

    try {
      // Lazy initialization of GoogleGenAI
      const ai = new GoogleGenAI({
        apiKey: geminiApiKey,
        httpOptions: {
          headers: {
            "User-Agent": "aistudio-build",
          },
        },
      });

      const prompt = `You are "The Diagnostician", an expert lab automation system debugging agent.
An operator has injected a break/fault of type "${faultInjected}" during a robotic assay workflow.
Here are the simulated physical, network, and bioinformatics system logs:
\`\`\`
${traceLogs}
\`\`\`

Analyze the sequence of events across:
1. ROBOT (Opentrons physical hardware, sensors, aspirating, dispensing, gripper coordinates)
2. LIMS (Laboratory Information Management System barcode scans, plate mappings, verification checks)
3. BIOINFORMATICS (Pipeline sequence aligners, coverage checkers, zero-variance assays)

Perform a Root Cause Analysis (RCA). Follow individual sample identities and pinpoint where physical reality diverged from physical-digital state machine records. Create a structured chart explaining the break.

Provide your output in valid, parseable JSON format matching this schema:
{
  "faultInjected": "${faultInjected}",
  "detectedBreakId": "string (the node ID in the array below that explicitly failed)",
  "summaryMarkdown": "string (A beautifully formatted, deep explanatory markdown report for Act 2 of the dashboard, clearly summarizing the findings)",
  "nodes": [
    {
      "id": "string",
      "label": "string (e.g., 'Opentrons Flex Tip Pickup')",
      "type": "robots" | "lims" | "bioinformatics",
      "status": "success" | "warning" | "error",
      "details": "string (brief sub-logs or sensor values)",
      "timestamp": "string (ISO timestamp matching or corresponding to the logs)",
      "linksTo": ["array of next target node IDs in the workflow diagram"]
    }
  ]
}

Ensure there are exactly 5-8 chronological nodes tracing the workflow from initial tip loading to bioinformatics rejection. Set nodes in a correct logical sequence via physical 'linksTo' connections.
Make sure the downstream clobbered steps also report "warning" or "error".
Ensure the output is STRICTLY valid, parseable JSON only. No markdown fences around JSON, write pure JSON keys.`;

      const response = await ai.models.generateContent({
        model: "gemini-3.5-flash",
        contents: prompt,
        config: {
          responseMimeType: "application/json",
          responseSchema: {
            type: Type.OBJECT,
            properties: {
              faultInjected: { type: Type.STRING },
              detectedBreakId: { type: Type.STRING },
              summaryMarkdown: { type: Type.STRING },
              nodes: {
                type: Type.ARRAY,
                items: {
                  type: Type.OBJECT,
                  properties: {
                    id: { type: Type.STRING },
                    label: { type: Type.STRING },
                    type: { type: Type.STRING },
                    status: { type: Type.STRING },
                    details: { type: Type.STRING },
                    timestamp: { type: Type.STRING },
                    linksTo: {
                      type: Type.ARRAY,
                      items: { type: Type.STRING }
                    }
                  },
                  required: ["id", "label", "type", "status", "details", "timestamp", "linksTo"]
                }
              }
            },
            required: ["faultInjected", "detectedBreakId", "summaryMarkdown", "nodes"]
          }
        }
      });

      const responseText = response.text || "";
      const parsed = JSON.parse(responseText.trim());
      res.json({ ...parsed, liveGeminiGen: true });

    } catch (err: any) {
      console.error("Gemini Diagnostician Error:", err);
      // Fallback in case of rate limits or transient errors
      const simulatedReport = getSimulatedDiagnosis(faultInjected, traceLogs, true, err.message);
      res.json(simulatedReport);
    }
  });

  // API Route - Download Protocol
  app.post("/api/download-protocol", (req: Request, res: Response) => {
    const { code, version } = req.body;
    res.setHeader("Content-Disposition", `attachment; filename="protocol_v${version || 1}.py"`);
    res.setHeader("Content-Type", "text/x-python");
    res.send(code || "# empty protocol");
  });

  // Vite middleware for development
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), "dist");
    app.use(express.static(distPath));
    app.get("*", (req: Request, res: Response) => {
      res.sendFile(path.join(distPath, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`[LabSpine Central Node Server] Live on http://0.0.0.0:${PORT}`);
  });
}

// Pre-defined high fidelity simulated diagnostic outputs for robust offline support
function getSimulatedDiagnosis(
  fault: "silent_drop" | "wrong_id" | "lims_reject",
  rawLogs: string,
  wasError: boolean,
  errorMsg?: string
) {
  const timestamp = new Date().toISOString();
  let detectedBreakId = "";
  let summaryMarkdown = "";
  let nodes: any[] = [];

  const footerNotice = wasError 
    ? `\n\n> ⚠️ *Live Gemini API returned an error (${errorMsg || "unknown"}), showing local deterministic fallback.*`
    : `\n\n> ℹ️ *To enable real-time live-reasoning via Gemini 3.5 Flash, place your \`GEMINI_API_KEY\` in Settings > Secrets.*`;

  if (fault === "silent_drop") {
    detectedBreakId = "node_dispense";
    summaryMarkdown = `### 🔬 Diagnostician Root-Cause Analysis (Silent Drop)
- **Primary Failure**: Fluidics-level vacuometric breach.
- **Physical Delta**: Multi-channel Pipette node failed to achieve airtight seal on OT-2 Flex deck Slot 3. The simulator logged a \`Pressure drop detected at Tip Node 4\`, causing a complete absence of reagent volume extraction despite standard mechanical height-translation completing.
- **Propagation Vector**: The physical aspiration volume was **0.00ul** instead of the planned **150ul** (a silent drop).
- **Secondary Break**: During spectrophotometric assay analysis, the plate reader returned \`absorbance values of 0.000\`. LIMS checked Plate barcode \`PL-772921\` but flagged low absorbance calibration warnings.
- **Root Resolution**: Replace tip seal grommet on Right-Channel P300. Inject a vacuum check step using micro-fluidic pressure monitoring prior to aspiration.

#### 📁 System Architecture Trace
\`\`\`
Pipette Seal Breach ──► [Empty Well Target] ──► [Zero Absorbance Scan] ──► bioinformatics ZeroVariance Alert
\`\`\`
${footerNotice}`;

    nodes = [
      { id: "node_start", label: "AXES Homing & Check", type: "robots", status: "success", details: "All axes calibrated. Opentrons Gripper connected.", timestamp, linksTo: ["node_pickup"] },
      { id: "node_pickup", label: "Pipette Tip Selection", type: "robots", status: "success", details: "300ul tips selected from Slot 1.", timestamp, linksTo: ["node_aspirate"] },
      { id: "node_aspirate", label: "Reagent Aspiration", type: "robots", status: "warning", details: "Aspirated 150ul. Warning: vacuometric pressure dropping.", timestamp, linksTo: ["node_dispense"] },
      { id: "node_dispense", label: "Assay Plate Dispensing", type: "robots", status: "error", details: "Failure: Silent drop. Plate well contains zero volumes.", timestamp, linksTo: ["node_lims_verify"] },
      { id: "node_lims_verify", label: "LIMS Barcode Audit", type: "lims", status: "warning", details: "Plate PL-772921 scanned. Absorbance read: 0.000.", timestamp, linksTo: ["node_bioinf_align"] },
      { id: "node_bioinf_align", label: "Sequence Alignment", type: "bioinformatics", status: "error", details: "Aborted: ZeroVarianceException. No genomic fragments matching standard PCR profile template.", timestamp, linksTo: [] }
    ];
  } else if (fault === "wrong_id") {
    detectedBreakId = "node_lims_id";
    summaryMarkdown = `### 🔬 Diagnostician Root-Cause Analysis (ID Mismatch)
- **Primary Failure**: State Tracking Mismatch (Physical-Digital Divergence).
- **Physical Delta**: Opentrons Gripper correctly and precisely moved physical plate \`PL-883921\` from Slot 2 to Plate Reader (Slot 5).
- **Propagation Vector**: Standard sequencing multiplexing controls expected Plate \`PL-883922\`. However, the cell model PCR instructions were compiled with indices for \`PL-883921\`, swapping metadata positions.
- **Root Resolution**: Re-run the cellforge LIMS tracker. Tighten verification rules in the central executor block to block Gripper dispatch unless barcodes are verified in situ.

#### 📁 System Architecture Trace
\`\`\`
Index Transposition ──► [Physical Swap] ──► [Plate Reader Detection: PL-883921] ──► LIMS State Mismatch Rejection
\`\`\`
${footerNotice}`;

    nodes = [
      { id: "node_start", label: "Gripper Plate Grab", type: "robots", status: "success", details: "Flex Gripper picked up plate from Slot 2.", timestamp, linksTo: ["node_transfer"] },
      { id: "node_transfer", label: "Plate Read Slot Load", type: "robots", status: "success", details: "Loaded plate to Slot 5 successfully.", timestamp, linksTo: ["node_lims_id"] },
      { id: "node_lims_id", label: "LIMS Metadata Mapping", type: "lims", status: "error", details: "Mismatched ID on barcode. Detected 'PL-883921' while scheduler expected 'PL-883922'.", timestamp, linksTo: ["node_central_warn"] },
      { id: "node_central_warn", label: "Central Bus Alarm", type: "lims", status: "warning", details: "Lost tracking. Plate layout flag suspended.", timestamp, linksTo: ["node_prep_reject"] },
      { id: "node_prep_reject", label: "Bioinformatics Alignment", type: "bioinformatics", status: "error", details: "Fastq generation terminated. Metadata mismatch on demultiplex index.", timestamp, linksTo: [] }
    ];
  } else {
    detectedBreakId = "node_temp_drift";
    summaryMarkdown = `### 🔬 Diagnostician Root-Cause Analysis (LIMS QA Reject)
- **Primary Failure**: Instrument Thermal Out-Of-Bounds.
- **Physical Delta**: Shaker-incubation thermal system drifted +8.5C above configured PCR buffer limit during incubation steps.
- **Propagation Vector**: Protein denaturation occurs instantaneously above threshold limits, decomposing enzymatic PCR primers. Residual absorbance peaks at 230nm dropped below expected range (0.81 ratio vs 1.8 expected).
- **Root Resolution**: Run magnetic self-calibration. Re-verify BioShake module thermo-resistance sensor array.

#### 📁 System Architecture Trace
\`\`\`
Incubator Thermal Spike (+8.5C) ──► Primers Decomposed ──► Low 230nm Peak ──► LIMS QA Filter Flagged Reject
\`\`\`
${footerNotice}`;

    nodes = [
      { id: "node_start", label: "Decanting Engage", type: "robots", status: "success", details: "Magnetic support engaged at 14mm on Opentrons magnet.", timestamp, linksTo: ["node_shake"] },
      { id: "node_shake", label: "Thermomixer Step", type: "robots", status: "success", details: "BioShake incubation run for 5 minutes.", timestamp, linksTo: ["node_temp_drift"] },
      { id: "node_temp_drift", label: "Thermal Audit Fail", type: "robots", status: "error", details: "Thermal calibration drifted +8.5C over target setpoint. Primers damaged.", timestamp, linksTo: ["node_qc_verify"] },
      { id: "node_qc_verify", label: "LIMS Absorbance Check", type: "lims", status: "error", details: "QC Filter failed run PL-2309: Spectrophotometer read 0.81 (Expected: >1.8).", timestamp, linksTo: ["node_bioinf_spike"] },
      { id: "node_bioinf_spike", label: "Bioinformatics Spikes", type: "bioinformatics", status: "warning", details: "Spike-in sequence rejected. Target cDNA concentrations insufficient.", timestamp, linksTo: [] }
    ];
  }

  return {
    faultInjected: fault,
    detectedBreakId,
    summaryMarkdown,
    nodes
  };
}

startServer();
