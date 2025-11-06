import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import requests

st.set_page_config(page_title="Befolkning per DeSO", page_icon="🏘️", layout="wide")

@st.cache_data
def load_geojson(path):
    """Load GeoJSON file"""
    with open(path, 'r') as f:
        return json.load(f)

@st.cache_data
def fetch_scb_population_data():
    """Fetch real population data from SCB API"""
    url = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/BE/BE0101/BE0101Y/FolkmDesoAldKon"

    # Query for all DeSO areas in Falkenberg with children aged 0-14
    query = {
        "query": [
            {
                "code": "Region",
                "selection": {
                    "filter": "vs:DeSO2025",
                    "values": [
                        "1382A0010_DeSO2025", "1382A0020_DeSO2025", "1382A0030_DeSO2025",
                        "1382A0040_DeSO2025", "1382A0050_DeSO2025", "1382A0060_DeSO2025",
                        "1382A0070_DeSO2025", "1382A0080_DeSO2025", "1382A0090_DeSO2025",
                        "1382B2010_DeSO2025", "1382B3010_DeSO2025", "1382C1010_DeSO2025",
                        "1382C1021_DeSO2025", "1382C1022_DeSO2025", "1382C1030_DeSO2025",
                        "1382C1040_DeSO2025", "1382C1050_DeSO2025", "1382C1060_DeSO2025",
                        "1382C1070_DeSO2025", "1382C1080_DeSO2025", "1382C1090_DeSO2025",
                        "1382C1100_DeSO2025", "1382C1110_DeSO2025", "1382C1120_DeSO2025",
                        "1382C1130_DeSO2025", "1382C1140_DeSO2025", "1382C1151_DeSO2025",
                        "1382C1152_DeSO2025", "1382C1160_DeSO2025"
                    ]
                }
            },
            {
                "code": "Alder",
                "selection": {
                    "filter": "item",
                    "values": ["-4", "5-9", "10-14", "totalt"]
                }
            },
            {
                "code": "Kon",
                "selection": {
                    "filter": "item",
                    "values": ["1+2"]
                }
            },
            {
                "code": "Tid",
                "selection": {
                    "filter": "item",
                    "values": ["2024"]
                }
            }
        ],
        "response": {
            "format": "json"
        }
    }

    try:
        response = requests.post(url, json=query)
        response.raise_for_status()
        data = response.json()

        # Parse the response
        df_list = []
        for item in data['data']:
            deso_code = item['key'][0].replace("_DeSO2025", "")  # Remove suffix
            age_group = item['key'][1]
            value = int(item['values'][0])

            df_list.append({
                'desokod': deso_code,
                'åldersgrupp': age_group,
                'befolkning': value
            })

        df = pd.DataFrame(df_list)

        # Pivot to get age groups as columns
        df_pivot = df.pivot(index='desokod', columns='åldersgrupp', values='befolkning').reset_index()
        df_pivot = df_pivot.fillna(0)

        # Calculate children population (0-14)
        df_pivot['barn_0_14'] = df_pivot.get('-4', 0) + df_pivot.get('5-9', 0) + df_pivot.get('10-14', 0)

        # If we have total population, calculate percentages
        if 'totalt' in df_pivot.columns:
            df_pivot['barn_0_14_procent'] = (df_pivot['barn_0_14'] / df_pivot['totalt']) * 100
            df_pivot['total_befolkning'] = df_pivot['totalt']
        else:
            # If no total, estimate it (this is just for demo purposes)
            df_pivot['total_befolkning'] = df_pivot['barn_0_14'] * 5  # Rough estimate
            df_pivot['barn_0_14_procent'] = 20.0  # Assumed percentage

        return df_pivot

    except Exception as e:
        st.warning(f"Kunde inte hämta data från SCB: {e}")
        # Return demo data if API fails
        return generate_demo_population_data()

@st.cache_data
def generate_demo_population_data():
    """Generate demo population data for DeSO areas (fallback)"""
    # Load the GeoJSON to get DeSO codes
    geojson = load_geojson('examples/geodata/deso_falkenberg_wgs84.geojson')

    # Extract DeSO codes from features
    deso_codes = []
    for feature in geojson['features']:
        deso_codes.append(feature['properties']['desokod'])

    # Generate synthetic data
    np.random.seed(42)
    data = []

    for deso in deso_codes:
        base_pop = np.random.randint(700, 2700)  # DeSO areas typically have 700-2700 inhabitants
        children = int(base_pop * np.random.uniform(0.15, 0.25))

        data.append({
            'desokod': deso,
            'total_befolkning': base_pop,
            'barn_0_14': children,
            'barn_0_14_procent': (children / base_pop) * 100,
            '-4': int(children * 0.33),
            '5-9': int(children * 0.33),
            '10-14': int(children * 0.34)
        })

    return pd.DataFrame(data)

