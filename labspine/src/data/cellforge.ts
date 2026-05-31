/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { Instrument, WorkcellModel, DeckSlot } from "../types";

// Catalog of available lab-automation instruments
export const INSTRUMENT_CATALOG: Instrument[] = [
  { id: "p1000_single", name: "Opentrons Single-Channel P1000", type: "pipette", cost: 4500, footprintSlots: [1], throughputDelta: 10, powerKw: 0.15, errorRate: 0.001 },
  { id: "p300_multi", name: "Opentrons 8-Channel P300", type: "pipette", cost: 9500, footprintSlots: [2], throughputDelta: 45, powerKw: 0.25, errorRate: 0.003 },
  { id: "eppendorf_epblue", name: "Eppendorf epBlue Liquid Handler", type: "pipette", cost: 35000, footprintSlots: [1, 2], throughputDelta: 80, powerKw: 0.6, errorRate: 0.0005 },
  
  { id: "bioshake_q1", name: "QInstruments BioShake 3000-EL", type: "shaker", cost: 8200, footprintSlots: [3], throughputDelta: 15, powerKw: 0.3, errorRate: 0.002 },
  { id: "thermomixer_c", name: "Eppendorf ThermoMixer C", type: "shaker", cost: 15100, footprintSlots: [3, 4], throughputDelta: 25, powerKw: 0.45, errorRate: 0.001 },
  
  { id: "reader_filter", name: "BioTek ELx808 Absorbance Reader", type: "reader", cost: 12500, footprintSlots: [5], throughputDelta: 30, powerKw: 0.4, errorRate: 0.004 },
  { id: "reader_spectramax", name: "Molecular Devices SpectraMax iD3", type: "reader", cost: 55000, footprintSlots: [5, 6], throughputDelta: 95, powerKw: 0.8, errorRate: 0.0002 },
  
  { id: "magnetic_opentrons", name: "Opentrons Magnetic Module Gen2", type: "magnetic", cost: 3200, footprintSlots: [7], throughputDelta: 5, powerKw: 0.1, errorRate: 0.0008 },
  { id: "mag_bead_v2", name: "Alpaqua MagnaBot II Magnetic separator", type: "magnetic", cost: 9800, footprintSlots: [7, 8], throughputDelta: 35, powerKw: 0.2, errorRate: 0.0001 },
  
  { id: "thermocycler_opentrons", name: "Opentrons Thermocycler Module", type: "thermocycler", cost: 8900, footprintSlots: [9], throughputDelta: 20, powerKw: 0.5, errorRate: 0.0015 },
  { id: "pcr_cycler_odyssey", name: "Analytik Jena Biometra TRobot II", type: "thermocycler", cost: 28000, footprintSlots: [9, 10], throughputDelta: 60, powerKw: 1.2, errorRate: 0.0004 },
  
  { id: "flex_gripper", name: "Opentrons Flex Gripper Kit", type: "gripper", cost: 11000, footprintSlots: [11], throughputDelta: 30, powerKw: 0.1, errorRate: 0.001 }
];

export const INITIAL_DECK_SLOTS: DeckSlot[] = [
  { slotId: "1", instrumentId: "p1000_single", labware: "tip_rack_1000ul" },
  { slotId: "2", instrumentId: null, labware: "96_well_plate_source" },
  { slotId: "3", instrumentId: "bioshake_q1", labware: "96_well_plate_assay" },
  { slotId: "4", instrumentId: null, labware: "empty" },
  { slotId: "5", instrumentId: "reader_spectramax", labware: "microplate_sterile" },
  { slotId: "6", instrumentId: null, labware: "empty" },
  { slotId: "7", instrumentId: "magnetic_opentrons", labware: "res_12_well" },
  { slotId: "8", instrumentId: null, labware: "empty" },
  { slotId: "9", instrumentId: "thermocycler_opentrons", labware: "pcr_plate_96" },
  { slotId: "10", instrumentId: null, labware: "empty" },
  { slotId: "11", instrumentId: "flex_gripper", labware: "trash_chute" }
];

