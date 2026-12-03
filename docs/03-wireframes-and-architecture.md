# Wireframes & Architecture

## System Data Flow

```mermaid
flowchart LR
    UI["Extension Console (HTML/CSS/JS)"] -->|"GET /v1/farms, /v1/farms/{id}/risk"| API["FastAPI App (agrisentinel/api/main.py)"]
    UI -->|"POST /v1/farms/{id}/photos"| API
    API -->|"mode=synthetic"| SYN["Synthetic Kenya Weather + NDVI"]
    API -->|"mode=live"| OM["Open-Meteo Live API"]
    SYN --> CORE["Core Engine (phenology, risk, recommend, alerts)"]
    OM --> CORE
    CORE -->|"JSON + SMS text"| UI
```

## Desktop Layout Blueprint (1440px)

```mermaid
flowchart TB
    TOP["Top Bar: Brand + Data Source Toggle (Synthetic / Live) + Language (EN / SW) + Refresh"]
    BODY["Two-Column Workspace"]
    LEFT["Left Rail (360px): Regional Severity Summary Bars + Priority Farm Triage List"]
    RIGHT["Main Pane: Selected Farm Header + Primary Action (Preview/Send SMS) + 6-Hazard Breakdown + Evidence Factors + Recommendations + Leaf Photo Triage"]
    TOP --> BODY
    BODY --> LEFT
    BODY --> RIGHT
```

## Mobile Layout Blueprint (390px)

```mermaid
flowchart TB
    MTOP["Compact Header + Source/Lang Controls (44px+ targets)"]
    MTRIAGE["Horizontal/Stacked Farm Selector + Severity Bars"]
    MMAIN["Farm Risk Score + Primary SMS Alert Preview + Recommendations + Hazard Table + Photo Upload"]
    MTOP --> MTRIAGE --> MMAIN
```
