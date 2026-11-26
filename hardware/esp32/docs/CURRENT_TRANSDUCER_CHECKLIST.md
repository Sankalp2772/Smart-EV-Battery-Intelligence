# Current Transducer Selection & Evaluation Checklist

This checklist defines the rigorous hardware requirements for selecting a current sensor for the Smart EV Battery Intelligence hardware node.

> [!CAUTION]
> Generic hobbyist modules (e.g. standard blue breakout ACS712-5A/20A/30A) **CANNOT BE USED** for vehicle traction current testing. They lack adequate thermal mass, galvanic isolation, and over-current margin.

---

## 1. Electrical & Thermal Selection Matrix

| Evaluation Parameter | Minimum Specification Required | Evaluation / Candidate Specification | Compliant (Yes/No) |
| :--- | :--- | :--- | :--- |
| **Exact Manufacturer Part Number** | Commercial/Industrial grade part number | e.g., **LEM HASS 50-S** or **Allegro ACS758LCB-050B-PFF-T** | Mandatory |
| **Primary Measurement Range** | $\pm 50\,\text{A}$ to $\pm 100\,\text{A}$ bidirectional | Continuous rating $\ge 50\,\text{A}$, Peak $\ge 100\,\text{A}$ | |
| **Galvanic Isolation Rating** | $\ge 2.5\,\text{kV}_{\text{RMS}}$ ($50/60\,\text{Hz}$, 1 min) | True physical dielectric barrier between high-voltage conductor and logic circuit | |
| **Operating Supply Voltage** | $5.0\,\text{V} \pm 5\%$ or $3.3\,\text{V} \pm 5\%$ | Check if output is ratiometric to $V_{\text{CC}}$ | |
| **Zero-Current Output Voltage ($V_{\text{zero}}$)** | $V_{\text{CC}} / 2$ (e.g. $2.50\,\text{V}$ at $5\text{V}$ $V_{\text{CC}}$, or $1.65\,\text{V}$ at $3.3\text{V}$) | Must be stable over $-40\,^\circ\text{C}$ to $+85\,^\circ\text{C}$ | |
| **Sensitivity** | $20\,\text{mV/A}$ to $40\,\text{mV/A}$ | Documented in manufacturer datasheet | |
| **Bandwidth / Response Time** | $\ge 10\,\text{kHz}$, response time $\le 5\,\mu\text{s}$ | Sufficient to capture motor regeneration spikes | |
| **Thermal Dissipation / Conductor Resistance** | Conductor resistance $R_{\text{primary}} \le 0.1\,\text{m}\Omega$ | Pass-through busbar or aperture; minimal Joule heating ($I^2 R \le 1\,\text{W}$ at $50\text{A}$) | |
| **ESP32 ADC Interface Conditioning** | Safe voltage envelope ($0.0\,\text{V} - 3.3\,\text{V}$) | If sensor operates on 5V ($V_{\text{out}} = 0.5\text{V} - 4.5\text{V}$), a precision op-amp buffer or divider ($2:3$) is required | |

---

## 2. Approved Industrial Candidate Transducers

### Option 1: Allegro ACS758 / ACS770 Series
- **Part Number**: `ACS758LCB-050B-PFF-T` (or `ACS770ECB-200B-PFF-T` for full EV traction)
- **Features**: Ultra-low loss internal conductor ($100\,\mu\Omega$), $4.8\,\text{kV}_{\text{RMS}}$ dielectric isolation.
- **Output**: Ratiometric analog output, $40\,\text{mV/A}$ sensitivity.
- **ESP32 Interfacing Requirement**: Powered from 5V; requires precision resistor divider (e.g. $10\,\text{k}\Omega / 20\,\text{k}\Omega$) on output pin to scale $0.5\text{V} - 4.5\text{V}$ into $0.33\text{V} - 3.0\text{V}$.

### Option 2: LEM HASS Series
- **Part Number**: `HASS 50-S`
- **Features**: True isolated aperture hole (primary cable threads directly through center; zero contact with PCB).
- **Isolation**: $3.3\,\text{kV}_{\text{RMS}}$.
- **Output**: $2.5\,\text{V} \pm 0.625\,\text{V}$ at nominal $50\,\text{A}$ ($V_{\text{out}} = 1.875\,\text{V} - 3.125\,\text{V}$).
- **ESP32 Interfacing**: Directly compatible with ESP32 3.3V ADC range without level-down division.