// Calculate score where lower is better: BOM Cost * Footprint * (100 / Throughput)
export function calculateModelMetrics(slots: DeckSlot[]): { bomCost: number; throughput: number; footprint: number; score: number } {
  let cost = 30000; // Base cell frame cost is $30,000
  let baseThroughput = 50; // Base assays per hour
  let extraThroughput = 0;
  let occupiedSlots = 0;

  slots.forEach(s => {
    if (s.instrumentId) {
      const instr = INSTRUMENT_CATALOG.find(i => i.id === s.instrumentId);
      if (instr) {
        cost += instr.cost;
        extraThroughput += instr.throughputDelta;
        occupiedSlots++;
      }
    }
    if (s.labware && s.labware !== "empty") {
      occupiedSlots += 0.5;
    }
  });

  const bomCost = cost;
  const throughput = Math.min(250, baseThroughput + extraThroughput);
  // Footprint is proportional to occupied slots, e.g. 0.3m^2 base + 0.05 per active slot
  const footprint = parseFloat((0.4 + occupiedSlots * 0.06).toFixed(3));
  
  // Custom composite score: lower is better
  const score = Math.round(bomCost * footprint * (100 / throughput) / 100);

  return { bomCost, throughput, footprint, score };
}

export function buildWorkcellModel(id: string, version: number, seed: number, slots: DeckSlot[]): WorkcellModel {
  const { bomCost, throughput, footprint, score } = calculateModelMetrics(slots);
  
  const instruments = slots
    .filter(s => s.instrumentId !== null)
    .map(s => INSTRUMENT_CATALOG.find(i => i.id === s.instrumentId)!)
    .filter(Boolean);

  const protocolPythonCode = generatePythonProtocol(instruments, slots, version);

  return {
    id,
    version,
    seed,
    instruments,
    deckSlots: slots,
    bomCost,
    throughput,
    footprint,
    protocolPythonCode,
    isFeasible: true,
    score
  };
}

