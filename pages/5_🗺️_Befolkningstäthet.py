import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

st.set_page_config(page_title="Befolkningstäthet", page_icon="🗺️", layout="wide")

@st.cache_data
def load_geojson(path):
    """Load GeoJSON file"""
    with open(path, 'r') as f:
        return json.load(f)

@st.cache_data
def load_grid_data():
    """Load and process 1km grid population data"""
    # Load the properly filtered GeoJSON
    geojson = load_geojson('examples/geodata/befolkning_1km_falkenberg_proper_wgs84.geojson')

    # Convert to DataFrame
    data = []
    for feature in geojson['features']:
        props = feature['properties']
        if props['beftotalt'] and props['beftotalt'] > 0:  # Only include populated cells
            data.append({
                'rutid': props.get('rutid_scb', ''),
                'total_pop': props['beftotalt'],
                'density': props['density'],
                'women': props['kvinna'],
                'men': props['man'],
                'children_0_15': props['children_0_15'],
                'children_pct': props['children_pct'],
                'elderly_65plus': props['elderly_65plus'],
                'elderly_pct': props['elderly_pct'],
                # Age groups
                'age_0_5': props['ald0_5'],
                'age_5_10': props['ald5_10'],
                'age_10_15': props['ald10_15'],
                'age_15_20': props['ald15_20'],
                'age_20_25': props['ald20_25'],
                'age_25_30': props['ald25_30'],
                'age_30_35': props['ald30_35'],
                'age_35_40': props['ald35_40'],
                'age_40_45': props['ald40_45'],
                'age_45_50': props['ald45_50'],
                'age_50_55': props['ald50_55'],
                'age_55_60': props['ald55_60'],
                'age_60_65': props['ald60_65'],
                'age_65_70': props['ald65_70'],
                'age_70_75': props['ald70_75'],
                'age_75_80': props['ald75_80'],
                'age_80_85': props['ald80_85'],
                'age_85_90': props['ald85_90'],
                'age_90_95': props['ald90_95'],
                'age_95_100': props['ald95_100'],
                'age_100plus': props['ald100w']
            })

    df = pd.DataFrame(data)

    # Filter out only populated cells for the filtered GeoJSON
    filtered_features = [f for f in geojson['features']
                         if f['properties']['beftotalt'] and f['properties']['beftotalt'] > 0]
    filtered_geojson = {
        'type': 'FeatureCollection',
        'features': filtered_features
    }

    return df, filtered_geojson

# Load data
df, geojson = load_grid_data()

# Load municipality boundary
boundary_geojson = load_geojson('examples/geodata/falkenberg_boundary.geojson')

# Header
st.title("🗺️ Befolkningstäthet per 1km²-ruta")
st.markdown(f"""
SCB:s statistik för 1km²-rutor i Falkenbergs kommun.
**Totalt {len(df)} befolkade rutor** med **{df['total_pop'].sum():,} invånare**.
""")

# Tabs
tab1, tab2, tab3, tab4 = st.tabs(["📍 Karta", "📊 Åldersfördelning", "📈 Analys", "📋 Data"])

