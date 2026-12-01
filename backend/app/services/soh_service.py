"""Service layer for Battery State of Health (SoH) and Degradation Analysis.

Follows project conventions:
- Current > 0: Battery Discharging
- Current < 0: Battery Charging / Regenerative Braking
- Capacity Retention (%) = (Estimated Present Capacity / Rated Capacity) * 100
- Internal Resistance R = |ΔV / ΔI|
"""

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.telemetry import TelemetryRecord
from backend.app.models.vehicle_profile import VehicleProfile
from backend.app.models.soh import BatterySoHRecord
from backend.app.schemas.soh import (
    BatterySoHResponse,
    InternalResistanceEvent,
    CapacityCycleEstimate,
    DegradationTrendPoint,
)
from ml.validation import prepare_telemetry_dataframe, DataQualityReport


class SoHService:
    """Computes Coulomb counting throughput, capacity retention, internal resistance, and RUL."""

    # Configurable Engineering Thresholds
    MIN_CURRENT_STEP_A: float = 5.0        # Minimum |ΔI| to consider a transition for resistance calculation
    MAX_STEP_DURATION_S: float = 3.0       # Max time window between two samples for load transition
    MAX_REASONABLE_RESISTANCE_MOHM: float = 2000.0  # Cap on pack resistance (2000 mΩ = 2 Ω)
    MIN_REASONABLE_RESISTANCE_MOHM: float = 1.0     # Floor for pack resistance (1 mΩ)
    
    # Minimum ΔSOC coverage required to extrapolate full pack capacity from a cycle
    MIN_CYCLE_DELTA_SOC: float = 15.0       # At least 15% SOC swing to project capacity
    HIGH_CONFIDENCE_DELTA_SOC: float = 50.0 # 50%+ SOC swing gives high confidence

    # Classification boundaries
    EXCELLENT_THRESHOLD_PCT: float = 90.0
    GOOD_THRESHOLD_PCT: float = 80.0
    DEGRADED_THRESHOLD_PCT: float = 70.0

    @classmethod
    def calculate_coulomb_throughput(
        cls,
        df: pd.DataFrame,
        max_gap_seconds: float = 120.0,
    ) -> Tuple[float, float, int]:
        """
        Integrates current over time into Ampere-hours (Ah).
        Returns: (charge_throughput_ah, discharge_throughput_ah, valid_intervals)
        
        Sign convention:
        - Current > 0: Discharge
        - Current < 0: Charge
        """
        if len(df) < 2:
            return 0.0, 0.0, 0

        # Ensure timestamps are datetime
        ts = pd.to_datetime(df["timestamp"]).astype("int64") // 10**9  # seconds epoch
        currents = df["current"].values

        charge_ah = 0.0
        discharge_ah = 0.0
        valid_intervals = 0

        for i in range(1, len(df)):
            dt = ts.iloc[i] - ts.iloc[i - 1]
            if dt <= 0 or dt > max_gap_seconds:
                continue

            c_prev = currents[i - 1]
            c_curr = currents[i]

            # Trapezoidal integration of current over dt
            # If both have the same sign:
            if (c_prev >= 0 and c_curr >= 0) or (c_prev <= 0 and c_curr <= 0):
                avg_i = (c_prev + c_curr) / 2.0
                dt_hours = dt / 3600.0
                ah = abs(avg_i) * dt_hours
                if avg_i > 0:
                    discharge_ah += ah
                elif avg_i < 0:
                    charge_ah += ah
            else:
                # Sign crossing: partition into positive and negative segments
                delta_c = abs(c_curr - c_prev)
                if delta_c > 1e-6:
                    t_zero = abs(c_prev) / delta_c * dt
                    # Sub-interval 1 (c_prev to 0)
                    dt1_h = t_zero / 3600.0
                    ah1 = (abs(c_prev) / 2.0) * dt1_h
                    if c_prev > 0:
                        discharge_ah += ah1
                    else:
                        charge_ah += ah1

                    # Sub-interval 2 (0 to c_curr)
                    dt2_h = (dt - t_zero) / 3600.0
                    ah2 = (abs(c_curr) / 2.0) * dt2_h
                    if c_curr > 0:
                        discharge_ah += ah2
                    else:
                        charge_ah += ah2
                else:
                    avg_i = (c_prev + c_curr) / 2.0
                    dt_hours = dt / 3600.0
                    ah = abs(avg_i) * dt_hours
                    if avg_i > 0:
                        discharge_ah += ah
                    else:
                        charge_ah += ah

            valid_intervals += 1

        return round(charge_ah, 4), round(discharge_ah, 4), valid_intervals

    @classmethod
    def estimate_internal_resistance(
        cls,
        df: pd.DataFrame,
    ) -> Tuple[Optional[float], List[InternalResistanceEvent]]:
        """
        Calculates internal resistance from load transitions where |ΔI| >= MIN_CURRENT_STEP_A.
        R = |ΔV / ΔI|
        Excludes noisy or inverted transitions (e.g. voltage dropping when current decreases).
        """
        if len(df) < 2:
            return None, []

        ts = pd.to_datetime(df["timestamp"]).astype("int64") // 10**9
        voltages = df["voltage"].values
        currents = df["current"].values
        socs = df["soc"].values if "soc" in df.columns else [None] * len(df)
        temps = df["battery_temperature"].values if "battery_temperature" in df.columns else [None] * len(df)

        events: List[InternalResistanceEvent] = []

        for i in range(1, len(df)):
            dt = ts.iloc[i] - ts.iloc[i - 1]
            if dt <= 0 or dt > cls.MAX_STEP_DURATION_S:
                continue

            delta_i = currents[i] - currents[i - 1]
            delta_v = voltages[i] - voltages[i - 1]

            # We need a meaningful current step
            if abs(delta_i) < cls.MIN_CURRENT_STEP_A:
                continue

            # Physics check: Increased discharge current (delta_i > 0) MUST cause terminal voltage drop (delta_v < 0).
            # Increased charge current (delta_i < 0) MUST cause terminal voltage rise (delta_v > 0).
            # If delta_v and delta_i have the SAME sign, it is non-ohmic / sensor noise / external recovery.
            if delta_i * delta_v >= 0:
                continue

            # R in Ohms = |delta_v / delta_i|
            r_ohms = abs(delta_v) / abs(delta_i)
            r_mohm = r_ohms * 1000.0

            if cls.MIN_REASONABLE_RESISTANCE_MOHM <= r_mohm <= cls.MAX_REASONABLE_RESISTANCE_MOHM:
                events.append(
                    InternalResistanceEvent(
                        timestamp=str(df["timestamp"].iloc[i]),
                        delta_i_a=round(float(abs(delta_i)), 2),
                        delta_v_v=round(float(abs(delta_v)), 3),
                        resistance_mohm=round(float(r_mohm), 2),
                        soc_pct=float(socs[i]) if socs[i] is not None and not math.isnan(socs[i]) else None,
                        temp_c=float(temps[i]) if temps[i] is not None and not math.isnan(temps[i]) else None,
                    )
                )

        if not events:
            return None, []

        # Return median resistance to resist individual outliers
        res_values = [e.resistance_mohm for e in events]
        median_mohm = float(np.median(res_values))
        return round(median_mohm, 2), events[-10:]  # Return median and up to 10 recent events

    @classmethod
    def estimate_capacity_from_cycles(
        cls,
        df: pd.DataFrame,
    ) -> Tuple[Optional[float], List[CapacityCycleEstimate]]:
        """
        Scans for continuous charge or discharge cycles with monotonic SOC swing.
        Estimates full capacity = (Net Ah Throughput) / (|ΔSOC| / 100).
        Requires at least MIN_CYCLE_DELTA_SOC (e.g. 15%) swing to report.
        """
        if len(df) < 5 or "soc" not in df.columns:
            return None, []

        ts = pd.to_datetime(df["timestamp"]).astype("int64") // 10**9
        currents = df["current"].values
        socs = df["soc"].values

        cycle_estimates: List[CapacityCycleEstimate] = []

        # Look for continuous discharge sequences (SOC decreasing and current mostly > 0)
        # or continuous charge sequences (SOC increasing and current mostly < 0)
        seg_start_idx = 0
        in_cycle_type = None

        for i in range(1, len(df)):
            dt = ts.iloc[i] - ts.iloc[i - 1]
            if dt > 300.0:  # Key-off or big gap breaks a continuous cycle
                # Evaluate previous segment
                cls._evaluate_cycle_segment(df, seg_start_idx, i - 1, cycle_estimates)
                seg_start_idx = i

        # Evaluate final segment
        cls._evaluate_cycle_segment(df, seg_start_idx, len(df) - 1, cycle_estimates)

        if not cycle_estimates:
            return None, []

        # Weight estimates by confidence / delta_soc
        total_weight = sum(c.confidence for c in cycle_estimates)
        if total_weight <= 0:
            return None, cycle_estimates

        weighted_capacity = sum(c.estimated_full_capacity_ah * c.confidence for c in cycle_estimates) / total_weight
        return round(float(weighted_capacity), 2), cycle_estimates

    @classmethod
    def _evaluate_cycle_segment(
        cls,
        df: pd.DataFrame,
        start_idx: int,
        end_idx: int,
        out_list: List[CapacityCycleEstimate],
    ):
        """Helper to evaluate if a continuous window qualifies as a valid capacity cycle."""
        if end_idx - start_idx < 4:
            return

        sub_df = df.iloc[start_idx : end_idx + 1]
        start_soc = sub_df["soc"].iloc[0]
        end_soc = sub_df["soc"].iloc[-1]
        delta_soc = abs(end_soc - start_soc)

        if delta_soc < cls.MIN_CYCLE_DELTA_SOC:
            return

        charge_ah, discharge_ah, _ = cls.calculate_coulomb_throughput(sub_df)
        is_discharge = start_soc > end_soc

        used_throughput = discharge_ah if is_discharge else charge_ah
        if used_throughput < 0.5:
            return

        # Full pack capacity = Ah / (ΔSOC / 100)
        projected_full_ah = used_throughput / (delta_soc / 100.0)

        # Basic plausibility: Capacity must be between 5 Ah and 1000 Ah
        if 5.0 <= projected_full_ah <= 1000.0:
            confidence = min(1.0, delta_soc / cls.HIGH_CONFIDENCE_DELTA_SOC)
            out_list.append(
                CapacityCycleEstimate(
                    start_time=str(sub_df["timestamp"].iloc[0]),
                    end_time=str(sub_df["timestamp"].iloc[-1]),
                    cycle_type="discharge" if is_discharge else "charge",
                    delta_soc_pct=round(float(delta_soc), 1),
                    net_throughput_ah=round(float(used_throughput), 3),
                    estimated_full_capacity_ah=round(float(projected_full_ah), 2),
                    confidence=round(float(confidence), 2),
                )
            )

    @classmethod
    def classify_health(
        cls,
        soh_pct: Optional[float],
        data_quality: str,
    ) -> str:
        """Classify battery health into EXCELLENT, GOOD, DEGRADED, REPLACE, or UNAVAILABLE."""
        if soh_pct is None or data_quality != "VALIDATED":
            return "UNAVAILABLE"
        if soh_pct >= cls.EXCELLENT_THRESHOLD_PCT:
            return "EXCELLENT"
        if soh_pct >= cls.GOOD_THRESHOLD_PCT:
            return "GOOD"
        if soh_pct >= cls.DEGRADED_THRESHOLD_PCT:
            return "DEGRADED"
        return "REPLACE"

    @classmethod
    def estimate_rul(
        cls,
        history_points: List[DegradationTrendPoint],
        current_cycles: Optional[float],
        current_retention_pct: Optional[float],
        eol_threshold_pct: float = 80.0,
    ) -> Tuple[Optional[int], Optional[str]]:
        """
        Estimates remaining equivalent full cycles until EOL (default 80% capacity retention).
        Requires at least 3 distinct historical observations showing measurable cycle progression.
        """
        if (
            not current_retention_pct
            or current_cycles is None
            or len(history_points) < 3
        ):
            return None, "UNAVAILABLE"

        # Extract cycles and retention
        valid_points = [
            (p.equivalent_full_cycles, p.capacity_retention_pct)
            for p in history_points
            if p.equivalent_full_cycles is not None and p.capacity_retention_pct is not None
        ]

        if len(valid_points) < 3:
            return None, "UNAVAILABLE"

        cycles = np.array([p[0] for p in valid_points])
        retentions = np.array([p[1] for p in valid_points])

        # Check if cycle span is large enough to extrapolate without huge variance
        cycle_span = np.max(cycles) - np.min(cycles)
        if cycle_span < 10.0:  # Need at least 10 equivalent cycles of baseline data
            return None, "UNAVAILABLE"

        # Linear regression: retention = slope * cycle + intercept
        # Normal degradation has slope < 0 (% loss per cycle)
        slope, intercept = np.polyfit(cycles, retentions, 1)

        # If slope is positive or zero (no degradation observed yet), RUL cannot be reliably estimated
        if slope >= -1e-5:
            return None, "LOW"

        # Cycle at which retention reaches EOL: eol_threshold = slope * eol_cycle + intercept
        eol_cycle = (eol_threshold_pct - intercept) / slope
        remaining_cycles = eol_cycle - current_cycles

        if remaining_cycles <= 0:
            return 0, "HIGH"

        return int(round(remaining_cycles)), "MODERATE"

    @classmethod
    def analyze_vehicle_soh(
        cls,
        db: Session,
        vehicle_id: str,
        persist_observation: bool = True,
    ) -> BatterySoHResponse:
        """
        Main execution workflow: analyzes recent telemetry, retrieves profile,
        computes Coulomb counting, internal resistance, capacity retention, and updates SoH records.
        """
        clean_vid = vehicle_id.strip()

        # 1. Fetch Vehicle Profile
        profile_stmt = select(VehicleProfile).filter(VehicleProfile.vehicle_id == clean_vid)
        profile: Optional[VehicleProfile] = db.execute(profile_stmt).scalar_one_or_none()

        rated_capacity_ah: Optional[float] = None
        if profile and profile.battery_capacity_kwh and profile.nominal_voltage_v:
            # Rated Ah = (kWh * 1000) / Nominal Volts
            rated_capacity_ah = round((profile.battery_capacity_kwh * 1000.0) / profile.nominal_voltage_v, 2)

        # 2. Query recent telemetry (up to 3000 points chronologically)
        telem_stmt = (
            select(TelemetryRecord)
            .filter(TelemetryRecord.vehicle_id == clean_vid)
            .order_by(TelemetryRecord.timestamp.asc())
            .limit(3000)
        )
        records = list(db.execute(telem_stmt).scalars().all())

        now_utc_str = datetime.now(timezone.utc).isoformat()

        if not records:
            return BatterySoHResponse(
                vehicle_id=clean_vid,
                timestamp=now_utc_str,
                soh_percentage=None,
                capacity_retention_pct=None,
                estimated_capacity_ah=None,
                rated_capacity_ah=rated_capacity_ah,
                charge_throughput_ah=0.0,
                discharge_throughput_ah=0.0,
                equivalent_full_cycles=None,
                estimated_internal_resistance_mohm=None,
                resistance_transitions_analyzed=0,
                health_classification="UNAVAILABLE",
                estimated_rul_cycles=None,
                rul_confidence="UNAVAILABLE",
                data_quality_status="INSUFFICIENT_DATA",
                explanation=f"No telemetry records found for vehicle '{clean_vid}'. Ingest drive-cycle data or connect live stream.",
                recent_resistance_events=[],
                degradation_history=[],
            )

        # Convert to DataFrame
        df_records = [
            {
                "timestamp": r.timestamp,
                "voltage": r.voltage,
                "current": r.current,
                "soc": r.soc,
                "battery_temperature": r.battery_temperature,
            }
            for r in records
        ]
        df = pd.DataFrame(df_records)

        # 3. Calculate Coulomb counting throughput
        charge_ah, discharge_ah, _ = cls.calculate_coulomb_throughput(df)

        # Calculate equivalent full cycles if rated capacity is known
        eq_cycles: Optional[float] = None
        if rated_capacity_ah and rated_capacity_ah > 0:
            eq_cycles = round(discharge_ah / rated_capacity_ah, 2)

        # 4. Calculate Internal Resistance from load transitions
        internal_r_mohm, r_events = cls.estimate_internal_resistance(df)

        # 5. Estimate Capacity from validated charge/discharge cycles
        est_capacity_ah, cycle_estimates = cls.estimate_capacity_from_cycles(df)

        # Calculate Capacity Retention and SoH
        capacity_retention_pct: Optional[float] = None
        soh_percentage: Optional[float] = None
        data_quality = "INSUFFICIENT_DATA"
        explanation_parts = []

        if not rated_capacity_ah:
            data_quality = "NO_REFERENCE_CAPACITY"
            explanation_parts.append(
                "Profile does not have verified battery capacity (kWh) and nominal voltage. "
                "Capacity retention and percentage SoH cannot be determined without a rated baseline."
            )
        elif est_capacity_ah is not None:
            capacity_retention_pct = round((est_capacity_ah / rated_capacity_ah) * 100.0, 1)
            soh_percentage = capacity_retention_pct
            data_quality = "VALIDATED"
            explanation_parts.append(
                f"SoH validated via continuous cycle analysis: estimated {est_capacity_ah} Ah "
                f"against rated {rated_capacity_ah} Ah."
            )
        else:
            explanation_parts.append(
                f"No full continuous charge/discharge cycle with >={cls.MIN_CYCLE_DELTA_SOC}% SOC swing "
                "was observed in current window. Displaying Coulomb throughput and resistance."
            )

        if internal_r_mohm is not None:
            explanation_parts.append(
                f"Estimated pack-level internal resistance: {internal_r_mohm} mΩ "
                f"(derived from {len(r_events)} valid load transitions)."
            )

        # 6. Query historical SoH records for degradation trend & RUL
        hist_stmt = (
            select(BatterySoHRecord)
            .filter(BatterySoHRecord.vehicle_id == clean_vid)
            .order_by(BatterySoHRecord.timestamp.asc())
            .limit(100)
        )
        hist_records = list(db.execute(hist_stmt).scalars().all())

        degradation_history = [
            DegradationTrendPoint(
                timestamp=hr.timestamp.isoformat(),
                equivalent_full_cycles=hr.equivalent_full_cycles,
                capacity_retention_pct=hr.capacity_retention_pct,
                internal_resistance_mohm=hr.internal_resistance_mohm,
                soh_pct=hr.soh_percentage,
            )
            for hr in hist_records
        ]

        # 7. Remaining Useful Life (RUL) estimation
        rul_cycles, rul_confidence = cls.estimate_rul(
            history_points=degradation_history,
            current_cycles=eq_cycles,
            current_retention_pct=capacity_retention_pct,
        )

        health_class = cls.classify_health(soh_percentage, data_quality)

        # 8. Persist observation if requested and meaningful
        if persist_observation and (est_capacity_ah is not None or internal_r_mohm is not None):
            try:
                soh_rec = BatterySoHRecord(
                    vehicle_id=clean_vid,
                    timestamp=datetime.now(timezone.utc),
                    estimated_capacity_ah=est_capacity_ah,
                    rated_capacity_ah=rated_capacity_ah,
                    capacity_retention_pct=capacity_retention_pct,
                    soh_percentage=soh_percentage,
                    internal_resistance_mohm=internal_r_mohm,
                    charge_throughput_ah=charge_ah,
                    discharge_throughput_ah=discharge_ah,
                    equivalent_full_cycles=eq_cycles,
                    health_classification=health_class,
                    estimated_rul_cycles=rul_cycles,
                    data_quality_status=data_quality,
                    estimation_method="coulomb_counting_load_step",
                )
                db.add(soh_rec)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.warning(f"Could not persist SoH observation for {clean_vid}: {exc}")

        return BatterySoHResponse(
            vehicle_id=clean_vid,
            timestamp=now_utc_str,
            soh_percentage=soh_percentage,
            capacity_retention_pct=capacity_retention_pct,
            estimated_capacity_ah=est_capacity_ah,
            rated_capacity_ah=rated_capacity_ah,
            charge_throughput_ah=charge_ah,
            discharge_throughput_ah=discharge_ah,
            equivalent_full_cycles=eq_cycles,
            estimated_internal_resistance_mohm=internal_r_mohm,
            resistance_transitions_analyzed=len(r_events),
            health_classification=health_class,
            estimated_rul_cycles=rul_cycles,
            rul_confidence=rul_confidence,
            data_quality_status=data_quality,
            explanation=" ".join(explanation_parts),
            recent_resistance_events=r_events,
            degradation_history=degradation_history,
        )
