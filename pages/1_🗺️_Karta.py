import streamlit as st
import pandas as pd
import sqlite3
import plotly.graph_objects as go

st.set_page_config(page_title="Karta", page_icon="🗺️", layout="wide")

@st.cache_resource
def get_connection():
    return sqlite3.connect('skol_data.db', check_same_thread=False)

@st.cache_data
def load_data():
    conn = get_connection()
    
    schools_query = """
        SELECT 
            name,
            latitude,
            longitude,
            ownership
        FROM schools
        WHERE latitude IS NOT NULL
        ORDER BY name
    """
    schools_df = pd.read_sql_query(schools_query, conn)
    
    data_query = """
        SELECT 
            e.school_name,
            e.school_year,
            e.grade,
            e.student_count,
            s.latitude,
            s.longitude,
            s.ownership
        FROM elevprognos e
        LEFT JOIN schools s ON e.school_id = s.id
        WHERE s.latitude IS NOT NULL
        ORDER BY e.school_name, e.grade
    """
    data_df = pd.read_sql_query(data_query, conn)
    
    return schools_df, data_df

def create_map(data_df, selected_year):
    year_data = data_df[data_df['school_year'] == selected_year].copy()
    
    school_totals = year_data.groupby([
        'school_name', 'latitude', 'longitude', 'ownership'
    ])['student_count'].sum().reset_index()
    
    color_map = {
        'kommunal': '#1f77b4',
        'privat': '#2ca02c',
        'kommunal_anpassad': '#ff7f0e'
    }
    
    fig = go.Figure()
    
    for ownership in school_totals['ownership'].unique():
        df_ownership = school_totals[school_totals['ownership'] == ownership]
        
        fig.add_trace(go.Scattermapbox(
            lat=df_ownership['latitude'],
            lon=df_ownership['longitude'],
            mode='markers+text',
            marker=dict(
                size=df_ownership['student_count'] / 10,
                color=color_map.get(ownership, '#000000'),
                opacity=0.8,
                sizemin=10
            ),
            text=df_ownership['school_name'] + '<br>' + df_ownership['student_count'].astype(str) + ' elever',
            textposition="top center",
            textfont=dict(size=10, color='black', family='Arial Black'),
            hovertemplate='<b>%{customdata[0]}</b><br>' +
                         'Totalt: %{customdata[1]} elever<br>' +
                         '<extra></extra>',
            customdata=df_ownership[['school_name', 'student_count']].values,
            name=ownership.replace('_', ' ').capitalize(),
            showlegend=True
        ))
    
    fig.update_layout(
        mapbox=dict(
            style="carto-positron",
            center=dict(lat=56.9057, lon=12.4914),
            zoom=10
        ),
        height=700,
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=True,
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255,255,255,0.9)",
            bordercolor="black",
            borderwidth=1
        )
    )
    
    return fig

st.title("🗺️ Skolkarta")

schools_df, data_df = load_data()

col1, col2 = st.columns([1, 3])

with col1:
    st.subheader("Inställningar")
    
    selected_year = st.selectbox(
        "Välj läsår",
        options=sorted(data_df['school_year'].unique()),
        index=len(data_df['school_year'].unique())-1
    )
    
    year_data = data_df[data_df['school_year'] == selected_year]
    total_students = year_data['student_count'].sum()
    
    st.metric("Totalt antal elever", f"{total_students:,}")
    
    st.divider()
    
    st.subheader("Detaljvy")
    
    school_list = sorted(year_data['school_name'].unique())
    selected_school = st.selectbox(
        "Välj skola för detaljer",
        options=["Välj en skola..."] + school_list
    )
    
    if selected_school != "Välj en skola...":
        school_data = year_data[year_data['school_name'] == selected_school]
        
        st.markdown(f"**{selected_school}**")
        
        total_school = school_data['student_count'].sum()
        st.metric("Totalt", f"{total_school} elever")
        
        st.markdown("**Elever per årskurs:**")
        
        grade_data = school_data.groupby('grade')['student_count'].sum().reset_index()
        grade_data = grade_data.sort_values('grade')
        
        for _, row in grade_data.iterrows():
            grade_display = row['grade'].replace('Förskoleklass', 'F-klass')
            st.write(f"{grade_display}: **{row['student_count']}** elever")

with col2:
    st.subheader(f"Elevantal per skola - {selected_year}")
    
    map_fig = create_map(data_df, selected_year)
    st.plotly_chart(map_fig, use_container_width=True)
    
    with st.expander("Visa alla skolor i tabell"):
        year_data_summary = year_data.groupby(['school_name', 'ownership'])['student_count'].sum().reset_index()
        year_data_summary = year_data_summary.sort_values('student_count', ascending=False)
        year_data_summary.columns = ['Skola', 'Typ', 'Antal elever']
        year_data_summary['Typ'] = year_data_summary['Typ'].str.replace('_', ' ').str.capitalize()
        
        st.dataframe(
            year_data_summary,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Antal elever": st.column_config.NumberColumn(
                    "Antal elever",
                    format="%d"
                )
            }
        )