with tab1:
    col1, col2 = st.columns([1, 3])

    with col1:
        st.subheader("Kartinställningar")

        # Metric selection
        metric = st.selectbox(
            "Välj mått:",
            ["Befolkningstäthet", "Antal barn (0-15)", "Andel barn (%)",
             "Antal äldre (65+)", "Andel äldre (%)", "Könsfördelning"]
        )

        # Map style
        map_style = st.radio(
            "Kartstil:",
            ["carto-positron", "open-street-map", "carto-darkmatter"],
            index=0
        )

        # Opacity
        opacity = st.slider("Genomskinlighet:", 0.1, 1.0, 0.7, 0.1)

        # Statistics
        st.markdown("### Statistik")
        st.metric("Högsta befolkning/ruta", f"{df['total_pop'].max():,}")
        st.metric("Genomsnitt/ruta", f"{df['total_pop'].mean():.0f}")
        st.metric("Median/ruta", f"{df['total_pop'].median():.0f}")

    with col2:
        # Map metric mapping
        if metric == "Befolkningstäthet":
            color_col = 'density'
            color_scale = 'YlOrRd'
            title = "Invånare per km²"
        elif metric == "Antal barn (0-15)":
            color_col = 'children_0_15'
            color_scale = 'Blues'
            title = "Antal barn 0-15 år"
        elif metric == "Andel barn (%)":
            color_col = 'children_pct'
            color_scale = 'RdBu_r'
            title = "Andel barn 0-15 år (%)"
        elif metric == "Antal äldre (65+)":
            color_col = 'elderly_65plus'
            color_scale = 'Purples'
            title = "Antal personer 65+"
        elif metric == "Andel äldre (%)":
            color_col = 'elderly_pct'
            color_scale = 'RdBu'
            title = "Andel personer 65+ (%)"
        else:  # Könsfördelning
            # Create a new column for gender ratio
            for feature in geojson['features']:
                props = feature['properties']
                if props['beftotalt'] > 0:
                    props['gender_ratio'] = (props['kvinna'] / props['beftotalt']) * 100
                else:
                    props['gender_ratio'] = 50
            color_col = 'gender_ratio'
            color_scale = 'RdBu'
            title = "Andel kvinnor (%)"

        # Create the map
        fig = go.Figure()

        # Add municipality boundary
        for feature in boundary_geojson['features']:
            if feature['geometry']['type'] == 'Polygon':
                coords = feature['geometry']['coordinates'][0]
                lons = [coord[0] for coord in coords]
                lats = [coord[1] for coord in coords]

                fig.add_trace(go.Scattermapbox(
                    mode='lines',
                    lon=lons,
                    lat=lats,
                    line=dict(width=2, color='darkblue'),
                    name='Kommungräns',
                    showlegend=True
                ))
            elif feature['geometry']['type'] == 'MultiPolygon':
                for polygon in feature['geometry']['coordinates']:
                    coords = polygon[0]
                    lons = [coord[0] for coord in coords]
                    lats = [coord[1] for coord in coords]

                    fig.add_trace(go.Scattermapbox(
                        mode='lines',
                        lon=lons,
                        lat=lats,
                        line=dict(width=2, color='darkblue'),
                        name='Kommungräns',
                        showlegend=False
                    ))

        # Add choropleth for grid cells
        fig_grid = px.choropleth_mapbox(
            df,
            geojson=geojson,
            locations='rutid',
            featureidkey="properties.rutid_scb",
            color=color_col,
            color_continuous_scale=color_scale,
            labels={
                'density': 'Invånare/km²',
                'children_0_15': 'Barn 0-15',
                'children_pct': 'Andel barn (%)',
                'elderly_65plus': 'Äldre 65+',
                'elderly_pct': 'Andel äldre (%)',
                'gender_ratio': 'Andel kvinnor (%)',
                'total_pop': 'Total befolkning'
            },
            hover_data={
                'total_pop': ':,.0f',
                'children_0_15': ':,.0f',
                'elderly_65plus': ':,.0f',
                'rutid': False
            },
            opacity=opacity,
            center={"lat": 56.9, "lon": 12.5},
            zoom=9,
            mapbox_style=map_style
        )

        # Combine figures
        for trace in fig_grid.data:
            fig.add_trace(trace)

        # Update layout
        fig.update_layout(
            mapbox_style=map_style,
            mapbox=dict(
                center=dict(lat=56.9, lon=12.5),
                zoom=9
            ),
            margin={"r":0,"t":30,"l":0,"b":0},
            height=600,
            title=title,
            coloraxis=fig_grid.layout.coloraxis,
            showlegend=True
        )

        st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader("Åldersfördelning i alla rutor")

    # Aggregate age groups
    age_groups = {
        '0-5': df['age_0_5'].sum(),
        '5-10': df['age_5_10'].sum(),
        '10-15': df['age_10_15'].sum(),
        '15-20': df['age_15_20'].sum(),
        '20-25': df['age_20_25'].sum(),
        '25-30': df['age_25_30'].sum(),
        '30-35': df['age_30_35'].sum(),
        '35-40': df['age_35_40'].sum(),
        '40-45': df['age_40_45'].sum(),
        '45-50': df['age_45_50'].sum(),
        '50-55': df['age_50_55'].sum(),
        '55-60': df['age_55_60'].sum(),
        '60-65': df['age_60_65'].sum(),
        '65-70': df['age_65_70'].sum(),
        '70-75': df['age_70_75'].sum(),
        '75-80': df['age_75_80'].sum(),
        '80-85': df['age_80_85'].sum(),
        '85-90': df['age_85_90'].sum(),
        '90-95': df['age_90_95'].sum(),
        '95-100': df['age_95_100'].sum(),
        '100+': df['age_100plus'].sum()
    }

    # Create population pyramid
    col1, col2 = st.columns(2)

    with col1:
        fig_age = px.bar(
            x=list(age_groups.keys()),
            y=list(age_groups.values()),
            labels={'x': 'Åldersgrupp', 'y': 'Antal personer'},
            title='Befolkning per åldersgrupp',
            color_discrete_sequence=['#3498db']
        )
        fig_age.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig_age, use_container_width=True)

    with col2:
        # Gender distribution
        total_women = df['women'].sum()
        total_men = df['men'].sum()

        fig_gender = px.pie(
            values=[total_women, total_men],
            names=['Kvinnor', 'Män'],
            title='Könsfördelning',
            color_discrete_sequence=['#FF69B4', '#4169E1']
        )
        st.plotly_chart(fig_gender, use_container_width=True)

    # Age group summary metrics
    st.subheader("Sammanfattning")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        children = df['children_0_15'].sum()
        st.metric("Barn (0-15)", f"{children:,}", f"{children/df['total_pop'].sum()*100:.1f}%")

    with col2:
        working_age = sum([age_groups[f'{i}-{i+5}'] for i in range(20, 65, 5)])
        st.metric("Arbetsför ålder (20-65)", f"{working_age:,}", f"{working_age/df['total_pop'].sum()*100:.1f}%")

    with col3:
        elderly = df['elderly_65plus'].sum()
        st.metric("Äldre (65+)", f"{elderly:,}", f"{elderly/df['total_pop'].sum()*100:.1f}%")

    with col4:
        st.metric("Medelålder", "~42 år", "Uppskattat")

