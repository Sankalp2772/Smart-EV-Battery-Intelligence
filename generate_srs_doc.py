import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'''
        <w:tcMar {nsdecls("w")}>
            <w:top w:w="{top}" w:type="dxa"/>
            <w:bottom w:w="{bottom}" w:type="dxa"/>
            <w:left w:w="{left}" w:type="dxa"/>
            <w:right w:w="{right}" w:type="dxa"/>
        </w:tcMar>
    ''')
    tcPr.append(tcMar)

def create_srs_document(filename="Smart_EV_Battery_Intelligence_SRS.docx"):
    doc = Document()

    # Set Margins to 1 inch
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    # Base Color Palette: Clean Tech Slate & Petrol Cyan
    NAVY_HEX = "0F2942"      # #0F2942 Deep Navy
    CYAN_HEX = "0284C7"      # #0284C7 Tech Blue/Cyan
    CHARCOAL_HEX = "1E293B"  # #1E293B Dark Body Text
    LIGHT_BG = "F1F5F9"      # #F1F5F9 Table Header / Callout Fill

    COLOR_NAVY = RGBColor(15, 41, 66)
    COLOR_CYAN = RGBColor(2, 132, 199)
    COLOR_CHARCOAL = RGBColor(30, 41, 59)
    COLOR_MUTED = RGBColor(100, 116, 139)

    # Style Helpers
    def add_title(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(36)
        p.paragraph_format.space_after = Pt(8)
        run = p.add_run(text)
        run.font.name = "Arial"
        run.font.size = Pt(24)
        run.font.bold = True
        run.font.color.rgb = COLOR_NAVY
        return p

    def add_subtitle(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(24)
        run = p.add_run(text)
        run.font.name = "Arial"
        run.font.size = Pt(13)
        run.font.color.rgb = COLOR_CYAN
        run.font.italic = True
        return p

    def add_heading1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(18)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Arial"
        run.font.size = Pt(16)
        run.font.bold = True
        run.font.color.rgb = COLOR_NAVY
        return p

    def add_heading2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Arial"
        run.font.size = Pt(13)
        run.font.bold = True
        run.font.color.rgb = COLOR_CYAN
        return p

    def add_heading3(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.font.name = "Arial"
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = COLOR_CHARCOAL
        return p

    def add_body(text, bold_prefix=None, space_after=6):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.15
        if bold_prefix:
            r_bold = p.add_run(bold_prefix)
            r_bold.font.name = "Calibri"
            r_bold.font.size = Pt(11)
            r_bold.font.bold = True
            r_bold.font.color.rgb = COLOR_CHARCOAL
        r = p.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(11)
        r.font.color.rgb = COLOR_CHARCOAL
        return p

    def add_bullet(text, bold_prefix=None):
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        if bold_prefix:
            r_bold = p.add_run(bold_prefix)
            r_bold.font.name = "Calibri"
            r_bold.font.size = Pt(10.5)
            r_bold.font.bold = True
            r_bold.font.color.rgb = COLOR_CHARCOAL
        r = p.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(10.5)
        r.font.color.rgb = COLOR_CHARCOAL
        return p

    def add_callout(text, prefix="NOTE: "):
        table = doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = table.cell(0, 0)
        set_cell_background(cell, "E0F2FE") # Soft sky blue
        set_cell_margins(cell, top=140, bottom=140, left=200, right=200)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r_pre = p.add_run(prefix)
        r_pre.font.name = "Arial"
        r_pre.font.bold = True
        r_pre.font.size = Pt(10)
        r_pre.font.color.rgb = COLOR_NAVY
        r_txt = p.add_run(text)
        r_txt.font.name = "Calibri"
        r_txt.font.size = Pt(10)
        r_txt.font.color.rgb = COLOR_CHARCOAL
        doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # -------------------------------------------------------------
    # COVER PAGE / HEADER
    # -------------------------------------------------------------
    add_title("Software Requirements Specification (SRS)")
    add_subtitle("Smart EV Battery Intelligence: An IoT-Enabled Platform for Battery Condition Monitoring, Temperature Forecasting, Energy Consumption Analysis, Range Estimation and Anomaly Detection Using Machine Learning")

    # Metadata Block Table
    meta_table = doc.add_table(rows=5, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_data = [
        ("Document Identifier", "SRS-SMART-EV-2026-V1.0"),
        ("Project Status", "Fully Functional Implementation (FastAPI, React, SQLite/PostgreSQL, ESP32, MQTT)"),
        ("Target Platform", "Web Dashboard, IoT Microcontroller (ESP32), Python Backend API"),
        ("Document Standard", "ISO/IEC/IEEE 29148 / IEEE 830-1998 Standard Compliance"),
        ("Date of Publication", "November 2026")
    ]
    for i, (k, v) in enumerate(meta_data):
        c0, c1 = meta_table.cell(i, 0), meta_table.cell(i, 1)
        c0.width = Inches(2.2)
        c1.width = Inches(4.3)
        set_cell_background(c0, "F8FAFC")
        set_cell_background(c1, "FFFFFF")
        set_cell_margins(c0, 60, 60, 100, 100)
        set_cell_margins(c1, 60, 60, 100, 100)
        
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(k)
        r0.font.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = COLOR_NAVY

        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(v)
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = COLOR_CHARCOAL

    doc.add_page_break()

    # -------------------------------------------------------------
    # TABLE OF CONTENTS SUMMARY
    # -------------------------------------------------------------
    add_heading1("Table of Contents & Structure Guide")
    toc_items = [
        "1. Introduction (Purpose, Scope, Audience, Definitions)",
        "2. Overall Description (Perspective, Functions, Users, Operating Environment, Constraints, Assumptions)",
        "3. External Interface Requirements (UI, Hardware, Software, Communications)",
        "4. System Features & Functional Requirements (Ingestion, Profiles, Monitoring, ML, Energy, Range, Anomalies, Use Cases)",
        "5. Non-Functional Requirements (NFRs - Performance, Safety, Security, Software Quality, Business/Compliance)",
        "6. Appendix (Glossary, Architecture Analysis Models, Requirements Traceability Matrix)"
    ]
    for item in toc_items:
        add_bullet(item)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # -------------------------------------------------------------
    # 1. INTRODUCTION
    # -------------------------------------------------------------
    add_heading1("1. Introduction")
    
    add_heading2("1.1 Purpose")
    add_body(
        "This Software Requirements Specification (SRS) establishes the formal functional and non-functional requirements "
        "for the Smart EV Battery Intelligence platform. The system is engineered to capture, persist, process, and analyze "
        "high-frequency electric vehicle (EV) battery and vehicle telemetry. The platform delivers real-time battery condition monitoring, "
        "time-series historical analytics, causal short-term battery temperature forecasting using Ridge Regression, dynamic energy consumption "
        "tracking (Wh/km), physics-informed remaining range estimation, and hybrid two-tier anomaly detection (deterministic safety thresholds "
        "coupled with unsupervised Isolation Forest models). This specification serves as the baseline contract for developers, software testers, "
        "academic evaluators, and system architects."
    )

    add_heading2("1.2 Document Conventions")
    add_body("The following conventions, styling tags, and abbreviations are strictly enforced throughout this document:")
    add_bullet("Functional Requirement identifier for testability and lifecycle traceability.", bold_prefix="[FR-xx]: ")
    add_bullet("Non-Functional Requirement identifier covering performance, safety, security, and quality attributes.", bold_prefix="[NFR-xx]: ")
    add_bullet("Use Case identifier detailing actor stimulus-response interaction flows.", bold_prefix="[UC-xx]: ")
    add_bullet("Mandatory RFC 2119 criteria. 'Shall' indicates an absolute requirement; 'Should' indicates recommended behavior; 'May' indicates optional customization.", bold_prefix="Requirement Modifiers: ")
    add_bullet("Standardized technical abbreviations: SOC (State of Charge), SOH (State of Health), BMS (Battery Management System), OCV (Open Circuit Voltage), ADC (Analog-to-Digital Converter), MQTT (Message Queuing Telemetry Transport), REST (Representational State Transfer).", bold_prefix="Domain Acronyms: ")

    add_heading2("1.3 Intended Audience and Reading Suggestions")
    add_body("This document addresses five distinct stakeholders:")
    add_bullet("Inspect Sections 3, 4, and 5 for architectural patterns, REST API contracts, database dual-failover mechanisms, and Pydantic validation schemas.", bold_prefix="Software Developers & System Architects: ")
    add_bullet("Review Sections 3.2, 3.4, and 4.1 for PlatformIO firmware configuration, ADC 12-bit calibration, 1-Wire DS18B20 integration, and Mosquitto MQTT QoS levels.", bold_prefix="Embedded & Hardware Engineers: ")
    add_bullet("Focus on Section 5 (NFRs) and Section 4.9 (Use Cases) to build automated regression suites and edge-case test benches.", bold_prefix="Quality Assurance & Verification Teams: ")
    add_bullet("Review Sections 1.4, 2.1, 4.4, 4.7, and 5.5 to assess algorithmic validity, engineering honesty, and compliance with battery safety constraints.", bold_prefix="Academic Evaluators & Project Reviewers: ")
    add_bullet("Review Section 4.3 and Section 5.5 for usability guidelines, alert severities, and battery health reporting.", bold_prefix="Fleet Managers & EV Technicians: ")

    add_heading2("1.4 Product Scope")
    add_body(
        "Smart EV Battery Intelligence is a unified full-stack IoT and predictive analytics platform engineered for 48V to 60V light electric vehicles, "
        "electric two-wheelers, three-wheelers, and modular commercial battery packs. The software architecture bridges edge microcontrollers "
        "with an enterprise-grade cloud/local analytics server. It accepts telemetry through three distinct, production-validated ingestion channels: "
        "(1) a browser-based physics-informed telemetry simulator; (2) user-uploaded CSV drive-cycle datasets with automatic schema mapping; and "
        "(3) live streaming from physical ESP32 edge hardware over MQTT."
    )
    add_callout(
        "System Boundary Disclaimer: Smart EV Battery Intelligence operates as an analytical and diagnostic supervisor. "
        "It DOES NOT replace hardware-level BMS contactors, thermal fuses, or emergency high-voltage disconnects. All control outputs are advisory.",
        prefix="CRITICAL SAFETY BOUNDARY: "
    )

    add_heading2("1.5 Definitions, Acronyms, and Abbreviations")
    # Table of Acronyms
    gloss_table = doc.add_table(rows=9, cols=2)
    gloss_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    gloss_data = [
        ("Term / Acronym", "Precise Technical Definition"),
        ("SOC (State of Charge)", "The remaining battery capacity expressed as a percentage (0% to 100%) of its total usable capacity."),
        ("SOH (State of Health)", "The condition of a battery compared to its ideal conditions, reflecting capacity fade and internal resistance increase."),
        ("BMS (Battery Management System)", "Electronic system managing rechargeable battery cells, monitoring voltages, currents, and pack temperatures."),
        ("MQTT", "Message Queuing Telemetry Transport; a lightweight publish-subscribe network protocol ideal for constrained IoT devices."),
        ("Ridge Regression (L2)", "Regularized linear regression that minimizes mean squared error while penalizing squared coefficient magnitudes to resolve multicollinearity."),
        ("Isolation Forest", "An unsupervised ensemble anomaly detection algorithm that isolates outliers by randomly partitioning feature values into shallow trees."),
        ("C-Rate", "Measure of the rate at which a battery is discharged relative to its maximum capacity. 1C = full discharge in 1 hour."),
        ("Coulomb Counting", "Technique for calculating remaining charge by integrating measured current over time (I * dt).")
    ]
    for i, (k, v) in enumerate(gloss_data):
        c0, c1 = gloss_table.cell(i, 0), gloss_table.cell(i, 1)
        c0.width = Inches(2.2)
        c1.width = Inches(4.3)
        if i == 0:
            set_cell_background(c0, NAVY_HEX)
            set_cell_background(c1, NAVY_HEX)
            r0 = c0.paragraphs[0].add_run(k)
            r0.font.bold = True
            r0.font.color.rgb = RGBColor(255, 255, 255)
            r1 = c1.paragraphs[0].add_run(v)
            r1.font.bold = True
            r1.font.color.rgb = RGBColor(255, 255, 255)
        else:
            set_cell_background(c0, "F8FAFC" if i % 2 == 1 else "FFFFFF")
            set_cell_background(c1, "F8FAFC" if i % 2 == 1 else "FFFFFF")
            r0 = c0.paragraphs[0].add_run(k)
            r0.font.bold = True
            r0.font.size = Pt(9.5)
            r0.font.color.rgb = COLOR_NAVY
            r1 = c1.paragraphs[0].add_run(v)
            r1.font.size = Pt(9.5)
            r1.font.color.rgb = COLOR_CHARCOAL
        set_cell_margins(c0, 60, 60, 100, 100)
        set_cell_margins(c1, 60, 60, 100, 100)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # -------------------------------------------------------------
    # 2. OVERALL DESCRIPTION
    # -------------------------------------------------------------
    add_heading1("2. Overall Description")

    add_heading2("2.1 Product Perspective")
    add_body(
        "Smart EV Battery Intelligence operates as a modular, three-tier cyber-physical architecture: "
        "(1) Physical Hardware & Edge Acquisition (ESP32 node, voltage dividers, Hall-effect current transducers, DS18B20 digital thermal sensors); "
        "(2) Core Application Server (FastAPI REST backend, Pydantic validation engine, Paho MQTT broker subscriber, Scikit-learn predictive ML engines, "
        "and resilient PostgreSQL/SQLite dual-storage engines); and (3) Monitoring & Diagnostics Presentation Layer (React 18, TypeScript, Tailwind CSS, Vite)."
    )
    add_body(
        "The system pipeline ensures that regardless of whether telemetry originates from hardware, CSV files, or simulator bursts, "
        "all measurements converge on a single, unified Pydantic validation and persistence pipeline."
    )

    add_heading2("2.2 Product Functions")
    add_body("The primary functional capabilities delivered by the platform are:")
    add_bullet("Validates incoming voltage, current, temperature, speed, and SOC measurements against physical laws and strict schema rules.", bold_prefix="1. High-Frequency Ingestion: ")
    add_bullet("Stores time-stamped telemetry with microsecond precision and source provenance tagging in PostgreSQL or local SQLite.", bold_prefix="2. Resilient Telemetry Persistence: ")
    add_bullet("Maintains vehicle profiles (e.g. EV-FIELD-001, EV-MOPED-48V) storing chemistry-specific voltage floors, ceilings, and capacities.", bold_prefix="3. Profile-Aware Configuration: ")
    add_bullet("Calculates instantaneous electrical power (kW) and integrates energy consumption (kWh) over valid time deltas.", bold_prefix="4. Dynamic Power & Energy Accounting: ")
    add_bullet("Estimates usable driving distance (km) based on rolling specific consumption (Wh/km) and current battery SOC.", bold_prefix="5. Real-Time Range Estimation: ")
    add_bullet("Executes Ridge Regression ($L_2$) to forecast pack temperature 5–15 minutes ahead, preventing thermal runaway.", bold_prefix="6. Predictive Thermal Guard: ")
    add_bullet("Employs deterministic threshold rules combined with unsupervised Isolation Forest to flag multi-variable anomalies.", bold_prefix="7. Hybrid Anomaly Detection: ")
    add_bullet("Surfaces interactive charts, telemetry tables, CSV ingestion interfaces, and live status pills on an executive dashboard.", bold_prefix="8. Executive Web Dashboard: ")

    add_heading2("2.3 User Classes and Characteristics")
    add_bullet("Wants clear visual metrics: remaining range, battery SOC percentage, charging status, and active safety alerts. Requires simple, high-contrast, uncluttered dashboard views.", bold_prefix="EV Owner / Commuter (Non-Technical): ")
    add_bullet("Monitors multi-vehicle battery health, tracks aggregate energy consumption (kWh/km), investigates thermal warnings, and exports historical diagnostic logs.", bold_prefix="Fleet Operations Manager: ")
    add_bullet("Uploads field-test CSV logs, analyzes raw telemetry data frames, inspects Ridge regression forecasting residuals (MAE/RMSE), and configures custom battery chemistry profiles.", bold_prefix="Battery Engineer / Researcher: ")
    add_bullet("Deploys Mosquitto MQTT broker, manages database migrations, inspects background subscriber threads, and performs zero-voltage bench calibrations on ESP32 nodes.", bold_prefix="System Administrator / IoT Engineer: ")

    add_heading2("2.4 Operating Environment")
    add_bullet("Windows 10/11 or Ubuntu Linux 22.04 LTS (x86_64 or ARM64 architecture).", bold_prefix="Host Operating System: ")
    add_bullet("Python 3.12.x running within an isolated virtual environment (`.venv`).", bold_prefix="Backend Runtime: ")
    add_bullet("Dual-mode persistence engine. Production uses PostgreSQL 15 (Docker container on port 5432). Standalone/offline development uses embedded SQLite (`smart_ev_battery.db`).", bold_prefix="Database Engine: ")
    add_bullet("Eclipse Mosquitto v2.0+ listening on TCP port 1883 with topic ACL enforcement.", bold_prefix="MQTT Broker: ")
    add_bullet("Node.js v20.x, React 18, TypeScript 5.x, Vite 6.x bundler.", bold_prefix="Frontend Runtime: ")
    add_bullet("Google Chrome v120+, Microsoft Edge v120+, Mozilla Firefox v120+, or Apple Safari v17+.", bold_prefix="Client Web Browser: ")
    add_bullet("ESP32-WROOM-32 (240 MHz dual-core, 520 KB SRAM), PlatformIO Core 6.x, Arduino framework.", bold_prefix="Edge Microcontroller: ")

    add_heading2("2.5 Design and Implementation Constraints")
    add_bullet("The system must strictly forbid fabricating missing battery parameters (e.g. fabricated capacity). Unavailable metrics must be reported honestly as `null` with clear UI warnings.", bold_prefix="Constraint 1 (Data Honesty): ")
    add_bullet("The software acts as a supervisory monitor. It must never attempt to override physical BMS circuit-breaker trips.", bold_prefix="Constraint 2 (Safety Isolation): ")
    add_bullet("All sensor measurements must adhere to verified physical bounds (e.g. 0V <= V <= 100V, -40C <= T <= 125C). Out-of-bounds telemetry must be rejected.", bold_prefix="Constraint 3 (Physical Validity): ")
    add_bullet("To support students and developers without Docker, the backend must operate seamlessly on SQLite without configuration changes.", bold_prefix="Constraint 4 (Zero-Config Portability): ")

    add_heading2("2.6 User Documentation")
    add_body("The project repository provides comprehensive engineering manuals:")
    add_bullet("`README.md`: System quick-start guide, environment setup, and test suite execution.", bold_prefix="• ")
    add_bullet("`docs/MQTT_TELEMETRY_GUIDE.md`: Step-by-step Mosquitto broker setup, topic schema, and Paho MQTT client guide.", bold_prefix="• ")
    add_bullet("`hardware/esp32/README.md`: PlatformIO build, flashing instructions, and GPIO pinout mappings.", bold_prefix="• ")
    add_bullet("`hardware/esp32/docs/PHYSICAL_BENCH_TEST_PLAN.md`: Safe low-voltage calibration procedures with current-limited power supplies.", bold_prefix="• ")
    add_bullet("Interactive Swagger/OpenAPI documentation auto-generated at `http://localhost:8000/docs`.", bold_prefix="• ")

    add_heading2("2.7 Assumptions and Dependencies")
    add_bullet("Edge hardware clocks are synchronized via NTP over Wi-Fi, or timestamps are assigned upon arrival at the ingestion gateway.", bold_prefix="Assumption 1 (Timestamp Integrity): ")
    add_bullet("The host machine has Python 3.12, Node.js 20, and PlatformIO installed.", bold_prefix="Assumption 2 (Runtime Availability): ")
    add_bullet("In production, network port 8000 (FastAPI), 5173 (Vite), 5432 (PostgreSQL), and 1883 (MQTT) are available and unblocked by local firewalls.", bold_prefix="Assumption 3 (Network Topology): ")

    # -------------------------------------------------------------
    # 3. EXTERNAL INTERFACE REQUIREMENTS
    # -------------------------------------------------------------
    add_heading1("3. External Interface Requirements")

    add_heading2("3.1 User Interfaces (UI)")
    add_body(
        "The user interface is a responsive, single-page application engineered in React 18 and styled with Tailwind CSS. "
        "It features an executive high-clarity light theme with soft slate backgrounds (`#F8FAFC`), deep navy headers (`#0F2942`), "
        "and vibrant petrol-cyan accents (`#0284C7`)."
    )
    add_bullet("Displays system status pills: API liveness (`healthy`/`degraded`), Database mode (`PostgreSQL`/`SQLite`), MQTT connection state, and active Vehicle Profile dropdown.", bold_prefix="Header Bar: ")
    add_bullet("Four visual KPI cards displaying instantaneous Voltage (V), Current (A), Power (kW), and State of Charge (SOC %) with dynamic color-coded charging badges.", bold_prefix="Telemetry KPI Cards: ")
    add_bullet("Dual-line chart rendering measured pack temperature against Ridge Regression 15-minute forecasts, with a red dashed line indicating the maximum thermal safety threshold.", bold_prefix="Predictive Thermal Guard Card: ")
    add_bullet("Visual gauge rendering calculated usable range (km), real-time energy consumption rate (Wh/km), and cumulative energy expended (kWh).", bold_prefix="Energy & Range Analytics Card: ")
    add_bullet("Chronological alert feed categorizing warnings (`NORMAL`, `WARNING`, `CRITICAL`) with detailed explanations of engineering threshold violations.", bold_prefix="Anomaly Alerts Card: ")
    add_bullet("Allows one-click burst generation (10 to 300 records) simulating City Commute, Highway Cruising, Aggressive Sport, or Fast Charging scenarios.", bold_prefix="Live Simulator Control: ")
    add_bullet("Drag-and-drop CSV file ingestion zone with automatic column mapping, target vehicle assignment, and ingestion summary reporting.", bold_prefix="CSV Ingestion Card: ")
    add_bullet("Searchable, paginated data grid displaying individual telemetry frames with source provenance tags (`physical_hardware`, `bench_test`, `csv_ingest`, `simulator`).", bold_prefix="Historical Telemetry Table: ")

    add_heading2("3.2 Hardware Interfaces")
    add_body("The system interfaces directly with the following physical edge devices:")
    add_bullet("Espressif ESP32-WROOM-32 32-bit microcontroller operating at 240 MHz dual-core with 4 MB SPI Flash.", bold_prefix="Microcontroller: ")
    add_bullet("Precision metal-film voltage divider ($R_1 = 100\\,\\text{k}\\Omega, R_2 = 5.1\\,\\text{k}\\Omega$) stepping down pack voltages up to 68V to the safe 0–3.3V range of ESP32 ADC1 (GPIO34).", bold_prefix="Voltage Sensing: ")
    add_bullet("Hall-effect linear current sensor (ACS712-30A or WCS1800) interfacing with ESP32 GPIO35, measuring bidirectional charge/discharge currents.", bold_prefix="Current Sensing: ")
    add_bullet("Dallas DS18B20 digital thermometer communicating over a single-wire bus on GPIO4 with a $4.7\\,\\text{k}\\Omega$ pull-up resistor to 3.3V, providing $\\pm 0.5^\\circ\\text{C}$ accuracy.", bold_prefix="Temperature Sensing: ")
    add_bullet("Dedicated non-volatile firmware build flag (`BENCH_TEST=1`) allowing testing with bench power supplies without connecting high-voltage traction packs.", bold_prefix="Bench Test Interface: ")

    add_heading2("3.3 Software Interfaces")
    add_bullet("FastAPI v0.115+ framework providing ASGI web endpoints, OpenAPI documentation, and dependency injection.", bold_prefix="FastAPI: ")
    add_bullet("SQLAlchemy v2.0+ ORM with connection pooling, statement caching, and dialect abstraction for PostgreSQL and SQLite.", bold_prefix="SQLAlchemy: ")
    add_bullet("Pydantic v2.10+ providing strict type validation, field boundary clamping, and JSON serialization.", bold_prefix="Pydantic: ")
    add_bullet("Scikit-learn v1.6+ providing `Ridge` regularized regression and `IsolationForest` ensemble models.", bold_prefix="Scikit-learn: ")
    add_bullet("Paho MQTT v2.1+ Python client managing asynchronous broker subscriptions and background message queues.", bold_prefix="Paho MQTT: ")
    add_bullet("ArduinoJson v6.21+ providing efficient, zero-allocation memory pools for JSON serialization on ESP32.", bold_prefix="ArduinoJson: ")

    add_heading2("3.4 Communications Interfaces")
    add_bullet("All frontend-backend communications use RESTful HTTP/1.1 (or HTTPS in production) with JSON payload structures.", bold_prefix="HTTP/REST: ")
    add_bullet("The ESP32 publishes telemetry packets over TCP port 1883 using MQTT v3.1.1 protocol with QoS 0/1 to topic `smart-ev-battery/<vehicle_id>/telemetry`.", bold_prefix="MQTT: ")
    add_bullet("The ESP32 queries pool.ntp.org over UDP port 123 during boot to establish synchronized UTC timestamps.", bold_prefix="NTP: ")

    # -------------------------------------------------------------
    # 4. SYSTEM FEATURES & FUNCTIONAL REQUIREMENTS
    # -------------------------------------------------------------
    add_heading1("4. System Features & Functional Requirements")

    add_heading2("4.1 Telemetry Ingestion and Validation")
    add_body("Description: Validates, normalizes, and stores battery telemetry arriving from MQTT, CSV, or simulation.", bold_prefix="Overview: ")
    add_bullet("The system SHALL accept time-stamped telemetry payloads containing vehicle_id, voltage, current, battery_temperature, speed, and soc.", bold_prefix="[FR-01]: ")
    add_bullet("The system SHALL enforce physical plausibility bounds: Voltage (0–120V), Current (-300A to +300A), Temperature (-40C to +125C), SOC (0% to 100%), Speed (0 to 250 km/h).", bold_prefix="[FR-02]: ")
    add_bullet("The system SHALL convert all incoming timestamps to standard ISO-8601 UTC representation.", bold_prefix="[FR-03]: ")
    add_bullet("In batch CSV ingestion, the system SHALL isolate invalid records and continue processing valid rows, returning an accurate summary count.", bold_prefix="[FR-04]: ")
    add_bullet("The system SHALL reject duplicate telemetry records sharing an identical (vehicle_id, timestamp) primary key.", bold_prefix="[FR-05]: ")

    add_heading2("4.2 Vehicle and Battery Profile Management")
    add_body("Description: Manages pack chemistry parameters, voltage limits, and rated capacities.", bold_prefix="Overview: ")
    add_bullet("The system SHALL support creating, retrieving, and updating vehicle profiles with unique vehicle_id identifiers.", bold_prefix="[FR-06]: ")
    add_bullet("A profile SHALL store battery_capacity_kwh, nominal_voltage, min_voltage_cutoff, max_voltage_cutoff, max_temp_limit, and max_current_continuous.", bold_prefix="[FR-07]: ")
    add_bullet("The system SHALL validate profile relationships, ensuring min_voltage_cutoff < nominal_voltage < max_voltage_cutoff.", bold_prefix="[FR-08]: ")
    add_bullet("The system SHALL never fabricate missing battery specifications; missing fields must remain null and disable dependent calculations honestly.", bold_prefix="[FR-09]: ")
    add_bullet("Analytics modules SHALL dynamically load and apply active vehicle profile limits during calculation.", bold_prefix="[FR-10]: ")

    add_heading2("4.3 Battery Monitoring Dashboard")
    add_bullet("The dashboard SHALL display live KPI values for Voltage, Current, Power (kW), and State of Charge (%).", bold_prefix="[FR-11]: ")
    add_bullet("The system SHALL render chronological line charts of voltage, current, and temperature trends with zoom/pan capabilities.", bold_prefix="[FR-12]: ")
    add_bullet("Each telemetry record SHALL clearly display its source provenance: 'physical_hardware', 'bench_test', 'csv_ingest', or 'simulator'.", bold_prefix="[FR-13]: ")
    add_bullet("The system SHALL render clear, user-friendly empty state cards when no telemetry exists for a selected vehicle.", bold_prefix="[FR-14]: ")

    add_heading2("4.4 Temperature Forecasting (Ridge Regression)")
    add_bullet("The system SHALL execute an $L_2$-regularized Ridge Regression model trained on historical rolling lags and power demand to forecast future temperatures.", bold_prefix="[FR-15]: ")
    add_bullet("The model evaluation SHALL enforce strict chronological train/test separation to eliminate data leakage.", bold_prefix="[FR-16]: ")
    add_bullet("The system SHALL benchmark Ridge regression against a naive baseline model (persistence) and report Mean Absolute Error (MAE).", bold_prefix="[FR-17]: ")
    add_bullet("The dashboard SHALL display the predicted temperature curve up to 15 minutes ahead alongside the maximum allowable safe temperature limit.", bold_prefix="[FR-18]: ")

    add_heading2("4.5 Energy Consumption Analysis")
    add_bullet("The system SHALL calculate instantaneous power: Power (kW) = Voltage (V) * Current (A) / 1000.", bold_prefix="[FR-19]: ")
    add_bullet("The system SHALL integrate power over time using discrete trapezoidal approximation: Energy (kWh) = Sum(Power * delta_t / 3600).", bold_prefix="[FR-20]: ")
    add_bullet("The system SHALL separate net discharge energy from regenerative braking energy.", bold_prefix="[FR-21]: ")
    add_bullet("The system SHALL clamp integration windows and reject delta_t intervals exceeding 60 seconds to avoid corrupting energy metrics across telemetry gaps.", bold_prefix="[FR-22]: ")

    add_heading2("4.6 Remaining Range Estimation")
    add_bullet("The system SHALL calculate usable battery energy: Usable Energy (kWh) = Rated Capacity (kWh) * (SOC / 100).", bold_prefix="[FR-23]: ")
    add_bullet("The system SHALL calculate specific consumption: Specific Energy = Energy Expended (Wh) / Distance Traveled (km).", bold_prefix="[FR-24]: ")
    add_bullet("The system SHALL output remaining range: Range (km) = Usable Energy (Wh) / Specific Energy (Wh/km).", bold_prefix="[FR-25]: ")
    add_bullet("If vehicle speed or distance data is zero or unavailable, the system SHALL state 'Range Unavailable - Insufficient Drive Data' rather than displaying false estimates.", bold_prefix="[FR-26]: ")

    add_heading2("4.7 Hybrid Anomaly Detection (Rules + Isolation Forest)")
    add_bullet("The system SHALL implement Tier-1 deterministic threshold checks: Over-Voltage, Under-Voltage, Thermal Excursion, Over-Current.", bold_prefix="[FR-27]: ")
    add_bullet("The system SHALL implement Tier-2 unsupervised Isolation Forest anomaly detection to catch multi-sensor deviations.", bold_prefix="[FR-28]: ")
    add_bullet("The system SHALL categorize alerts into severity levels: NORMAL (green), WARNING (amber), and CRITICAL (red).", bold_prefix="[FR-29]: ")
    add_bullet("Every generated anomaly alert SHALL specify the exact triggering parameters, recorded values, and timestamp.", bold_prefix="[FR-30]: ")

    add_heading2("4.8 Use Cases & User Stories")
    use_cases = [
        ("UC-01: Real-Time Edge Hardware Streaming", "ESP32 Edge Node", "Wi-Fi and Mosquitto MQTT broker online; vehicle profile enrolled.", 
         "1. ESP32 reads calibrated ADC voltage and DS18B20 digital temperature.\n2. ESP32 constructs JSON telemetry frame with UTC timestamp.\n3. ESP32 publishes to smart-ev-battery/<vehicle_id>/telemetry.\n4. Backend MQTT subscriber validates schema and writes to database.\n5. React dashboard updates live telemetry KPI cards via polling.", 
         "Pack telemetry is safely persisted and visible on dashboard."),
        ("UC-02: Predict Battery Thermal Excursion", "Battery Engineer / Fleet Manager", "Vehicle is operating under high current discharge.", 
         "1. User selects vehicle profile EV-FIELD-001.\n2. Backend queries recent telemetry frames and executes Ridge Regression model.\n3. Model forecasts temperature reaching 56°C in 8 minutes (exceeding 55°C limit).\n4. Dashboard displays amber forecast trajectory and issues Thermal Excursion Warning.", 
         "Driver/fleet operator is warned in advance before BMS safety cutoff occurs."),
        ("UC-03: Ingest Field-Test CSV Log", "Testing Engineer", "User has a recorded drive-cycle CSV file.", 
         "1. User navigates to CSV Upload Card and selects file.\n2. Frontend sends multipart request to /api/v1/telemetry/upload-csv.\n3. Backend validates column headers and filters out-of-range rows.\n4. Valid rows are batch-inserted into database.\n5. Summary banner displays 'Successfully ingested 540 rows'.", 
         "Historical data is persisted and immediately available for charting."),
        ("UC-04: Detect Multi-Sensor Battery Anomaly", "Automated Supervisor", "Continuous telemetry stream active.", 
         "1. Ingestion service forwards telemetry window to AnomalyService.\n2. Voltage is normal (52V), but current spikes to 45A while vehicle speed is 0 km/h.\n3. Isolation Forest isolates point at shallow tree depth; anomaly score breaches threshold.\n4. System logs WARNING: Unsupervised Anomaly - High stationary current draw.", 
         "Operator is alerted to potential wiring fault or internal leakage.")
    ]
    for uc_title, actor, pre, flow, post in use_cases:
        add_heading3(uc_title)
        add_bullet(actor, bold_prefix="Actor: ")
        add_bullet(pre, bold_prefix="Preconditions: ")
        add_bullet(flow, bold_prefix="Main Execution Flow:\n")
        add_bullet(post, bold_prefix="Postconditions: ")

    doc.add_page_break()

    # -------------------------------------------------------------
    # 5. NON-FUNCTIONAL REQUIREMENTS (NFRs) - DEEP DIVE
    # -------------------------------------------------------------
    add_heading1("5. Non-Functional Requirements (NFRs)")
    add_body(
        "Non-functional requirements specify the architectural qualities, operational constraints, performance envelopes, "
        "and safety boundaries governing the Smart EV Battery Intelligence platform. These requirements guarantee robust, "
        "secure, and predictable behavior under edge-case field operating conditions."
    )

    add_heading2("5.1 Performance Requirements")
    add_bullet("Under nominal workloads (10 concurrent telemetry streams), 95% of REST API requests (/telemetry/query, /health, /analytics) SHALL return with a response latency under 150 milliseconds.", bold_prefix="[NFR-01] API Response Latency: ")
    add_bullet("The backend unified ingestion pipeline SHALL sustain a continuous ingestion throughput of at least 500 telemetry records per second without frame loss or database locking.", bold_prefix="[NFR-02] Ingestion Throughput Capacity: ")
    add_bullet("The ESP32 firmware SHALL execute sensor acquisition, 12-bit ADC oversampling, 1-Wire temperature polling, and JSON serialization within a maximum loop cycle time of 250 milliseconds.", bold_prefix="[NFR-03] Edge Sensor Sampling Cycle: ")
    add_bullet("The background MQTT message processing queue SHALL maintain a strict capacity ceiling of 1,000 frames. If the queue fills during severe network outages, the system SHALL discard the oldest unpersisted frames to prevent out-of-memory crashes.", bold_prefix="[NFR-04] Ingestion Queue Bounding: ")
    add_bullet("Machine learning inference passes (Ridge Regression temperature forecasting and Isolation Forest anomaly scoring) SHALL complete within 20 milliseconds per vehicle window.", bold_prefix="[NFR-05] ML Model Inference Latency: ")

    add_heading2("5.2 Safety Requirements & Fault Tolerance")
    add_bullet("The platform SHALL strictly operate as an advisory telemetry supervisor. Under no circumstances SHALL the software override or suppress hardware BMS safety disconnects or thermal fuses.", bold_prefix="[NFR-06] Supervisory Safety Isolation: ")
    add_bullet("If the primary PostgreSQL database connection fails, the backend engine SHALL automatically and seamlessly activate a persistent local SQLite database (`smart_ev_battery.db`) within 500 milliseconds, without dropping active client HTTP connections.", bold_prefix="[NFR-07] Automatic Database Failover: ")
    add_bullet("The ESP32 firmware SHALL feature an isolated `BENCH_TEST` compile flag. In bench test mode, the firmware SHALL tag all transmitted telemetry with provenance='bench_test' to prevent synthetic data from polluting production vehicle analytics.", bold_prefix="[NFR-08] Hardware Bench Isolation: ")
    add_bullet("In the event of an abrupt process termination (power loss or crash), the database transactions SHALL maintain strict ACID durability, preventing corrupted or half-written telemetry frames upon reboot.", bold_prefix="[NFR-09] Crash Recovery & Data Integrity: ")

    add_heading2("5.3 Security & Access Control")
    add_bullet("The Eclipse Mosquitto MQTT broker SHALL enforce strict topic access control lists (ACLs). Edge hardware nodes SHALL only possess publish rights to their specific enrolled topic (`smart-ev-battery/<vehicle_id>/telemetry`).", bold_prefix="[NFR-10] MQTT Topic Authorization: ")
    add_bullet("The system SHALL reject telemetry originating from unregistered vehicle identifiers unless explicit administrative auto-enrollment is enabled.", bold_prefix="[NFR-11] Device Enrollment Control: ")
    add_bullet("The backend SHALL prevent SQL injection attacks by strictly using parameterized queries through SQLAlchemy ORM abstractions, forbidding raw string concatenation in SQL statements.", bold_prefix="[NFR-12] SQL Injection Prevention: ")
    add_bullet("All production communications over public networks SHALL be encrypted using Transport Layer Security (TLS v1.3 for HTTPS and MQTTS).", bold_prefix="[NFR-13] Transport Layer Security: ")

    add_heading2("5.4 Software Quality Attributes")
    add_bullet("The application SHALL adhere to clean three-tier separation of concerns: Presentation (React), Business Logic (FastAPI Services), and Data Persistence (SQLAlchemy ORM).", bold_prefix="[NFR-14] Architectural Maintainability: ")
    add_bullet("The codebase SHALL maintain an automated unit and integration test suite with at least 85% branch coverage, verifiable via `pytest` and Vitest.", bold_prefix="[NFR-15] Testability & Regression Defense: ")
    add_bullet("The backend and database services SHALL be containerizable via standard Docker and Docker Compose configurations, guaranteeing identical execution on Windows, Linux, and macOS.", bold_prefix="[NFR-16] Environmental Portability: ")
    add_bullet("The dashboard SHALL comply with WCAG 2.1 AA accessibility guidelines, utilizing high-contrast typography, distinct color palettes for color-blind users, and clear text labels alongside colored status pills.", bold_prefix="[NFR-17] Dashboard Usability & Accessibility: ")

    add_heading2("5.5 Business Rules & Compliance")
    add_bullet("The platform SHALL comply with automotive engineering data principles, strictly reporting missing telemetry as `null` or `unavailable` rather than generating synthetic approximations.", bold_prefix="[NFR-18] Engineering Data Honesty: ")
    add_bullet("Telemetry records SHALL be retained in persistent storage for a minimum of 90 calendar days to enable retrospective fleet degradation and warranty audits.", bold_prefix="[NFR-19] Data Retention Policy: ")

    # -------------------------------------------------------------
    # 6. APPENDIX
    # -------------------------------------------------------------
    add_heading1("6. Appendix")

    add_heading2("Appendix A: System Architecture Model")
    add_body(
        "The following diagram illustrates the complete end-to-end data flow and architectural tiers of the Smart EV Battery Intelligence platform:"
    )
    
    # Textual Architecture Diagram in clean styled table
    arch_table = doc.add_table(rows=5, cols=1)
    arch_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    arch_boxes = [
        ("TIER 1: TELEMETRY ACQUISITION SOURCES", "• ESP32 Node (Voltage Divider, Hall-Current, DS18B20 1-Wire)\n• Browser-Controlled Physics Simulator (City, Highway, Charging)\n• Field-Recorded CSV Drive-Cycle Datasets (BMS Exports)", "E0F2FE"),
        ("TIER 2: COMMUNICATION & BROKERAGE", "• MQTT Protocol (Eclipse Mosquitto v2.0, TCP 1883, Topic ACLs)\n• RESTful HTTP/1.1 (JSON Payloads, Multipart File Uploads)", "F1F5F9"),
        ("TIER 3: CORE APPLICATION & VALIDATION SERVER", "• FastAPI Engine (Lifespan Manager, Dependency Injection)\n• Pydantic Schema Validation (Bound Clamping, UTC Normalization)\n• Dual Persistence Layer (PostgreSQL 15 / Automatic SQLite Fallback)", "E2E8F0"),
        ("TIER 4: MACHINE LEARNING & ANALYTICS PIPELINE", "• Thermal Guard: L2 Regularized Ridge Regression (Chronological Split)\n• Energy Engine: Discrete Numerical Integration (Wh/km, Usable Range)\n• Safety Engine: Deterministic Thresholds + Unsupervised Isolation Forest", "CBD5E1"),
        ("TIER 5: EXECUTIVE PRESENTATION DASHBOARD", "• React 18 + TypeScript + Vite Single-Page Application\n• Live Telemetry KPIs, Predictive Thermal Charts, Anomaly Feed, Historical Table", "94A3B8")
    ]
    for idx, (head, desc, color) in enumerate(arch_boxes):
        cell = arch_table.cell(idx, 0)
        cell.width = Inches(6.5)
        set_cell_background(cell, color)
        set_cell_margins(cell, 80, 80, 150, 150)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        r_head = p.add_run(head + "\n")
        r_head.font.name = "Arial"
        r_head.font.bold = True
        r_head.font.size = Pt(10)
        r_head.font.color.rgb = COLOR_NAVY
        r_desc = p.add_run(desc)
        r_desc.font.name = "Calibri"
        r_desc.font.size = Pt(9.5)
        r_desc.font.color.rgb = COLOR_CHARCOAL

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    add_heading2("Appendix B: Requirements Traceability Matrix (RTM)")
    add_body("The matrix below maps each Functional and Non-Functional Requirement to its concrete implementation module and automated test verification file:")

    rtm_table = doc.add_table(rows=11, cols=4)
    rtm_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    rtm_data = [
        ("Req ID", "Requirement Description", "Primary Implementation Module", "Automated Test Suite"),
        ("FR-01 - FR-05", "Telemetry Ingestion & Boundary Validation", "backend/app/api/v1/endpoints/telemetry.py", "tests/test_telemetry_ingest.py"),
        ("FR-06 - FR-10", "Vehicle & Battery Profile Management", "backend/app/services/profile_service.py", "tests/test_vehicle_profiles.py"),
        ("FR-11 - FR-14", "Monitoring UI & Provenance Display", "frontend/src/components/OverviewCards.tsx", "frontend/src/components/Header.test.tsx"),
        ("FR-15 - FR-18", "Ridge Regression Temperature Forecast", "backend/app/services/forecasting_service.py", "tests/test_analytics_forecasting.py"),
        ("FR-19 - FR-22", "Instantaneous Power & Energy Integration", "backend/app/services/energy_service.py", "tests/test_analytics_energy.py"),
        ("FR-23 - FR-26", "Remaining Range & Usable Energy Calculation", "backend/app/services/range_service.py", "tests/test_analytics_range.py"),
        ("FR-27 - FR-31", "Hybrid Anomaly Detection (Rules + IF)", "backend/app/services/anomaly_service.py", "tests/test_analytics_anomalies.py"),
        ("NFR-01 - NFR-05", "Performance, Latency & Bounded Queues", "backend/app/services/mqtt_service.py", "tests/test_mqtt_ingestion.py"),
        ("NFR-07 - NFR-09", "Resilient Dual-DB Failover (PG/SQLite)", "backend/app/db/session.py", "tests/test_postgres_integration.py"),
        ("NFR-10 - NFR-13", "MQTT Topic Security & Provenance", "hardware/esp32/src/mqtt_client.cpp", "tests/test_bench_validation.py")
    ]
    for row_idx, row_vals in enumerate(rtm_data):
        for col_idx, text in enumerate(row_vals):
            cell = rtm_table.cell(row_idx, col_idx)
            set_cell_margins(cell, 60, 60, 80, 80)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if row_idx == 0:
                set_cell_background(cell, NAVY_HEX)
                r = p.add_run(text)
                r.font.name = "Arial"
                r.font.bold = True
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(255, 255, 255)
            else:
                set_cell_background(cell, "F8FAFC" if row_idx % 2 == 1 else "FFFFFF")
                r = p.add_run(text)
                r.font.name = "Calibri"
                r.font.size = Pt(9)
                r.font.color.rgb = COLOR_CHARCOAL
                if col_idx == 0:
                    r.font.bold = True
                    r.font.color.rgb = COLOR_NAVY

    doc.save(filename)
    print(f"Successfully generated complete SRS Word document: {filename}")

if __name__ == "__main__":
    create_srs_document()