# Load GeoJSON files
geojson_deso = load_geojson('examples/geodata/deso_falkenberg_wgs84.geojson')
geojson_boundary = load_geojson('examples/geodata/falkenberg_boundary.geojson')

# Try to load real data from SCB, fallback to demo data
df = fetch_scb_population_data()

# Header
st.title("🏘️ Befolkning per DeSO-område i Falkenberg")
st.markdown("**DeSO** (Demografiska Statistikområden) är SCBs indelning för demografisk statistik. Data hämtas från SCB:s API.")

# Tabs for different views
tab1, tab2, tab3 = st.tabs(["📍 Karta", "📊 Dataöversikt", "📈 Statistik"])

with tab1:
    st.subheader("Barn (0-14 år) per DeSO-område 2024")

    # Layer options and color scale selection
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        color_metric = st.radio(
            "Välj färgskala:",
            ["Antal barn 0-14", "Andel barn (%)"],
            key="map_color"
        )

    with col2:
        show_schools = st.checkbox("Visa skolor", value=False)
        show_catchments_info = st.checkbox("Info om upptagningsområden", value=False)

    # Map metric mapping
    metric_map = {
        "Antal barn 0-14": "barn_0_14",
        "Andel barn (%)": "barn_0_14_procent"
    }

    selected_metric = metric_map[color_metric]

    # Create the map with municipality boundary
    fig_map = go.Figure()

    # Add municipality boundary (outer border)
    for feature in geojson_boundary['features']:
        if feature['geometry']['type'] == 'Polygon':
            coords = feature['geometry']['coordinates'][0]
            lons = [coord[0] for coord in coords]
            lats = [coord[1] for coord in coords]

            fig_map.add_trace(go.Scattermapbox(
                mode='lines',
                lon=lons,
                lat=lats,
                line=dict(width=3, color='darkblue'),
                name='Kommungräns',
                showlegend=True
            ))
        elif feature['geometry']['type'] == 'MultiPolygon':
            for polygon in feature['geometry']['coordinates']:
                coords = polygon[0]
                lons = [coord[0] for coord in coords]
                lats = [coord[1] for coord in coords]

                fig_map.add_trace(go.Scattermapbox(
                    mode='lines',
                    lon=lons,
                    lat=lats,
                    line=dict(width=3, color='darkblue'),
                    name='Kommungräns',
                    showlegend=False
                ))

    # Add choropleth for DeSO areas
    fig_deso = px.choropleth_mapbox(
        df,
        geojson=geojson_deso,
        locations='desokod',
        featureidkey="properties.desokod",
        color=selected_metric,
        color_continuous_scale="YlOrRd" if selected_metric == "barn_0_14" else "RdYlBu_r",
        labels={
            'barn_0_14': 'Antal barn 0-14',
            'barn_0_14_procent': 'Andel barn (%)',
            'total_befolkning': 'Total befolkning'
        },
        hover_name='desokod',
        hover_data={
            'barn_0_14': ':,.0f',
            'barn_0_14_procent': ':.1f',
            'total_befolkning': ':,.0f',
            'desokod': False
        },
        center={"lat": 56.9, "lon": 12.5},
        zoom=10,
        mapbox_style="carto-positron"
    )

    # Combine the figures
    for trace in fig_deso.data:
        fig_map.add_trace(trace)

    # Add schools layer if selected
    if show_schools:
        # Load school catchment points
        school_geojson = load_geojson('examples/geodata/school_catchments_temp.geojson')

        for feature in school_geojson['features']:
            lon = feature['geometry']['coordinates'][0]
            lat = feature['geometry']['coordinates'][1]
            school_name = feature['properties']['school'].replace(" (", "<br>(")  # Line break for better display

            fig_map.add_trace(go.Scattermapbox(
                mode='markers+text',
                lon=[lon],
                lat=[lat],
                marker=dict(size=12, color='darkred'),
                text=school_name,
                textposition="top center",
                textfont=dict(size=11, color="darkred", family="Arial Black"),
                name=school_name,
                showlegend=False,
                hovertemplate=f"<b>{feature['properties']['school']}</b><extra></extra>"
            ))

    # Add info about catchment areas if selected
    if show_catchments_info:
        st.info("""
        **Om skolupptagningsområden:**
        För exakta skolupptagningsområden, se [Falkenbergs kommuns karta](https://karta.falkenberg.se).
        Där kan du aktivera lagret "F till Åk6 Geografiskt upptagningsområde" för att se de officiella gränserna.
        """)


    # Update layout
    fig_map.update_layout(
        mapbox_style="carto-positron",
        mapbox=dict(
            center=dict(lat=56.9, lon=12.5),
            zoom=10
        ),
        margin={"r":0,"t":0,"l":0,"b":0},
        height=600,
        coloraxis=fig_deso.layout.coloraxis,
        showlegend=True,
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        )
    )

    st.plotly_chart(fig_map, use_container_width=True)

    # Statistics summary
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Totalt antal barn 0-14", f"{df['barn_0_14'].sum():,.0f}")
    with col2:
        st.metric("Antal DeSO-områden", len(df))
    with col3:
        avg_children = df['barn_0_14'].mean()
        st.metric("Genomsnitt per område", f"{avg_children:.0f}")
    with col4:
        if 'total_befolkning' in df.columns:
            total_pop = df['total_befolkning'].sum()
            total_children = df['barn_0_14'].sum()
            pct = (total_children / total_pop) * 100
            st.metric("Andel barn totalt", f"{pct:.1f}%")