with tab3:
    st.subheader("Befolkningsanalys")

    # Density distribution
    col1, col2 = st.columns(2)

    with col1:
        fig_hist = px.histogram(
            df,
            x='total_pop',
            nbins=30,
            title='Fördelning av befolkning per ruta',
            labels={'total_pop': 'Befolkning per km²', 'count': 'Antal rutor'},
            color_discrete_sequence=['#9b59b6']
        )
        st.plotly_chart(fig_hist, use_container_width=True)

    with col2:
        # Top 10 most populated cells
        top_10 = df.nlargest(10, 'total_pop')[['rutid', 'total_pop']]
        fig_top = px.bar(
            top_10,
            x='total_pop',
            y='rutid',
            orientation='h',
            title='Top 10 mest befolkade rutor',
            labels={'total_pop': 'Befolkning', 'rutid': 'Rut-ID'},
            color_discrete_sequence=['#e74c3c']
        )
        st.plotly_chart(fig_top, use_container_width=True)

    # Scatter plot: Children vs Elderly
    st.subheader("Förhållande mellan barn och äldre")
    fig_scatter = px.scatter(
        df,
        x='children_pct',
        y='elderly_pct',
        size='total_pop',
        color='density',
        title='Andel barn vs andel äldre per ruta',
        labels={
            'children_pct': 'Andel barn 0-15 (%)',
            'elderly_pct': 'Andel äldre 65+ (%)',
            'density': 'Befolkningstäthet',
            'total_pop': 'Total befolkning'
        },
        color_continuous_scale='Viridis',
        size_max=20
    )
    st.plotly_chart(fig_scatter, use_container_width=True)

    # Summary statistics
    st.subheader("Sammanfattande statistik")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("**Befolkningstäthet**")
        st.write(f"- Högsta: {df['density'].max():,} inv/km²")
        st.write(f"- Lägsta (>0): {df[df['density']>0]['density'].min()} inv/km²")
        st.write(f"- Genomsnitt: {df['density'].mean():.0f} inv/km²")
        st.write(f"- Median: {df['density'].median():.0f} inv/km²")

    with col2:
        st.markdown("**Geografisk spridning**")
        st.write(f"- Antal rutor: {len(df)}")
        st.write(f"- Täcker: {len(df)} km²")
        st.write(f"- Rutor med >100 inv: {len(df[df['total_pop']>100])}")
        st.write(f"- Rutor med >1000 inv: {len(df[df['total_pop']>1000])}")

    with col3:
        st.markdown("**Demografi**")
        avg_children = df['children_pct'].mean()
        avg_elderly = df['elderly_pct'].mean()
        st.write(f"- Genomsnitt barn/ruta: {avg_children:.1f}%")
        st.write(f"- Genomsnitt äldre/ruta: {avg_elderly:.1f}%")
        st.write(f"- Kvinnor: {df['women'].sum()/df['total_pop'].sum()*100:.1f}%")
        st.write(f"- Män: {df['men'].sum()/df['total_pop'].sum()*100:.1f}%")