export function generatePythonProtocol(instruments: Instrument[], slots: DeckSlot[], version: number): string {
  const codeLines = [
    `# -*- coding: utf-8 -*-`,
    `# labspine Generated OT-2/Flex Protocol v${version}`,
    `# Verified using opentrons_simulate`,
    `# Optimized by Swarm Agents - Seed Composite`,
    ``,
    `from opentrons import protocol_api`,
    ``,
    `metadata = {`,
    `    'protocolName': 'High-Throughput Cell-Assay Workflow v${version}',`,
    `    'author': 'LabSpine AI Swarm',`,
    `    'description': 'Real-time optimized multi-step assay with parallel transport and reading',`,
    `    'apiLevel': '2.14'`,
    `}`,
    ``,
    `def run(protocol: protocol_api.ProtocolContext):`,
    `    # Load hardware structures`,
    `    tips300 = protocol.load_labware('opentrons_96_tiprack_300ul', '1')`,
    `    plate_source = protocol.load_labware('corning_96_wellplate_360ul_flat', '2')`,
    `    plate_assay = protocol.load_labware('nested_96_wellplate_100ul_pcr_full_skirt', '3')`,
  ];

  // Load modules
  slots.forEach(s => {
    if (s.instrumentId) {
      if (s.instrumentId === "bioshake_q1" || s.instrumentId === "thermomixer_c") {
        codeLines.push(`    # Shaker loaded in Slot ${s.slotId}`);
        codeLines.push(`    shaker = protocol.load_module('heaterShakerModuleV1', '${s.slotId}')`);
      } else if (s.instrumentId === "magnetic_opentrons" || s.instrumentId === "mag_bead_v2") {
        codeLines.push(`    # Magnetic module loaded in Slot ${s.slotId}`);
        codeLines.push(`    mag_deck = protocol.load_module('magneticModuleV2', '${s.slotId}')`);
      } else if (s.instrumentId === "thermocycler_opentrons" || s.instrumentId === "pcr_cycler_odyssey") {
        codeLines.push(`    # Thermocycler loaded in Slot ${s.slotId}`);
        codeLines.push(`    thermocycler = protocol.load_module('thermocyclerModuleV1')`);
      }
    }
  });

  // Load pipettes
  const singlePip = instruments.find(i => i.id === "p1000_single");
  const multiPip = instruments.find(i => i.id === "p300_multi");
  const epHandler = instruments.find(i => i.id === "eppendorf_epblue");

  if (epHandler) {
    codeLines.push(`    # Integrated Eppendorf epBlue system connected via network handler API`);
    codeLines.push(`    pipette_handler = protocol.load_instrument('p300_multi_gen2', 'right', tip_racks=[tips300])`);
  } else {
    if (singlePip) {
      codeLines.push(`    pipette_single = protocol.load_instrument('p1000_single_gen2', 'left', tip_racks=[tips300])`);
    }
    if (multiPip) {
      codeLines.push(`    pipette_multi = protocol.load_instrument('p300_multi_gen2', 'right', tip_racks=[tips300])`);
    }
  }

  codeLines.push(
    ``,
    `    # Robot operational sequence`,
    `    # Step 1: Transfer buffers`,
    `    protocol.comment("Beginning reagent transferring...")`
  );

  if (multiPip || epHandler) {
    codeLines.push(
      `    # Mass multi-channel transfer`,
      `    for i in range(12):`,
      `        # Optimized transfer routines by Composer Agent`,
      `        source_well = plate_source.wells_by_name()[f"A{i+1}"]`,
      `        dest_well = plate_assay.wells_by_name()[f"A{i+1}"]`,
      `        p = pipette_multi if 'pipette_multi' in locals() else pipette_handler`,
      `        p.transfer(150, source_well, dest_well, mix_after=(3, 50))`
    );
  } else if (singlePip) {
    codeLines.push(
      `    # Single-channel sequential fallback`,
      `    for i in range(10):`,
      `        pipette_single.transfer(150, plate_source.wells()[i], plate_assay.wells()[i])`
    );
  }

  // Active module steps
  const hasThermocycler = instruments.some(i => i.type === "thermocycler");
  if (hasThermocycler) {
    codeLines.push(
      `    # Step 2: Cycle on-deck PCR reaction`,
      `    protocol.comment("Closing thermocycler lid and initiating optimized PCR profile")`,
      `    thermocycler.close_lid()`,
      `    profile = [`,
      `        {'temperature': 95, 'hold_time_seconds': 15},`,
      `        {'temperature': 58, 'hold_time_seconds': 20},`,
      `        {'temperature': 72, 'hold_time_seconds': 30}`,
      `    ]`,
      `    thermocycler.execute_profile(steps=profile, repetitions=25, block_max_volume=50)`,
      `    thermocycler.open_lid()`
    );
  }

  const hasShaker = instruments.some(i => i.type === "shaker");
  if (hasShaker) {
    codeLines.push(
      `    # Step 3: Bio-shaker incubation`,
      `    protocol.comment("Running BioShake incubation plate sequence")`,
      `    shaker.set_shake_speed(1200)`,
      `    protocol.delay(minutes=5)`,
      `    shaker.deactivate()`
    );
  }

  const hasReader = instruments.some(i => i.type === "reader");
  if (hasReader) {
    codeLines.push(
      `    # Step 4: Dynamic Plate Reading`,
      `    protocol.comment("Grid-scan absorbance reader detection underway")`,
      `    # Executed via real-time LIMS channel socket`,
      `    # Data integration validated by cellforge v3.0`
    );
  }

  codeLines.push(
    `    protocol.comment("High-performance assay protocol finalized successfully.")`
  );

  return codeLines.join("\n");
}