with tab2:
    st.subheader("Befolkningsdata per DeSO-område")

    # Display the data table
    display_df = df[['desokod', 'total_befolkning', 'barn_0_14', 'barn_0_14_procent']].copy()
    display_df.columns = ['DeSO-kod', 'Total befolkning', 'Barn 0-14 år', 'Andel barn (%)']
    display_df = display_df.sort_values('Barn 0-14 år', ascending=False)

    # Format the percentage column
    display_df['Andel barn (%)'] = display_df['Andel barn (%)'].round(1)

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            'Total befolkning': st.column_config.NumberColumn(format="%d"),
            'Barn 0-14 år': st.column_config.NumberColumn(format="%d"),
            'Andel barn (%)': st.column_config.NumberColumn(format="%.1f%%")
        }
    )

    # Age group breakdown if available
    if '-4' in df.columns and '5-9' in df.columns and '10-14' in df.columns:
        st.subheader("Åldersfördelning bland barn")

        age_data = {
            '0-4 år': df['-4'].sum(),
            '5-9 år': df['5-9'].sum(),
            '10-14 år': df['10-14'].sum()
        }

        fig_age = px.bar(
            x=list(age_data.keys()),
            y=list(age_data.values()),
            labels={'x': 'Åldersgrupp', 'y': 'Antal barn'},
            title='Fördelning av barn per åldersgrupp',
            color_discrete_sequence=['#3498db']
        )

        st.plotly_chart(fig_age, use_container_width=True)

with tab3:
    st.subheader("Statistisk översikt")

    # Top and bottom DeSO areas
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### DeSO-områden med flest barn")
        top_5 = df.nlargest(5, 'barn_0_14')[['desokod', 'barn_0_14']]

        fig_top = px.bar(
            top_5,
            x='barn_0_14',
            y='desokod',
            orientation='h',
            labels={'barn_0_14': 'Antal barn 0-14', 'desokod': 'DeSO-kod'},
            color_discrete_sequence=['#2ecc71']
        )
        fig_top.update_layout(height=300)
        st.plotly_chart(fig_top, use_container_width=True)

    with col2:
        st.markdown("#### DeSO-områden med högst andel barn")
        top_5_pct = df.nlargest(5, 'barn_0_14_procent')[['desokod', 'barn_0_14_procent']]

        fig_top_pct = px.bar(
            top_5_pct,
            x='barn_0_14_procent',
            y='desokod',
            orientation='h',
            labels={'barn_0_14_procent': 'Andel barn (%)', 'desokod': 'DeSO-kod'},
            color_discrete_sequence=['#e74c3c']
        )
        fig_top_pct.update_layout(height=300)
        st.plotly_chart(fig_top_pct, use_container_width=True)

    # Distribution histogram
    st.markdown("#### Fördelning av antal barn per DeSO-område")
    fig_hist = px.histogram(
        df,
        x='barn_0_14',
        nbins=15,
        labels={'barn_0_14': 'Antal barn 0-14', 'count': 'Antal DeSO-områden'},
        color_discrete_sequence=['#9b59b6']
    )
    st.plotly_chart(fig_hist, use_container_width=True)

# Footer information
st.markdown("---")
st.caption("""
**Om data:** Data hämtas från SCB:s öppna API för demografisk statistik.
DeSO-områdena är de faktiska områdena för Falkenbergs kommun (29 st).
Uppdaterad: 2024
""")