with tab4:
    st.subheader("Rådata - Befolkning per 1km²-ruta")

    # Display options
    col1, col2, col3 = st.columns(3)

    with col1:
        sort_by = st.selectbox(
            "Sortera efter:",
            ["Total befolkning", "Andel barn", "Andel äldre", "Rut-ID"]
        )

    with col2:
        min_pop = st.number_input(
            "Min befolkning:",
            min_value=0,
            max_value=int(df['total_pop'].max()),
            value=0
        )

    with col3:
        show_age_details = st.checkbox("Visa åldersdetaljer", value=False)

    # Filter and sort data
    display_df = df[df['total_pop'] >= min_pop].copy()

    if sort_by == "Total befolkning":
        display_df = display_df.sort_values('total_pop', ascending=False)
    elif sort_by == "Andel barn":
        display_df = display_df.sort_values('children_pct', ascending=False)
    elif sort_by == "Andel äldre":
        display_df = display_df.sort_values('elderly_pct', ascending=False)
    else:
        display_df = display_df.sort_values('rutid')

    # Select columns to display
    if show_age_details:
        columns = ['rutid', 'total_pop', 'women', 'men', 'children_0_15', 'children_pct',
                  'elderly_65plus', 'elderly_pct'] + [f'age_{i}_{i+5}' for i in range(0, 100, 5)] + ['age_100plus']
    else:
        columns = ['rutid', 'total_pop', 'density', 'women', 'men',
                  'children_0_15', 'children_pct', 'elderly_65plus', 'elderly_pct']

    display_df = display_df[columns]

    # Rename columns for display
    column_names = {
        'rutid': 'Rut-ID',
        'total_pop': 'Total befolkning',
        'density': 'Täthet (inv/km²)',
        'women': 'Kvinnor',
        'men': 'Män',
        'children_0_15': 'Barn 0-15',
        'children_pct': 'Andel barn (%)',
        'elderly_65plus': 'Äldre 65+',
        'elderly_pct': 'Andel äldre (%)'
    }

    # Add age column names if showing details
    if show_age_details:
        for i in range(0, 100, 5):
            column_names[f'age_{i}_{i+5}'] = f'{i}-{i+5} år'
        column_names['age_100plus'] = '100+ år'

    display_df.columns = [column_names.get(col, col) for col in display_df.columns]

    # Display the dataframe
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            'Total befolkning': st.column_config.NumberColumn(format="%d"),
            'Täthet (inv/km²)': st.column_config.NumberColumn(format="%d"),
            'Kvinnor': st.column_config.NumberColumn(format="%d"),
            'Män': st.column_config.NumberColumn(format="%d"),
            'Barn 0-15': st.column_config.NumberColumn(format="%d"),
            'Andel barn (%)': st.column_config.NumberColumn(format="%.1f%%"),
            'Äldre 65+': st.column_config.NumberColumn(format="%d"),
            'Andel äldre (%)': st.column_config.NumberColumn(format="%.1f%%")
        }
    )

    st.caption(f"Visar {len(display_df)} av {len(df)} rutor")

# Footer
st.markdown("---")
st.caption("""
**Om data:** Befolkningsstatistik per 1km²-ruta från SCB (2024).
Rutorna följer INSPIRE-standarden och täcker hela Falkenbergs kommun.
Rutor med färre än 3 invånare visas inte av integritetsskäl.
""")