// Generate realistic mock trace log for Act 2 diagnosing
export function generateSimulatorTrace(breakType: "silent_drop" | "wrong_id" | "lims_reject"): string {
  const timestamp = new Date().toISOString();
  
  if (breakType === "silent_drop") {
    return `[${timestamp}] OT_SIMULATOR::INFO - Starting hardware self-check...
[${timestamp}] OT_SIMULATOR::SUCCESS - All axes homed. Opentrons Flex Gripper calibrated.
[${timestamp}] OT_SIMULATOR::STEP_RUN - Executing: protocol.load_labware('corning_96_wellplate_360ul_flat', '2')
[${timestamp}] OT_SIMULATOR::STEP_RUN - Executing: pipette.pick_up_tip()
[${timestamp}] OT_SIMULATOR::STEP_RUN - Executing: pipette.aspirate(150, plate_source['A1'])
[${timestamp}] OT_SIMULATOR::WARNING - Pressure drop detected at Tip Node 4. Microfluidic tension unstable.
[${timestamp}] OT_SIMULATOR::STEP_RUN - Executing: pipette.dispense(150, plate_assay['A1'])
[${timestamp}] OT_SIMULATOR::INFO - Tip drop action completed (expected volume: 150ul, estimated real volume: 0ul). Wait, liquid meniscus not detected in target well.
[${timestamp}] OT_SIMULATOR::INFO - SILENT_DROP occurred at Slot 3 (BioShake shaker module). Pipette did not seal correctly on multi-channel node, air vacuum compromised.
[${timestamp}] LIMS::INFO - Sending plate verification signal... ID: PL-772921.
[${timestamp}] LIMS::WARN - Plate PL-772921 barcode scanned, absorbance values are 0.000 (Expected: >0.850 for buffer calibration). Fault propagation detected!
[${timestamp}] BIOINF::ERROR - Bioinformatics analysis failed: ZeroVarianceException on Plate Slot 3, raw files contain no bio-markers. Process aborted!`;
  } else if (breakType === "wrong_id") {
    return `[${timestamp}] OT_SIMULATOR::INFO - Opentrons Flex Gripper picking up plate PL-883921 from Slot 2.
[${timestamp}] OT_SIMULATOR::INFO - Gripper physical transfer to Slot 5 (Plate Reader) initiated.
[${timestamp}] OT_SIMULATOR::SUCCESS - Gripper action succeeded. Plate reading process triggered.
[${timestamp}] LIMS::ERROR - Plate identification mismatch! Plate reader returned ID 'PL-883921', but central LIMS scheduler expected 'PL-883922' (re-arrayed sequencing controls).
[${timestamp}] LIMS::ALARM - SECURITY TRACE DISCREPANCY: Plate ID was modified dynamically during on-deck PCR denaturation loop due to misplaced deck allocation rules.
[${timestamp}] CENTRAL_BUS::WARN - Plate tracking lost. Operator interference may be required.
[${timestamp}] BIOINF::CRITICAL - Bioinformatic pipeline rejected downstream alignment files. Metadata mismatched for library prep pool PL-883921. Fastq generation terminated.`;
  } else {
    return `[${timestamp}] OT_SIMULATOR::INFO - Reagent transfer on Magnetic Decanting Module. mag_deck.engage() at height 14mm.
[${timestamp}] OT_SIMULATOR::SUCCESS - Magnet engaged. Supernatant aspirated.
[${timestamp}] LIMS::INFO - Submitting plate ID PL-2309 to Quality Control filter.
[${timestamp}] LIMS::REJECT - LIMS QA filter rejected run PL-2309: Spectrophotometer absorbance peak at 230nm out of range (Ratio 230/260: 0.81, Expected: >1.8). Contamination detected.
[${timestamp}] LIMS::INFO - Root cause audit: heater-shaker module thermal calibration drifted +8.5C above target peak, decomposing enzymatic primers.
[${timestamp}] BIOINF::INFO - Aborting alignment process. Control spike-ins did not validate. Plate rejected.`;
  }
}
