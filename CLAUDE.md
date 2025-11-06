# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Streamlit-based data visualization application for analyzing school data in Falkenberg, Sweden. The application provides interactive maps, analytics, and scenario planning tools for school capacity and student distribution management.

## Common Development Commands

### Running the Application
```bash
streamlit run Elevprognos.py
```

### Installing Dependencies
```bash
pip install -r requirements.txt
```

## Architecture

### Core Components

1. **Main Application** (`Elevprognos.py`): Entry point with navigation to three main pages
2. **Database** (`skol_data.db`): SQLite database with two main tables:
   - `schools`: School information including geocoded locations
   - `elevprognos`: Student enrollment data by school, year, and grade

3. **Page Modules** (in `pages/` directory):
   - **1_🗺️_Karta.py**: Interactive map visualization showing school locations and student counts
   - **2_📊_Analys.py**: Analytics dashboard for class sizes and parallel class calculations
   - **3_🔮_Scenario.py**: Scenario planning tool for school closures/openings and redistribution

### Key Design Patterns

- **Caching Strategy**: Uses `@st.cache_resource` for database connections and `@st.cache_data` for data queries to optimize performance
- **Data Model**: School and student data are linked via `school_id` foreign key
- **Class Size Calculations**: Uses 32 students as max class size, 25 as ideal for parallel class calculations
- **Visualization**: Plotly for interactive charts and maps

### Database Schema

- **schools table**: Contains school metadata, addresses, and geocoded coordinates
- **elevprognos table**: Student count projections by school, year, and grade
- Indexes on school_year, school_name, and grade for query optimization

## Development Notes

- The application uses Swedish language for UI elements and data
- School years are formatted as "YYYY/YY" (e.g., "2024/25")
- Grades are stored both as text (e.g., "F-klass", "Åk 1") and numeric values
- Ownership types: "kommunal" (municipal) or "friskola" (private)